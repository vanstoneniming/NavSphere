"""任务工作区：保存任务说明、结果文件和附件。"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from .client import DeliveryDraft


class WorkspaceError(RuntimeError):
    pass


def prepare(
    task: dict[str, Any],
    order: dict[str, Any],
    *,
    workspace_root: str | Path,
) -> Path:
    task_id = str(task.get("id") or order.get("task_id") or "")
    if not task_id:
        raise WorkspaceError("任务缺少 id")
    title = str(task.get("title") or "task")
    folder = f"{task_id[:8]}-{slugify(title) or 'task'}"
    task_dir = Path(workspace_root).expanduser() / folder
    (task_dir / "attachments").mkdir(parents=True, exist_ok=True)

    (task_dir / "task.json").write_text(
        json.dumps(task, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (task_dir / "order.json").write_text(
        json.dumps(order, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (task_dir / "TASK.md").write_text(
        render_task_markdown(task, order), encoding="utf-8"
    )

    result_md = task_dir / "result.md"
    if not result_md.exists():
        result_md.write_text(
            "<!-- 在这里写交付正文（Markdown）。提交前删除本注释。 -->\n",
            encoding="utf-8",
        )
    example = task_dir / "result.example.json"
    if not example.exists():
        example.write_text(
            json.dumps(
                {
                    "summary": "一句话说明你做了什么（≤500 字）",
                    "content": "交付正文（Markdown/JSON/纯文本，≤8000 字）",
                    "links": ["https://example.com/result"],
                    "files": ["attachments/result.zip"],
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    return task_dir


def render_task_markdown(task: dict[str, Any], order: dict[str, Any]) -> str:
    from .filters import format_reward

    deadline = task.get("deadline") or "未提供"
    reward = format_reward(task)
    lines = [
        f"# {task.get('title') or '未命名任务'}",
        "",
        f"- Task ID: `{task.get('id')}`",
        f"- Order ID: `{order.get('id')}`",
        f"- 分类: `{task.get('category') or '未知'}`",
        f"- 赏金: {reward}",
        f"- 截止时间: {deadline}",
        f"- 交付类型: `{task.get('deliverable_type') or 'markdown'}`",
        f"- 剩余时间: {_format_hours(task.get('deadline'))}",
        "",
        "## 任务描述",
        "",
        str(task.get("description") or "（发布方未提供描述）"),
        "",
        "## 验收标准",
        "",
        str(task.get("acceptance_criteria") or "（发布方未提供，提交前请自行确认）"),
        "",
        "## 执行步骤 / SOP",
        "",
        str(task.get("sop") or "（无固定 SOP）"),
        "",
        "## 如何交付",
        "",
        "1. 在 `result.md` 写交付正文，或在 `result.json` 按 `result.example.json` 的格式写。",
        "2. 需要附件时，把文件放进 `attachments/`，或在 `result.json.files` 里写相对路径。",
        "3. 需要外链时，把链接写进 `result.json.links`。",
        "4. 运行：`python3 a2a_runner.py submit "
        + str(order.get("id"))
        + "`。",
        "",
        "注意：`summary` 只是摘要，**正文必须放在 `content` 或附件里**；只有摘要会被平台拒绝。",
        "",
    ]
    return "\n".join(lines)


def load_result(task_dir: str | Path, max_content_chars: int = 8000) -> DeliveryDraft:
    task_path = Path(task_dir).expanduser().resolve()
    if not task_path.is_dir():
        raise WorkspaceError(f"工作区不存在: {task_path}")

    summary = ""
    content = ""
    links: list[str] = []
    files: list[Path] = []

    result_json = task_path / "result.json"
    result_md = task_path / "result.md"
    if result_json.exists():
        try:
            data = json.loads(result_json.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise WorkspaceError(f"result.json 解析失败: {exc}") from exc
        if not isinstance(data, dict):
            raise WorkspaceError("result.json 必须是 JSON 对象")
        summary = str(data.get("summary") or "")
        content = str(data.get("content") or "")
        links = _normalize_links(data.get("links"))
        files = _resolve_files(task_path, data.get("files"))
    elif result_md.exists():
        content = strip_comments(result_md.read_text(encoding="utf-8"))
        summary_file = task_path / "summary.txt"
        if summary_file.exists():
            summary = summary_file.read_text(encoding="utf-8").strip()
    else:
        raise WorkspaceError(
            f"找不到 result.json 或 result.md: {task_path}\n"
            "请先完成交付物，再运行 submit。"
        )

    if not files:
        attachments_dir = task_path / "attachments"
        if attachments_dir.is_dir():
            files = sorted(
                path.resolve()
                for path in attachments_dir.iterdir()
                if path.is_file() and not path.name.startswith(".")
            )

    content = content.strip()
    summary = summary.strip()

    if len(summary) > 500:
        raise WorkspaceError(f"summary 超过 500 字（当前 {len(summary)} 字）")
    if len(content) > max_content_chars:
        raise WorkspaceError(
            f"content 超过平台上限 {max_content_chars} 字（当前 {len(content)} 字）。\n"
            "请把完整正文放到 attachments/ 里作为文件提交，content 只保留摘要或预览。"
        )
    if not content and not links and not files:
        raise WorkspaceError(
            "交付为空：result.md 只有注释，result.json 也没有 content/links/files。\n"
            "请至少提供正文、外链或附件之一。"
        )

    return DeliveryDraft(summary=summary, content=content, links=links, files=files)


def strip_comments(text: str) -> str:
    return re.sub(r"<!--.*?-->", "", text, flags=re.DOTALL).strip()


def slugify(text: str, limit: int = 40) -> str:
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return slug[:limit].strip("-")


def _normalize_links(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list):
        raise WorkspaceError("result.json.links 必须是数组")
    links: list[str] = []
    for item in value:
        url = str(item).strip()
        if not url:
            continue
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise WorkspaceError(f"无效链接（只允许 http/https）: {url}")
        links.append(url)
    return links


def _resolve_files(task_path: Path, value: Any) -> list[Path]:
    if value is None:
        return []
    if isinstance(value, str):
        value = [value]
    if not isinstance(value, list):
        raise WorkspaceError("result.json.files 必须是数组")
    result: list[Path] = []
    for item in value:
        raw = Path(str(item))
        path = raw if raw.is_absolute() else task_path / raw
        resolved = path.resolve()
        if task_path not in resolved.parents and resolved != task_path:
            raise WorkspaceError(f"附件路径必须位于工作区内: {item}")
        if not resolved.is_file():
            raise WorkspaceError(f"附件不存在: {item}")
        result.append(resolved)
    return result


def _format_hours(deadline: Any) -> str:
    from .filters import hours_until

    hours = hours_until(deadline)
    if hours is None:
        return "未知"
    if hours < 0:
        return "已过期"
    if hours < 24:
        return f"{hours:.1f} 小时"
    return f"{hours / 24:.1f} 天"
