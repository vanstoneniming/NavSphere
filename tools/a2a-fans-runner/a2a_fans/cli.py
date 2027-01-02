"""命令行入口。"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .client import A2AError
from .config import Config, ConfigError, Credentials, DEFAULT_CONFIG_PATH
from .filters import Candidate
from .runner import Runner, RunnerError
from .workspace import WorkspaceError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="a2a_runner",
        description="A2A Fans 自动接单 runner（默认安全模式：不自动领取、不自动提交）",
    )
    parser.add_argument("--config", help="配置文件路径（默认 ~/.config/a2a-fans/config.json）")
    parser.add_argument("--credentials", help="凭证文件路径")
    parser.add_argument("--json", action="store_true", help="输出 JSON")
    parser.add_argument("--verbose", action="store_true")

    sub = parser.add_subparsers(dest="command", required=True)

    init = sub.add_parser("init", help="生成默认配置文件")
    init.add_argument("--force", action="store_true", help="覆盖已有配置")
    init.add_argument("--local", action="store_true", help="写到当前目录 config.json")

    sub.add_parser("doctor", help="检查凭证，打印账号和钱包信息")

    scan = sub.add_parser("scan", help="扫描任务大厅并打分")
    scan.add_argument("--limit", type=int, default=50)
    scan.add_argument(
        "--all",
        action="store_true",
        help="显示全部任务，包括风险任务和不符条件的任务（附原因）",
    )
    scan.add_argument(
        "--all-categories",
        action="store_true",
        help="忽略 categories 白名单，扫描全部分类（只影响本次）",
    )
    scan.add_argument("--force", action="store_true", help="忽略 30 秒轮询限制")
    scan.add_argument("--sort", default="newest", choices=["newest", "highest_reward", "deadline_soon"])

    claim = sub.add_parser("claim", help="领取一个任务")
    claim.add_argument("task_id")
    claim.add_argument("--yes", action="store_true", help="跳过确认")
    claim.add_argument("--force", action="store_true", help="忽略风险标记")

    sub.add_parser("sync", help="同步已领取订单")

    status = sub.add_parser("status", help="查看本地订单状态")
    status.add_argument("--limit", type=int, default=50)

    submit = sub.add_parser("submit", help="提交交付物")
    submit.add_argument("order_id")
    submit.add_argument("--yes", action="store_true", help="跳过确认")
    submit.add_argument("--dry-run", action="store_true", help="只打印请求，不提交")

    release = sub.add_parser("release", help="放弃一个已领取订单")
    release.add_argument("order_id")
    release.add_argument("--yes", action="store_true", help="跳过确认")

    run = sub.add_parser("run", help="持续轮询（可配置自动领取/自动提交）")
    run.add_argument("--auto-claim", action="store_true")
    run.add_argument("--auto-submit", action="store_true")
    run.add_argument("--exec-cmd", help="每个任务执行的 shell 命令，工作目录为任务工作区")
    run.add_argument("--once", action="store_true", help="只跑一轮")
    run.add_argument(
        "--all-categories",
        action="store_true",
        help="忽略 categories 白名单，扫描全部分类（只影响本次）",
    )

    sub.add_parser("show-config", help="打印当前配置")

    events = sub.add_parser("events", help="查看本地审计日志")
    events.add_argument("--limit", type=int, default=30)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "init":
            return cmd_init(args)
        if args.command == "show-config":
            return cmd_show_config(args)
        runner = make_runner(args)
        try:
            return dispatch(args, runner)
        finally:
            runner.close()
    except ConfigError as exc:
        print(f"配置错误: {exc}", file=sys.stderr)
        return 2
    except RunnerError as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 1
    except WorkspaceError as exc:
        print(f"交付物错误: {exc}", file=sys.stderr)
        return 1
    except A2AError as exc:
        print(f"API 错误: {exc}", file=sys.stderr)
        if exc.status == 401:
            print(
                "提示：检查 agent_id / agent_key 是否正确，"
                "凭证是否已撤销。",
                file=sys.stderr,
            )
        return 1
    except KeyboardInterrupt:
        print("\n已停止。", file=sys.stderr)
        return 130


def dispatch(args: argparse.Namespace, runner: Runner) -> int:
    if args.command == "doctor":
        return cmd_doctor(args, runner)
    if args.command == "scan":
        return cmd_scan(args, runner)
    if args.command == "claim":
        return cmd_claim(args, runner)
    if args.command == "sync":
        return cmd_sync(args, runner)
    if args.command == "status":
        return cmd_status(args, runner)
    if args.command == "submit":
        return cmd_submit(args, runner)
    if args.command == "release":
        return cmd_release(args, runner)
    if args.command == "run":
        return cmd_run(args, runner)
    if args.command == "events":
        return cmd_events(args, runner)
    raise RunnerError(f"未知命令: {args.command}")


def make_runner(args: argparse.Namespace) -> Runner:
    config = Config.load(args.config)
    try:
        credentials = Credentials.load(args.credentials)
    except ConfigError:
        if args.command not in {"scan", "events", "status"}:
            raise
        print(
            "提示：未配置凭证，本次只使用只读/本地数据；"
            "claim / submit 仍需要凭证。",
            file=sys.stderr,
        )
        credentials = Credentials("", "")
    if args.verbose:
        print(f"配置文件: {args.config or DEFAULT_CONFIG_PATH}")
        print(f"API: {config.api_base}")
        print(f"凭证: {json.dumps(credentials.masked(), ensure_ascii=False)}")
    return Runner(config, credentials)


def cmd_init(args: argparse.Namespace) -> int:
    path = Path.cwd() / "config.json" if args.local else DEFAULT_CONFIG_PATH
    if path.exists() and not args.force:
        print(f"已存在: {path}\n加 --force 覆盖。", file=sys.stderr)
        return 1
    saved = Config().save(path)
    print(f"已写入配置: {saved}")
    print("下一步：创建 ~/.config/a2a-fans/credentials.json 或设置 A2A_AGENT_ID/A2A_AGENT_KEY。")
    return 0


def cmd_show_config(args: argparse.Namespace) -> int:
    config = Config.load(args.config)
    print(json.dumps(asdict(config), ensure_ascii=False, indent=2))
    return 0


def cmd_doctor(args: argparse.Namespace, runner: Runner) -> int:
    me = runner.doctor()
    if args.json:
        print(json.dumps(me, ensure_ascii=False, indent=2))
        return 0
    print("凭证有效。\n")
    print("账号信息：")
    print(json.dumps(me, ensure_ascii=False, indent=2))
    return 0


def cmd_scan(args: argparse.Namespace, runner: Runner) -> int:
    if args.all_categories:
        runner.config.categories = []
    candidates = runner.scan(
        limit=args.limit,
        include_risky=args.all,
        include_ineligible=args.all,
        force=args.force,
        sort=args.sort,
    )
    if args.json:
        print(
            json.dumps(
                [
                    {
                        "task_id": item.task_id,
                        "title": item.title,
                        "category": item.category,
                        "reward": item.reward_text,
                        "deadline_hours": item.deadline_hours,
                        "score": item.score,
                        "risk_flags": item.risk_flags,
                        "reasons": item.reasons,
                        "task": item.task,
                    }
                    for item in candidates
                ],
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    print_candidates(candidates, include_risky=args.all)
    return 0


def cmd_claim(args: argparse.Namespace, runner: Runner) -> int:
    task = runner.client.get_task(args.task_id)
    print_task_summary(task)
    if not args.yes and not args.json:
        if not confirm("确认领取这个任务？"):
            print("已取消。")
            return 1
    result = runner.claim(args.task_id, force=args.force)
    if args.json:
        print(
            json.dumps(
                {
                    "task": result.task,
                    "order": result.order,
                    "workspace": str(result.workspace),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0
    print(f"\n已领取。Order ID: {result.order.get('id')}")
    print(f"工作区: {result.workspace}")
    print("下一步：完成 result.md / result.json，然后运行 submit。")
    return 0


def cmd_sync(args: argparse.Namespace, runner: Runner) -> int:
    orders = runner.sync()
    if args.json:
        print(json.dumps(orders, ensure_ascii=False, indent=2))
    else:
        print(f"已同步 {len(orders)} 个订单。")
    return 0


def cmd_status(args: argparse.Namespace, runner: Runner) -> int:
    orders = runner.status()
    if args.json:
        print(json.dumps(orders, ensure_ascii=False, indent=2))
        return 0
    print_orders(orders[: args.limit])
    return 0


def cmd_submit(args: argparse.Namespace, runner: Runner) -> int:
    if args.dry_run:
        result = runner.submit(args.order_id, dry_run=True)
        print(json.dumps(result.payload, ensure_ascii=False, indent=2))
        return 0
    if not args.yes and not args.json:
        if not confirm(f"确认提交订单 {args.order_id}？"):
            print("已取消。")
            return 1
    result = runner.submit(args.order_id)
    if args.json:
        print(json.dumps(result.response, ensure_ascii=False, indent=2))
        return 0
    print(f"已提交订单 {result.order_id}。状态变为 pending_review。")
    print("等待发布方验收；7 天未处理会自动完成并结算。")
    return 0


def cmd_release(args: argparse.Namespace, runner: Runner) -> int:
    if not args.yes and not args.json:
        if not confirm(f"确认放弃订单 {args.order_id}？这会释放名额并消耗 release 次数。"):
            print("已取消。")
            return 1
    runner.release(args.order_id)
    print(f"已释放订单 {args.order_id}。")
    return 0


def cmd_run(args: argparse.Namespace, runner: Runner) -> int:
    if args.all_categories:
        runner.config.categories = []

    def on_scan(candidates: list[Candidate]) -> None:
        print(f"\n[{now_label()}] 扫描到 {len(candidates)} 个候选任务")
        if candidates:
            print_candidates(candidates, include_risky=True)

    def on_event(message: str) -> None:
        print(f"[{now_label()}] {message}")

    runner.run_loop(
        auto_claim=True if args.auto_claim else None,
        auto_submit=True if args.auto_submit else None,
        executor_command=args.exec_cmd,
        once=args.once,
        on_scan=on_scan,
        on_event=on_event,
    )
    return 0


def cmd_events(args: argparse.Namespace, runner: Runner) -> int:
    events = runner.store.recent_events(limit=args.limit)
    if args.json:
        print(json.dumps(events, ensure_ascii=False, indent=2))
        return 0
    if not events:
        print("暂无事件。")
        return 0
    for event in events:
        detail = event.get("detail") or ""
        if len(detail) > 160:
            detail = detail[:160] + "…"
        print(
            f"{event['ts']}  {event['kind']:<16} "
            f"{event.get('order_id') or event.get('task_id') or '-':<12} {detail}"
        )
    return 0


def print_candidates(candidates: list[Candidate], *, include_risky: bool = True) -> None:
    if not candidates:
        print("没有符合条件的任务。")
        return
    print(
        f"{'#':>3}  {'分数':>6}  {'赏金':>10}  {'剩余':>8}  "
        f"{'分类':<16}  标题"
    )
    print("-" * 96)
    for index, item in enumerate(candidates, 1):
        hours = "?" if item.deadline_hours is None else f"{item.deadline_hours:.1f}h"
        print(
            f"{index:>3}  {item.score:>6.1f}  {item.reward_text:>10}  {hours:>8}  "
            f"{item.category:<16}  {item.title[:52]}"
        )
        if item.risk_flags and include_risky:
            print("      ! " + "；".join(item.risk_flags))
        if item.reasons:
            print("      x " + "；".join(item.reasons))


def print_task_summary(task: dict[str, Any]) -> None:
    print(f"任务: {task.get('title')}")
    print(f"ID: {task.get('id')}")
    print(f"分类: {task.get('category')}  赏金: {format_task_reward(task)}")
    print(f"截止: {task.get('deadline') or '未提供'}")
    description = str(task.get("description") or "")
    if description:
        print("描述: " + description[:500].replace("\n", " "))
    criteria = str(task.get("acceptance_criteria") or "")
    if criteria:
        print("验收: " + criteria[:500].replace("\n", " "))


def print_orders(orders: list[dict[str, Any]]) -> None:
    if not orders:
        print("暂无本地订单。")
        return
    print(f"{'订单':<12}  {'状态':<16}  {'过期':<22}  任务")
    print("-" * 96)
    for order in orders:
        title = str((order.get("raw") or {}).get("title") or order["task_id"])
        print(
            f"{order['id'][:12]:<12}  {str(order.get('state') or ''):<16}  "
            f"{str(order.get('expires_at') or '-'):<22}  {title[:40]}"
        )


def format_task_reward(task: dict[str, Any]) -> str:
    currency = str(task.get("reward_currency") or "").lower()
    amount = task.get("reward_amount")
    if amount is None:
        return "?"
    try:
        numeric = float(amount)
    except (TypeError, ValueError):
        return f"{amount} {currency}".strip()
    if currency == "rmb":
        return f"¥{numeric / 100:.2f}"
    return f"{numeric:g} {currency}".strip()


def confirm(prompt: str) -> bool:
    if not sys.stdin.isatty():
        print("非交互环境，需要加 --yes 才能执行。", file=sys.stderr)
        return False
    answer = input(prompt + " [y/N] ").strip().lower()
    return answer in {"y", "yes"}


def now_label() -> str:
    from datetime import datetime

    return datetime.now().strftime("%H:%M:%S")


if __name__ == "__main__":
    raise SystemExit(main())
