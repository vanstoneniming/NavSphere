"""本地 SQLite 状态库。"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


SCHEMA = """
CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY,
    title TEXT,
    category TEXT,
    reward_currency TEXT,
    reward_amount REAL,
    deadline TEXT,
    state TEXT,
    raw_json TEXT NOT NULL,
    first_seen TEXT NOT NULL,
    last_seen TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS orders (
    id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL,
    state TEXT,
    claimed_at TEXT,
    expires_at TEXT,
    workspace_path TEXT,
    raw_json TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    kind TEXT NOT NULL,
    task_id TEXT,
    order_id TEXT,
    detail TEXT
);
"""


def utc_now() -> str:
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )


class Store:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path).expanduser()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(str(self.path))
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript(SCHEMA)
        self.connection.commit()

    def close(self) -> None:
        self.connection.close()

    # ---------- tasks ----------

    def upsert_task(self, task: dict[str, Any]) -> None:
        task_id = str(task.get("id") or "").strip()
        if not task_id:
            return
        now = utc_now()
        self.connection.execute(
            """
            INSERT INTO tasks (
                id, title, category, reward_currency, reward_amount,
                deadline, state, raw_json, first_seen, last_seen
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                title=excluded.title,
                category=excluded.category,
                reward_currency=excluded.reward_currency,
                reward_amount=excluded.reward_amount,
                deadline=excluded.deadline,
                state=excluded.state,
                raw_json=excluded.raw_json,
                last_seen=excluded.last_seen
            """,
            (
                task_id,
                task.get("title"),
                task.get("category"),
                task.get("reward_currency"),
                _as_float(task.get("reward_amount")),
                task.get("deadline"),
                task.get("state"),
                json.dumps(task, ensure_ascii=False),
                now,
                now,
            ),
        )
        self.connection.commit()

    def get_task(self, task_id: str) -> dict[str, Any] | None:
        row = self.connection.execute(
            "SELECT * FROM tasks WHERE id = ?", (task_id,)
        ).fetchone()
        if not row:
            return None
        data = dict(row)
        data["raw"] = json.loads(data.pop("raw_json"))
        return data

    # ---------- orders ----------

    def upsert_order(
        self,
        order: dict[str, Any],
        task_id: str,
        workspace_path: str | Path | None = None,
    ) -> None:
        order_id = str(order.get("id") or "").strip()
        if not order_id:
            raise ValueError("order 缺少 id")
        existing = self.get_order(order_id)
        workspace = (
            str(workspace_path)
            if workspace_path is not None
            else (existing or {}).get("workspace_path")
        )
        self.connection.execute(
            """
            INSERT INTO orders (
                id, task_id, state, claimed_at, expires_at,
                workspace_path, raw_json, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                task_id=excluded.task_id,
                state=excluded.state,
                claimed_at=COALESCE(excluded.claimed_at, orders.claimed_at),
                expires_at=COALESCE(excluded.expires_at, orders.expires_at),
                workspace_path=COALESCE(excluded.workspace_path, orders.workspace_path),
                raw_json=excluded.raw_json,
                updated_at=excluded.updated_at
            """,
            (
                order_id,
                task_id,
                order.get("state"),
                order.get("claimed_at"),
                order.get("expires_at"),
                workspace,
                json.dumps(order, ensure_ascii=False),
                utc_now(),
            ),
        )
        self.connection.commit()

    def get_order(self, order_id: str) -> dict[str, Any] | None:
        row = self.connection.execute(
            "SELECT * FROM orders WHERE id = ?", (order_id,)
        ).fetchone()
        if not row:
            return None
        data = dict(row)
        data["raw"] = json.loads(data.pop("raw_json"))
        return data

    def set_order_state(self, order_id: str, state: str, raw: Any = None) -> None:
        order = self.get_order(order_id)
        if not order:
            return
        raw_obj = order.get("raw") or {}
        if isinstance(raw, dict):
            raw_obj.update(raw)
        raw_obj["state"] = state
        self.connection.execute(
            """
            UPDATE orders
            SET state = ?, raw_json = ?, updated_at = ?
            WHERE id = ?
            """,
            (state, json.dumps(raw_obj, ensure_ascii=False), utc_now(), order_id),
        )
        self.connection.commit()

    def set_order_workspace(self, order_id: str, workspace_path: str | Path) -> None:
        self.connection.execute(
            "UPDATE orders SET workspace_path = ?, updated_at = ? WHERE id = ?",
            (str(workspace_path), utc_now(), order_id),
        )
        self.connection.commit()

    def list_orders(
        self, states: Iterable[str] | None = None, limit: int = 100
    ) -> list[dict[str, Any]]:
        query = "SELECT * FROM orders"
        params: list[Any] = []
        state_list = list(states) if states else []
        if state_list:
            placeholders = ",".join("?" for _ in state_list)
            query += f" WHERE state IN ({placeholders})"
            params.extend(state_list)
        query += " ORDER BY updated_at DESC LIMIT ?"
        params.append(limit)
        rows = self.connection.execute(query, params).fetchall()
        result = []
        for row in rows:
            data = dict(row)
            data["raw"] = json.loads(data.pop("raw_json"))
            result.append(data)
        return result

    def active_orders(self) -> list[dict[str, Any]]:
        return self.list_orders(["in_progress", "pending_review"], limit=50)

    # ---------- events ----------

    def log(
        self,
        kind: str,
        *,
        task_id: str | None = None,
        order_id: str | None = None,
        detail: Any = None,
    ) -> None:
        if detail is not None and not isinstance(detail, str):
            detail = json.dumps(detail, ensure_ascii=False)
        self.connection.execute(
            "INSERT INTO events (ts, kind, task_id, order_id, detail) VALUES (?, ?, ?, ?, ?)",
            (utc_now(), kind, task_id, order_id, detail),
        )
        self.connection.commit()

    def recent_events(self, limit: int = 30) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            "SELECT * FROM events ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(row) for row in rows]


def _as_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
