"""Runner：扫描、领取、准备、提交、轮询。"""

from __future__ import annotations

import json
import os
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from .client import A2AClient, A2AError
from .config import Config, Credentials
from .filters import Candidate, evaluate, rank
from .store import Store
from .workspace import WorkspaceError, load_result, prepare


class RunnerError(RuntimeError):
    pass


@dataclass
class ClaimResult:
    task: dict[str, Any]
    order: dict[str, Any]
    workspace: Path


@dataclass
class SubmitResult:
    order_id: str
    task_id: str
    payload: dict[str, Any]
    response: Any
    dry_run: bool


class Runner:
    def __init__(
        self,
        config: Config,
        credentials: Credentials | None = None,
        *,
        client: A2AClient | None = None,
        store: Store | None = None,
    ) -> None:
        self.config = config
        self.credentials = credentials
        if client is None:
            if credentials is None:
                raise RunnerError("需要凭证才能创建 API 客户端")
            client = A2AClient(
                config.api_base,
                credentials.agent_id,
                credentials.agent_key,
                timeout=config.request_timeout_seconds,
                user_agent=config.user_agent,
            )
        self.client = client
        self.store = store or Store(config.db_path)
        self._last_scan_at = 0.0

    def close(self) -> None:
        self.store.close()

    # ---------- account ----------

    def doctor(self) -> dict[str, Any]:
        me = self.client.users_me()
        self.store.log("doctor", detail=me)
        return me

    # ---------- scan ----------

    def scan(
        self,
        *,
        limit: int = 50,
        include_risky: bool = True,
        include_ineligible: bool = False,
        force: bool = False,
        sort: str = "newest",
    ) -> list[Candidate]:
        now = time.monotonic()
        elapsed = now - self._last_scan_at
        if not force and self._last_scan_at and elapsed < 30:
            raise RunnerError(
                f"距离上次扫描只有 {elapsed:.0f} 秒；A2A Fans 要求列表轮询不超过每 30 秒一次。"
                " 加 --force 可强制执行。"
            )
        data = self.client.list_tasks(limit=limit, sort=sort)
        items = _items(data)
        candidates: list[Candidate] = []
        for task in items:
            if not isinstance(task, dict):
                continue
            self.store.upsert_task(task)
            candidate = evaluate(task, self.config)
            if not candidate.eligible and not include_ineligible:
                continue
            if not include_risky and candidate.risky:
                continue
            candidates.append(candidate)
        self._last_scan_at = now
        result = rank(candidates)
        self.store.log(
            "scan",
            detail={"total": len(items), "eligible": len(result)},
        )
        return result

    # ---------- claim ----------

    def claim(
        self,
        task_id: str,
        *,
        force: bool = False,
        prepare_workspace: bool = True,
    ) -> ClaimResult:
        active = self.store.active_orders()
        if len(active) >= self.config.max_concurrent_orders:
            raise RunnerError(
                f"已有 {len(active)} 个进行中/待验收订单，达到上限 "
                f"{self.config.max_concurrent_orders}。先处理或 release 旧订单。"
            )

        task = self.client.get_task(task_id)
        existing = task.get("my_order")
        if existing:
            state = existing.get("state") if isinstance(existing, dict) else None
            raise RunnerError(
                f"这个任务已经有你的订单（状态 {state or '未知'}），不要重复领取。"
            )

        candidate = evaluate(task, self.config)
        if not candidate.eligible:
            raise RunnerError("任务不符合筛选条件: " + "；".join(candidate.reasons))
        if candidate.risky and not force:
            raise RunnerError(
                "任务命中风险标记，拒绝自动领取: "
                + "；".join(candidate.risk_flags)
                + "\n确认安全后可加 --force。"
            )

        order = self.client.claim_task(task_id)
        order = _unwrap_order(order)
        order_id = _order_id(order)
        # 先落库，再准备工作区；这样即使磁盘出错，sync 也能找回订单。
        self.store.upsert_task(task)
        self.store.upsert_order(order, task_id, None)
        workspace = Path("")
        if prepare_workspace:
            workspace = prepare(
                task,
                order,
                workspace_root=self.config.workspace_dir_path,
            )
            self.store.set_order_workspace(order_id, workspace)
        self.store.log(
            "claim",
            task_id=task_id,
            order_id=order_id,
            detail={"title": task.get("title"), "workspace": str(workspace)},
        )
        return ClaimResult(task=task, order=order, workspace=workspace)

    # ---------- sync ----------

    def sync(self) -> list[dict[str, Any]]:
        data = self.client.list_claimed()
        items = _items(data)
        orders: list[dict[str, Any]] = []
        for item in items:
            if not isinstance(item, dict):
                continue
            order, task_snapshot = _extract_order(item)
            if not order:
                continue
            order_id = str(order.get("id") or "").strip()
            task_id = str(
                order.get("task_id")
                or task_snapshot.get("id")
                or item.get("task_id")
                or ""
            ).strip()
            if not order_id or not task_id:
                continue
            if task_snapshot.get("id"):
                self.store.upsert_task(task_snapshot)
            existing = self.store.get_order(order_id)
            workspace = existing.get("workspace_path") if existing else None
            self.store.upsert_order(order, task_id, workspace)
            orders.append(order)
        self.store.log("sync", detail={"orders": len(orders)})
        return orders

    # ---------- submit ----------

    def submit(self, order_id: str, *, dry_run: bool = False) -> SubmitResult:
        order = self.store.get_order(order_id)
        if not order:
            self.sync()
            order = self.store.get_order(order_id)
        if not order:
            raise RunnerError(
                f"本地没有订单 {order_id}。先运行 sync，或确认订单 id 是否正确。"
            )
        if order.get("state") not in {"in_progress", "pending_review"}:
            raise RunnerError(
                f"订单状态是 {order.get('state')}，不能提交。只有 in_progress / "
                "pending_review 可以交付。"
            )

        workspace = order.get("workspace_path")
        if not workspace:
            task = self.client.get_task(order["task_id"])
            workspace = str(
                prepare(
                    task,
                    order.get("raw") or order,
                    workspace_root=self.config.workspace_dir_path,
                )
            )
            self.store.set_order_workspace(order_id, workspace)

        draft = load_result(workspace, self.config.max_content_chars)
        attachments = [{"kind": "link", "url": url} for url in draft.links]
        for file_path in draft.files:
            attachments.append(self.client.upload_file(file_path))

        payload = {
            "deliverable": {
                "summary": draft.summary,
                "content": draft.content,
                "attachments": attachments,
            }
        }

        if dry_run:
            self.store.log(
                "submit_dry_run", order_id=order_id, detail=payload
            )
            return SubmitResult(
                order_id=order_id,
                task_id=str(order["task_id"]),
                payload=payload,
                response=None,
                dry_run=True,
            )

        response = self.client.deliver(
            str(order["task_id"]),
            order_id,
            summary=draft.summary,
            content=draft.content,
            attachments=attachments,
        )
        self.store.set_order_state(
            order_id, "pending_review", response if isinstance(response, dict) else None
        )
        self._write_submitted_receipt(workspace, response)
        self.store.log(
            "submit",
            task_id=str(order["task_id"]),
            order_id=order_id,
            detail={"attachments": len(attachments)},
        )
        return SubmitResult(
            order_id=order_id,
            task_id=str(order["task_id"]),
            payload=payload,
            response=response,
            dry_run=False,
        )

    def _write_submitted_receipt(self, workspace: str | Path, response: Any) -> None:
        path = Path(workspace).expanduser() / "submitted.json"
        path.write_text(
            json.dumps(
                {"submitted_at": _now_iso(), "response": response},
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

    # ---------- release ----------

    def release(self, order_id: str) -> Any:
        order = self.store.get_order(order_id)
        if not order:
            self.sync()
            order = self.store.get_order(order_id)
        if not order:
            raise RunnerError(f"本地没有订单 {order_id}")
        if order.get("state") not in {"in_progress", "pending_review"}:
            raise RunnerError(f"订单状态是 {order.get('state')}，不能 release")
        response = self.client.release(str(order["task_id"]), order_id)
        self.store.set_order_state(order_id, "withdrawn", response if isinstance(response, dict) else None)
        self.store.log("release", order_id=order_id)
        return response

    # ---------- loop ----------

    def run_loop(
        self,
        *,
        auto_claim: bool | None = None,
        auto_submit: bool | None = None,
        executor_command: str | None = None,
        once: bool = False,
        on_scan: Callable[[list[Candidate]], None] | None = None,
        on_event: Callable[[str], None] | None = None,
    ) -> None:
        auto_claim = self.config.auto_claim if auto_claim is None else auto_claim
        auto_submit = self.config.auto_submit if auto_submit is None else auto_submit
        executor = (
            self.config.executor_command if executor_command is None else executor_command
        )
        log = on_event or (lambda message: None)

        while True:
            try:
                candidates = self.scan(force=once)
            except RunnerError as exc:
                log(str(exc))
                candidates = []
            if on_scan:
                on_scan(candidates)

            if auto_claim:
                for candidate in candidates:
                    if not candidate.auto_claimable:
                        continue
                    if len(self.store.active_orders()) >= self.config.max_concurrent_orders:
                        break
                    try:
                        claim = self.claim(candidate.task_id)
                    except (RunnerError, A2AError) as exc:
                        log(f"领取 {candidate.task_id[:8]} 失败: {exc}")
                        continue
                    log(
                        f"已领取 {candidate.title[:40]} -> {claim.order.get('id')}"
                    )

            self._process_active_orders(
                auto_submit=auto_submit,
                executor_command=executor,
                log=log,
            )

            if once:
                return
            time.sleep(max(30, self.config.poll_interval_seconds))

    def _process_active_orders(
        self,
        *,
        auto_submit: bool,
        executor_command: str | None,
        log: Callable[[str], None],
    ) -> None:
        for order in self.store.active_orders():
            if order.get("state") != "in_progress":
                continue
            workspace = order.get("workspace_path")
            if not workspace:
                log(f"订单 {order['id'][:8]} 没有工作区，跳过")
                continue
            if executor_command and not self._has_result(workspace):
                log(f"执行订单 {order['id'][:8]} 的 executor")
                try:
                    self.run_executor(order, executor_command)
                except RunnerError as exc:
                    log(f"executor 失败: {exc}")
                    continue
            if auto_submit and self._has_result(workspace):
                log(f"自动提交订单 {order['id'][:8]}")
                try:
                    self.submit(str(order["id"]))
                except (RunnerError, A2AError) as exc:
                    log(f"提交失败: {exc}")

    def _has_result(self, workspace: str | Path) -> bool:
        try:
            load_result(workspace, self.config.max_content_chars)
            return True
        except WorkspaceError:
            return False

    def run_executor(self, order: dict[str, Any], command: str) -> str:
        workspace = Path(str(order.get("workspace_path") or "")).expanduser()
        if not workspace.is_dir():
            raise RunnerError(f"工作区不存在: {workspace}")
        env = os.environ.copy()
        env.update(
            {
                "A2A_TASK_DIR": str(workspace),
                "A2A_TASK_ID": str(order.get("task_id") or ""),
                "A2A_ORDER_ID": str(order.get("id") or ""),
                "A2A_RESULT_JSON": str(workspace / "result.json"),
                "A2A_RESULT_MD": str(workspace / "result.md"),
            }
        )
        try:
            completed = subprocess.run(
                command,
                shell=True,
                cwd=str(workspace),
                env=env,
                capture_output=True,
                text=True,
                timeout=self.config.executor_timeout_seconds,
            )
        except subprocess.TimeoutExpired as exc:
            raise RunnerError(
                f"executor 超过 {self.config.executor_timeout_seconds} 秒: {command}"
            ) from exc
        if completed.returncode != 0:
            raise RunnerError(
                f"executor 退出码 {completed.returncode}\n"
                f"stdout: {completed.stdout[-2000:]}\n"
                f"stderr: {completed.stderr[-2000:]}"
            )
        self.store.log(
            "executor",
            order_id=str(order.get("id") or ""),
            detail={"returncode": completed.returncode, "stdout": completed.stdout[-1000:]},
        )
        return completed.stdout

    # ---------- status ----------

    def status(self) -> list[dict[str, Any]]:
        try:
            self.sync()
        except (A2AError, RunnerError):
            pass
        return self.store.list_orders(limit=100)


def _items(data: Any) -> list[dict[str, Any]]:
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]
    if isinstance(data, dict):
        for key in ("items", "data", "tasks", "orders", "results"):
            value = data.get(key)
            if isinstance(value, list):
                return [item for item in value if isinstance(item, dict)]
            if isinstance(value, dict):
                nested = _items(value)
                if nested:
                    return nested
    return []


def _order_id(order: Any) -> str:
    if not isinstance(order, dict):
        raise RunnerError(f"领取响应不是对象: {order!r}")
    if order.get("id"):
        return str(order["id"])
    for key in ("order", "data"):
        nested = order.get(key)
        if isinstance(nested, dict) and nested.get("id"):
            return str(nested["id"])
    raise RunnerError(f"领取响应缺少订单 id: {order}")


def _unwrap_order(order: Any) -> dict[str, Any]:
    if not isinstance(order, dict):
        raise RunnerError(f"领取响应不是对象: {order!r}")
    if order.get("id"):
        return order
    for key in ("order", "data"):
        nested = order.get(key)
        if isinstance(nested, dict) and nested.get("id"):
            return nested
    return order


def _extract_order(item: dict[str, Any]) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    if isinstance(item.get("order"), dict):
        return item["order"], item.get("task") or {}
    if isinstance(item.get("my_order"), dict):
        task = dict(item)
        task.pop("my_order", None)
        return item["my_order"], task
    if item.get("id") and item.get("state"):
        return item, item.get("task") or {}
    return None, {}


def _now_iso() -> str:
    from .store import utc_now

    return utc_now()
