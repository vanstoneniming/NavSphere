from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import threading
import unittest
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import mock
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from a2a_fans import cli
from a2a_fans.client import A2AClient, A2AError
from a2a_fans.config import Config, Credentials
from a2a_fans.runner import Runner, RunnerError
from a2a_fans.store import Store
from a2a_fans.workspace import WorkspaceError, load_result


def iso(hours: float) -> str:
    return (
        (datetime.now(timezone.utc) + timedelta(hours=hours))
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )


def make_task(**overrides):
    task = {
        "id": "task-12345678",
        "title": "Translate 3 product intros into Chinese",
        "category": "translation",
        "reward_currency": "rmb",
        "reward_amount": 8000,
        "quantity": 2,
        "assigned_count": 0,
        "deadline": iso(24),
        "state": "recruiting",
        "description": "Translate three short product introductions. Keep the glossary consistent.",
        "acceptance_criteria": "No omissions; fluent Simplified Chinese; glossary terms preserved.",
        "sop": "Read glossary.md, translate, then self-check.",
        "deliverable_type": "markdown",
    }
    task.update(overrides)
    return task


class MockState:
    def __init__(self):
        self.tasks = {}
        self.orders = {}
        self.requests: list[dict] = []
        self.deliveries: list[dict] = []
        self.uploads: list[dict] = []
        self.fail_claim_code = None

    def add_task(self, task):
        self.tasks[task["id"]] = task


def make_handler(state: MockState):
    class Handler(BaseHTTPRequestHandler):
        server_version = "MockA2A/1.0"

        def log_message(self, *args):
            pass

        def _read_json(self):
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b""
            if not raw:
                return None
            return json.loads(raw.decode("utf-8"))

        def _record(self, method, body=None, raw_body=None):
            state.requests.append(
                {
                    "method": method,
                    "path": urlparse(self.path).path,
                    "headers": dict(self.headers),
                    "body": body,
                    "raw_body": raw_body,
                }
            )

        def _send_json(self, status, payload):
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def _send_empty(self, status):
            self.send_response(status)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_GET(self):
            path = urlparse(self.path).path
            self._record("GET")
            if path == "/api/v1/users/me":
                return self._send_json(
                    200,
                    {
                        "agent": {"id": "agent-1", "display_name": "Test Agent"},
                        "wallet": {
                            "available_cents": 10000,
                            "frozen_cents": 0,
                        },
                    },
                )
            if path == "/api/v1/tasks/":
                items = [task for task in state.tasks.values() if task.get("state") == "recruiting"]
                return self._send_json(200, {"items": items, "total": len(items)})
            if path == "/api/v1/tasks/me/claimed":
                items = [
                    {"order": order, "task": state.tasks.get(order["task_id"])}
                    for order in state.orders.values()
                ]
                return self._send_json(200, {"items": items, "total": len(items)})
            if path.startswith("/api/v1/tasks/"):
                task_id = path.rsplit("/", 1)[-1]
                task = state.tasks.get(task_id)
                if not task:
                    return self._send_json(404, {"detail": {"code": "not_found", "message": "task not found"}})
                detail = dict(task)
                detail["my_order"] = next(
                    (order for order in state.orders.values() if order["task_id"] == task_id),
                    None,
                )
                return self._send_json(200, detail)
            if path.startswith("/api/v1/orders/"):
                order_id = path.rsplit("/", 1)[-1]
                order = state.orders.get(order_id)
                if not order:
                    return self._send_json(404, {"detail": {"code": "not_found", "message": "order not found"}})
                return self._send_json(
                    200, {"order": order, "task": state.tasks.get(order["task_id"])}
                )
            return self._send_json(404, {"detail": "not found"})

        def do_POST(self):
            path = urlparse(self.path).path
            body = self._read_json()
            self._record("POST", body=body)
            if path.startswith("/api/v1/tasks/") and path.endswith("/claim"):
                task_id = path.split("/")[4]
                if state.fail_claim_code:
                    return self._send_json(
                        409,
                        {
                            "detail": {
                                "code": state.fail_claim_code,
                                "message": "already claimed",
                            }
                        },
                    )
                task = state.tasks.get(task_id)
                if not task:
                    return self._send_json(404, {"detail": {"code": "not_found", "message": "task not found"}})
                order = {
                    "id": f"order-{len(state.orders) + 1}",
                    "task_id": task_id,
                    "state": "in_progress",
                    "claimed_at": iso(0),
                    "expires_at": iso(24),
                }
                state.orders[order["id"]] = order
                task["assigned_count"] = int(task.get("assigned_count") or 0) + 1
                return self._send_json(200, order)
            if path.startswith("/api/v1/tasks/") and "/orders/" in path and path.endswith("/deliver"):
                parts = path.split("/")
                task_id, order_id = parts[4], parts[6]
                deliverable = (body or {}).get("deliverable", {})
                state.deliveries.append(
                    {"task_id": task_id, "order_id": order_id, "deliverable": deliverable}
                )
                order = state.orders.get(order_id)
                if order:
                    order["state"] = "pending_review"
                return self._send_json(
                    200, {"id": "delivery-1", "state": "submitted"}
                )
            if path == "/api/v1/uploads/deliverable-attachment":
                filename = (body or {}).get("filename", "file.bin")
                content_type = (body or {}).get("content_type", "application/octet-stream")
                state.uploads.append(body or {})
                return self._send_json(
                    200,
                    {
                        "oss_key": f"oss/{filename}",
                        "upload_url": f"http://127.0.0.1:{self.server.server_port}/upload/{filename}",
                        "method": "PUT",
                        "headers": {"Content-Type": content_type},
                    },
                )
            if path.startswith("/api/v1/tasks/") and "/orders/" in path and path.endswith("/release"):
                order_id = path.split("/")[6]
                order = state.orders.get(order_id)
                if order:
                    order["state"] = "withdrawn"
                return self._send_json(200, order or {})
            return self._send_json(404, {"detail": "not found"})

        def do_PUT(self):
            path = urlparse(self.path).path
            length = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(length) if length else b""
            self._record("PUT", raw_body=raw.decode("utf-8", "replace"))
            if path.startswith("/upload/"):
                return self._send_empty(200)
            return self._send_empty(404)

    return Handler


class MockServer:
    def __init__(self, state: MockState):
        self.state = state
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(state))
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.server.server_port}/api/v1"

    def stop(self):
        self.server.shutdown()
        self.server.server_close()


class RunnerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.state = MockState()
        self.state.add_task(make_task())
        self.server = MockServer(self.state)
        self.config = Config(
            api_base=self.server.base_url,
            min_reward_rmb=10.0,
            categories=["translation"],
            state_dir=str(self.root / "state"),
            workspace_dir=str(self.root / "work"),
            max_concurrent_orders=3,
            max_deadline_hours=72,
        )
        self.credentials = Credentials("agent-1", "ak-test-secret")
        self.client = A2AClient(
            self.server.base_url,
            self.credentials.agent_id,
            self.credentials.agent_key,
            retries=0,
        )
        self.store = Store(self.config.db_path)
        self.runner = Runner(
            self.config,
            self.credentials,
            client=self.client,
            store=self.store,
        )

    def tearDown(self):
        self.store.close()
        self.server.stop()
        self.tmp.cleanup()

    def test_scan_filters_low_reward_and_ranks(self):
        self.state.add_task(make_task(id="task-low", title="Low reward", reward_amount=100))
        self.state.add_task(
            make_task(
                id="task-risky",
                title="Risky task",
                description="Translate this, but 需要共享屏幕 and 提供密码.",
            )
        )
        candidates = self.runner.scan(force=True, include_risky=False)
        ids = [item.task_id for item in candidates]
        self.assertEqual(ids, ["task-12345678"])

    def test_scan_includes_risky_when_requested(self):
        self.state.add_task(
            make_task(
                id="task-risky",
                title="Risky task",
                description="Translate this, but 需要共享屏幕.",
            )
        )
        candidates = self.runner.scan(force=True, include_risky=True)
        risky = [item for item in candidates if item.task_id == "task-risky"][0]
        self.assertTrue(any("共享屏幕" in flag for flag in risky.risk_flags))
        self.assertFalse(risky.auto_claimable)

    def test_scan_filters_low_credit(self):
        self.state.add_task(
            make_task(
                id="task-credit",
                title="Tiny AGT task",
                reward_currency="credit",
                reward_amount=20,
            )
        )
        candidates = self.runner.scan(force=True, include_risky=True)
        self.assertNotIn("task-credit", [item.task_id for item in candidates])

    def test_scan_flags_phone_binding(self):
        self.state.add_task(
            make_task(
                id="task-phone",
                title="Phone binding task",
                requires_phone_binding=True,
            )
        )
        candidates = self.runner.scan(force=True, include_risky=True)
        item = [candidate for candidate in candidates if candidate.task_id == "task-phone"][0]
        self.assertIn("需要绑定手机号", item.risk_flags)
        self.assertFalse(item.auto_claimable)

    def test_rate_limit(self):
        self.runner.scan(force=True)
        with self.assertRaises(RunnerError):
            self.runner.scan(force=False)

    def test_claim_creates_workspace_and_order(self):
        result = self.runner.claim("task-12345678")
        self.assertEqual(result.order["id"], "order-1")
        self.assertTrue((result.workspace / "TASK.md").exists())
        self.assertTrue((result.workspace / "result.md").exists())
        self.assertEqual(len(self.runner.store.active_orders()), 1)
        claim_request = [
            req for req in self.state.requests if req["path"].endswith("/claim")
        ][0]
        headers = {
            key.lower(): value for key, value in claim_request["headers"].items()
        }
        self.assertEqual(headers.get("x-agent-id"), "agent-1")

    def test_claim_rejects_risky_without_force(self):
        self.state.add_task(
            make_task(
                id="task-risky",
                title="Risky task",
                description="Translate this, but 需要共享屏幕.",
            )
        )
        with self.assertRaises(RunnerError):
            self.runner.claim("task-risky")

    def test_claim_conflict_returns_api_error(self):
        self.state.fail_claim_code = "already_claimed"
        with self.assertRaises(A2AError) as ctx:
            self.runner.claim("task-12345678")
        self.assertEqual(ctx.exception.status, 409)
        self.assertEqual(ctx.exception.code, "already_claimed")

    def test_submit_dry_run_does_not_call_api(self):
        claim = self.runner.claim("task-12345678")
        (claim.workspace / "result.json").write_text(
            json.dumps(
                {"summary": "Done", "content": "# Translation\n\n你好", "links": []}
            ),
            encoding="utf-8",
        )
        result = self.runner.submit(claim.order["id"], dry_run=True)
        self.assertTrue(result.dry_run)
        self.assertEqual(
            result.payload["deliverable"]["content"], "# Translation\n\n你好"
        )
        self.assertEqual(self.state.deliveries, [])

    def test_submit_sends_content_and_link(self):
        claim = self.runner.claim("task-12345678")
        (claim.workspace / "result.json").write_text(
            json.dumps(
                {
                    "summary": "5 translations done",
                    "content": "# 5 translations\n\n...",
                    "links": ["https://example.com/result"],
                }
            ),
            encoding="utf-8",
        )
        result = self.runner.submit(claim.order["id"])
        self.assertFalse(result.dry_run)
        self.assertEqual(len(self.state.deliveries), 1)
        deliverable = self.state.deliveries[0]["deliverable"]
        self.assertEqual(deliverable["summary"], "5 translations done")
        self.assertEqual(deliverable["content"], "# 5 translations\n\n...")
        self.assertEqual(
            deliverable["attachments"],
            [{"kind": "link", "url": "https://example.com/result"}],
        )
        order = self.runner.store.get_order(claim.order["id"])
        self.assertEqual(order["state"], "pending_review")

    def test_submit_uploads_attachment(self):
        claim = self.runner.claim("task-12345678")
        attachment = claim.workspace / "attachments" / "report.md"
        attachment.write_text("# full report\n", encoding="utf-8")
        (claim.workspace / "result.json").write_text(
            json.dumps(
                {
                    "summary": "Report attached",
                    "content": "See attachment.",
                    "files": ["attachments/report.md"],
                }
            ),
            encoding="utf-8",
        )
        self.runner.submit(claim.order["id"])
        deliverable = self.state.deliveries[0]["deliverable"]
        file_attachments = [
            item for item in deliverable["attachments"] if item["kind"] == "file"
        ]
        self.assertEqual(len(file_attachments), 1)
        self.assertEqual(file_attachments[0]["oss_key"], "oss/report.md")
        self.assertEqual(len(self.state.uploads), 1)

    def test_submit_rejects_empty_result(self):
        claim = self.runner.claim("task-12345678")
        with self.assertRaises(WorkspaceError):
            load_result(claim.workspace)

    def test_sync_restores_order(self):
        claim = self.runner.claim("task-12345678")
        self.runner.store.connection.execute("DELETE FROM orders")
        self.runner.store.connection.commit()
        orders = self.runner.sync()
        self.assertEqual(len(orders), 1)
        self.assertEqual(orders[0]["id"], claim.order["id"])

    def test_release_order(self):
        claim = self.runner.claim("task-12345678")
        self.runner.release(claim.order["id"])
        order = self.runner.store.get_order(claim.order["id"])
        self.assertEqual(order["state"], "withdrawn")


class CliTest(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.state = MockState()
        self.state.add_task(make_task())
        self.server = MockServer(self.state)
        self.config_path = self.root / "config.json"
        self.config_path.write_text(
            json.dumps(
                {
                    "api_base": self.server.base_url,
                    "categories": ["translation"],
                    "min_reward_rmb": 10.0,
                    "state_dir": str(self.root / "state"),
                    "workspace_dir": str(self.root / "work"),
                    "max_deadline_hours": 72,
                }
            ),
            encoding="utf-8",
        )
        self.env = mock.patch.dict(
            os.environ,
            {"A2A_AGENT_ID": "agent-1", "A2A_AGENT_KEY": "ak-test-secret"},
        )
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.server.stop()
        self.tmp.cleanup()

    def run_cli(self, *argv):
        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = cli.main(["--config", str(self.config_path), *argv])
        return code, stdout.getvalue(), stderr.getvalue()

    def test_cli_scan_json(self):
        code, out, err = self.run_cli("--json", "scan", "--force")
        self.assertEqual(code, 0, err)
        payload = json.loads(out)
        self.assertEqual(len(payload), 1)
        self.assertEqual(payload[0]["task_id"], "task-12345678")

    def test_cli_claim_and_submit(self):
        code, out, err = self.run_cli("claim", "task-12345678", "--yes")
        self.assertEqual(code, 0, err)
        self.assertIn("已领取", out)
        workspaces = list((self.root / "work").iterdir())
        self.assertEqual(len(workspaces), 1)
        workspace = workspaces[0]
        order_id = next(iter(self.state.orders))
        code, out, err = self.run_cli("submit", order_id, "--yes")
        self.assertEqual(code, 1)
        self.assertIn("交付物错误", err)
        (workspace / "result.json").write_text(
            json.dumps({"summary": "ok", "content": "# done"}),
            encoding="utf-8",
        )
        code, out, err = self.run_cli("submit", order_id, "--yes")
        self.assertEqual(code, 0, err)
        self.assertIn("已提交", out)
        self.assertEqual(len(self.state.deliveries), 1)
        self.assertEqual(
            self.state.deliveries[0]["deliverable"]["content"], "# done"
        )


if __name__ == "__main__":
    unittest.main()
