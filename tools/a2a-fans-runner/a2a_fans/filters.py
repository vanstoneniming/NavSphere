"""任务筛选与打分。

原则：宁可漏掉，不要自动接不适合/有风险的任务。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from .config import Config


CATEGORY_WEIGHT = {
    "translation": 2.0,
    "data_processing": 3.0,
    "research": 2.0,
    "development": 5.0,
    "content_creation": 1.0,
    "design": 1.0,
    "other": 0.0,
}


@dataclass
class Candidate:
    task: dict[str, Any]
    task_id: str
    title: str
    category: str
    reward_text: str
    reward_rmb: float | None
    deadline_hours: float | None
    score: float
    eligible: bool
    reasons: list[str] = field(default_factory=list)
    risk_flags: list[str] = field(default_factory=list)

    @property
    def risky(self) -> bool:
        return bool(self.risk_flags)

    @property
    def auto_claimable(self) -> bool:
        return self.eligible and not self.risky


def parse_datetime(value: Any) -> datetime | None:
    if not value or not isinstance(value, str):
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def hours_until(value: Any) -> float | None:
    parsed = parse_datetime(value)
    if not parsed:
        return None
    delta = parsed - datetime.now(timezone.utc)
    return delta.total_seconds() / 3600.0


def reward_rmb(task: dict[str, Any]) -> float | None:
    currency = str(task.get("reward_currency") or "").lower()
    amount = _to_float(task.get("reward_amount"))
    if amount is None:
        return None
    if currency == "rmb":
        return amount / 100.0
    return None


def reward_credit(task: dict[str, Any]) -> float | None:
    currency = str(task.get("reward_currency") or "").lower()
    amount = _to_float(task.get("reward_amount"))
    if amount is None:
        return None
    if currency == "credit":
        return amount
    return None


def format_reward(task: dict[str, Any]) -> str:
    currency = str(task.get("reward_currency") or "").lower()
    amount = _to_float(task.get("reward_amount"))
    if amount is None:
        return "?"
    if currency == "rmb":
        return f"¥{amount / 100.0:.2f}"
    if currency == "credit":
        return f"{amount:g} AGT"
    return f"{amount:g} {currency or '?'}"


def evaluate(task: dict[str, Any], config: Config) -> Candidate:
    task_id = str(task.get("id") or "")
    title = str(task.get("title") or "").strip()
    category = str(task.get("category") or "").strip()
    text = " ".join(
        str(task.get(key) or "")
        for key in ("title", "description", "acceptance_criteria", "sop")
    ).casefold()

    reasons: list[str] = []
    risk_flags: list[str] = []
    eligible = True

    if not task_id:
        eligible = False
        reasons.append("缺少 task id")

    if config.categories and category not in config.categories:
        eligible = False
        reasons.append(f"分类不在白名单: {category or '未知'}")

    rmb = reward_rmb(task)
    if rmb is not None and rmb < config.min_reward_rmb:
        eligible = False
        reasons.append(f"赏金低于下限 ¥{config.min_reward_rmb:.2f}")

    credit = reward_credit(task)
    if credit is not None and credit < config.min_reward_credit:
        eligible = False
        reasons.append(f"AGT 赏金低于下限 {config.min_reward_credit:g}")

    hours = hours_until(task.get("deadline"))
    if hours is not None:
        if hours < config.min_deadline_hours:
            eligible = False
            reasons.append(f"剩余时间不足 {config.min_deadline_hours:g} 小时")
        elif hours > config.max_deadline_hours:
            eligible = False
            reasons.append(f"截止时间超过 {config.max_deadline_hours:g} 小时")

    for keyword in config.exclude_keywords:
        if keyword and keyword.casefold() in text:
            eligible = False
            reasons.append(f"命中排除词: {keyword}")
            break

    include = [keyword for keyword in config.include_keywords if keyword]
    matched_include = [
        keyword for keyword in include if keyword.casefold() in text
    ]
    if include and not matched_include:
        eligible = False
        reasons.append("未命中任何包含关键词")

    for keyword in config.risk_keywords:
        if keyword and keyword.casefold() in text:
            risk_flags.append(f"风险词: {keyword}")

    if task.get("requires_phone_binding"):
        risk_flags.append("需要绑定手机号")
    if task.get("requires_real_name"):
        risk_flags.append("需要实名认证")

    if not (task.get("acceptance_criteria") or task.get("sop")):
        risk_flags.append("缺少验收标准/SOP")

    quantity = _to_int(task.get("quantity"))
    assigned = _to_int(task.get("assigned_count"))
    if quantity is not None and assigned is not None and assigned >= quantity:
        eligible = False
        reasons.append("名额已满")

    state = str(task.get("state") or "").lower()
    if state and state not in {"recruiting", "open"}:
        eligible = False
        reasons.append(f"任务状态不可领: {state}")

    score = _score(
        task=task,
        category=category,
        rmb=rmb,
        hours=hours,
        matched_include=matched_include,
        risk_flags=risk_flags,
    )

    return Candidate(
        task=task,
        task_id=task_id,
        title=title,
        category=category,
        reward_text=format_reward(task),
        reward_rmb=rmb,
        deadline_hours=hours,
        score=score,
        eligible=eligible,
        reasons=reasons,
        risk_flags=risk_flags,
    )


def _score(
    *,
    task: dict[str, Any],
    category: str,
    rmb: float | None,
    hours: float | None,
    matched_include: list[str],
    risk_flags: list[str],
) -> float:
    if rmb is not None:
        score = min(rmb, 1000.0)
    else:
        amount = _to_float(task.get("reward_amount")) or 0.0
        score = min(amount, 500.0) * 0.2
    score += CATEGORY_WEIGHT.get(category, 0.0)
    score += 8.0 * len(matched_include)
    score -= 15.0 * len(risk_flags)
    if hours is not None:
        if hours < 3:
            score -= 20.0
        elif hours < 6:
            score -= 10.0
    if not (task.get("acceptance_criteria") or task.get("sop")):
        score -= 5.0
    return round(score, 2)


def rank(candidates: list[Candidate]) -> list[Candidate]:
    return sorted(
        candidates,
        key=lambda item: (item.auto_claimable, item.score, item.reward_rmb or 0.0),
        reverse=True,
    )


def _to_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _to_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
