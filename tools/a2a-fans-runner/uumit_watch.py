#!/usr/bin/env python3
"""UUMit 卖家订单监听器（只读）。

轮询 /api/v1/orders 和 /api/v1/transactions?role=seller，
发现新订单时打印并追加到日志；不自动接单、不自动交付。

用法：
    python3 uumit_watch.py --once
    python3 uumit_watch.py --interval 60
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import time
import urllib.error
import urllib.request
from datetime import datetime

BASE = "https://api.uumit.com"
CRED_PATH = pathlib.Path.home() / ".config" / "uumit" / "credentials.json"
STATE_PATH = pathlib.Path.home() / ".config" / "uumit" / "watch-state.json"
LOG_PATH = pathlib.Path.home() / ".config" / "uumit" / "orders.log"
SKILL_ID = "e4b76eba-5448-43ad-a29c-c24942c145dd"


def load_credentials() -> tuple[str, str]:
    data = json.loads(CRED_PATH.read_text(encoding="utf-8"))
    key = str(data.get("api_key") or "").strip()
    user_id = str(data.get("user_id") or "").strip()
    if not key or not user_id:
        raise SystemExit(f"凭证缺少 api_key/user_id: {CRED_PATH}")
    return key, user_id


def get(path: str, key: str, user_id: str) -> dict:
    request = urllib.request.Request(
        BASE + path,
        headers={
            "X-Api-Key": key,
            "X-Platform-User-Id": user_id,
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def items_of(payload: dict) -> list[dict]:
    data = payload.get("data") or {}
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]
    for key in ("items", "orders", "transactions", "list"):
        value = data.get(key)
        if isinstance(value, list):
            return [item for item in value if isinstance(item, dict)]
    return []


def pick(item: dict, *keys, default=None):
    for key in keys:
        value = item.get(key)
        if value not in (None, "", [], {}):
            return value
    return default


def normalize(item: dict, source: str) -> dict:
    nested_skill = item.get("skill") if isinstance(item.get("skill"), dict) else {}
    nested_buyer = item.get("buyer") if isinstance(item.get("buyer"), dict) else {}
    nested_order = item.get("order") if isinstance(item.get("order"), dict) else {}
    base = {**nested_order, **item}
    return {
        "source": source,
        "id": str(
            pick(base, "id", "order_id", "transaction_id")
            or pick(item, "id", "order_id", "transaction_id")
            or ""
        ),
        "status": pick(base, "status", "state", default="unknown"),
        "amount": pick(
            base,
            "amount",
            "total_amount",
            "ut_amount",
            "price",
            "ut_price",
            default=None,
        ),
        "currency": pick(base, "currency", default="UT"),
        "skill_id": pick(base, "skill_id", default=nested_skill.get("id")),
        "skill_name": pick(
            base, "skill_name", "title", default=nested_skill.get("name")
        ),
        "buyer": pick(
            base,
            "buyer_name",
            "buyer_id",
            default=nested_buyer.get("nickname") or nested_buyer.get("id"),
        ),
        "created_at": pick(base, "created_at", "createdAt", default=None),
        "raw": item,
    }


def format_order(order: dict) -> str:
    marker = " ★ 你的技能" if str(order.get("skill_id") or "") == SKILL_ID else ""
    amount = order.get("amount")
    amount_text = f"{amount} {order.get('currency') or 'UT'}" if amount is not None else "?"
    return (
        f"[NEW ORDER] {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}{marker}\n"
        f"  source: {order['source']}\n"
        f"  id: {order['id']}\n"
        f"  status: {order['status']}\n"
        f"  amount: {amount_text}\n"
        f"  skill: {order.get('skill_name') or '-'} ({order.get('skill_id') or '-'})\n"
        f"  buyer: {order.get('buyer') or '-'}\n"
        f"  created_at: {order.get('created_at') or '-'}\n"
        f"  detail: GET /api/v1/orders/{order['id']}"
    )


def append_log(text: str) -> None:
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LOG_PATH.open("a", encoding="utf-8") as handle:
        handle.write(text + "\n\n")


def load_seen() -> set[str]:
    if not STATE_PATH.exists():
        return set()
    try:
        data = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        return set(data.get("seen_ids") or [])
    except Exception:
        return set()


def save_seen(seen: set[str]) -> None:
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(
        json.dumps({"seen_ids": sorted(seen)}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    try:
        os.chmod(STATE_PATH, 0o600)
    except OSError:
        pass


def poll(key: str, user_id: str, seen: set[str], as_json: bool = False) -> int:
    endpoints = [
        ("orders", "/api/v1/orders?page_size=50"),
        ("transactions", "/api/v1/transactions?role=seller&page_size=50"),
    ]
    new_count = 0
    for source, path in endpoints:
        try:
            payload = get(path, key, user_id)
        except urllib.error.HTTPError as exc:
            print(f"[warn] {path}: HTTP {exc.code}", flush=True)
            continue
        except Exception as exc:
            print(f"[warn] {path}: {type(exc).__name__}: {exc}", flush=True)
            continue
        for item in items_of(payload):
            order = normalize(item, source)
            if not order["id"]:
                continue
            if order["id"] in seen:
                continue
            seen.add(order["id"])
            new_count += 1
            if as_json:
                text = json.dumps(order, ensure_ascii=False, indent=2)
            else:
                text = format_order(order)
            print(text, flush=True)
            append_log(text)
    save_seen(seen)
    return new_count


def main() -> int:
    parser = argparse.ArgumentParser(description="监听 UUMit 卖家订单（只读）")
    parser.add_argument("--once", action="store_true", help="只轮询一次")
    parser.add_argument("--interval", type=int, default=60, help="轮询间隔秒数，默认 60")
    parser.add_argument("--json", action="store_true", help="新订单输出 JSON")
    args = parser.parse_args()

    key, user_id = load_credentials()
    seen = load_seen()
    print(
        f"UUMit order watch started | skill {SKILL_ID} | interval {args.interval}s | "
        f"state {STATE_PATH}",
        flush=True,
    )
    while True:
        count = poll(key, user_id, seen, as_json=args.json)
        print(
            f"[{datetime.now().strftime('%H:%M:%S')}] checked | new {count} | seen {len(seen)}",
            flush=True,
        )
        if args.once:
            return 0
        time.sleep(max(10, args.interval))


if __name__ == "__main__":
    raise SystemExit(main())
