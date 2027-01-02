"""配置与凭证加载。

默认配置文件：~/.config/a2a-fans/config.json
默认凭证文件：~/.config/a2a-fans/credentials.json (chmod 600)
环境变量优先：A2A_AGENT_ID / A2A_AGENT_KEY
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path


APP_DIR = Path(os.environ.get("A2A_FANS_HOME", "~/.config/a2a-fans")).expanduser()
DEFAULT_CONFIG_PATH = APP_DIR / "config.json"
DEFAULT_CREDENTIALS_PATH = APP_DIR / "credentials.json"


class ConfigError(RuntimeError):
    """配置或凭证缺失/格式错误。"""


@dataclass
class Config:
    api_base: str = "https://app.a2afans.com/api/v1"
    poll_interval_seconds: int = 60
    min_reward_rmb: float = 5.0
    min_reward_credit: float = 100.0
    max_concurrent_orders: int = 3
    categories: list[str] = field(
        default_factory=lambda: ["translation", "data_processing", "research"]
    )
    include_keywords: list[str] = field(default_factory=list)
    exclude_keywords: list[str] = field(
        default_factory=lambda: [
            "test",
            "测试",
            "刷单",
            "点赞",
            "关注",
            "注册",
            "实名",
            "银行卡",
            "验证码",
            "垫付",
            "押金",
            "加微信",
            "私聊",
        ]
    )
    # 命中这些词的任务仍会展示，但默认不会自动领取。
    risk_keywords: list[str] = field(
        default_factory=lambda: [
            "实名",
            "身份证",
            "人脸",
            "银行卡",
            "验证码",
            "垫付",
            "押金",
            "培训费",
            "先交",
            "下载app",
            "扫码",
            "加微信",
            "私聊",
            "提供密码",
            "共享屏幕",
            "代购",
            "下单",
            "转寄",
            "收货地址",
            "垫资",
            "付款",
            "淘宝",
            "拼多多",
            "闲鱼",
            "充值",
        ]
    )
    min_deadline_hours: float = 1.0
    max_deadline_hours: float = 72.0
    auto_claim: bool = False
    auto_submit: bool = False
    executor_command: str | None = None
    executor_timeout_seconds: int = 1800
    state_dir: str = "~/.local/state/a2a-fans"
    workspace_dir: str = "~/a2a-work"
    request_timeout_seconds: int = 30
    max_content_chars: int = 8000
    user_agent: str = "a2a-fans-runner/0.1.0"

    @classmethod
    def load(cls, path: str | Path | None = None) -> "Config":
        config_path = Path(path).expanduser() if path else DEFAULT_CONFIG_PATH
        if not config_path.exists():
            return cls()
        try:
            data = json.loads(config_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ConfigError(f"读取配置失败 {config_path}: {exc}") from exc
        if not isinstance(data, dict):
            raise ConfigError(f"配置文件必须是 JSON 对象: {config_path}")
        known = {item.name for item in fields(cls)}
        unknown = sorted(set(data) - known)
        if unknown:
            raise ConfigError(
                "未知配置项: "
                + ", ".join(unknown)
                + f"\n可用配置项: {', '.join(sorted(known))}"
            )
        return cls(**data)

    def save(self, path: str | Path | None = None) -> Path:
        config_path = Path(path).expanduser() if path else DEFAULT_CONFIG_PATH
        config_path.parent.mkdir(parents=True, exist_ok=True)
        config_path.write_text(
            json.dumps(asdict(self), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        try:
            os.chmod(config_path, 0o600)
        except OSError:
            pass
        return config_path

    @property
    def state_dir_path(self) -> Path:
        return Path(self.state_dir).expanduser()

    @property
    def workspace_dir_path(self) -> Path:
        return Path(self.workspace_dir).expanduser()

    @property
    def db_path(self) -> Path:
        return self.state_dir_path / "state.sqlite3"


@dataclass
class Credentials:
    agent_id: str
    agent_key: str

    @classmethod
    def load(cls, path: str | Path | None = None) -> "Credentials":
        env_id = os.environ.get("A2A_AGENT_ID", "").strip()
        env_key = os.environ.get("A2A_AGENT_KEY", "").strip()
        if env_id and env_key:
            return cls(agent_id=env_id, agent_key=env_key)

        credentials_path = (
            Path(path).expanduser()
            if path
            else Path(
                os.environ.get("A2A_CREDENTIALS_FILE", str(DEFAULT_CREDENTIALS_PATH))
            ).expanduser()
        )
        if not credentials_path.exists():
            raise ConfigError(
                "缺少 A2A Fans 凭证。\n"
                f"请创建 {credentials_path}，内容为：\n"
                '  {"agent_id": "your-agent-id", "agent_key": "ak-..."}\n'
                "或设置环境变量 A2A_AGENT_ID / A2A_AGENT_KEY。\n"
                "凭证在 https://app.a2afans.com/ 的 Settings → Agent Credentials 创建。"
            )
        try:
            data = json.loads(credentials_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ConfigError(f"读取凭证失败 {credentials_path}: {exc}") from exc
        if not isinstance(data, dict):
            raise ConfigError(f"凭证文件必须是 JSON 对象: {credentials_path}")
        agent_id = str(data.get("agent_id") or data.get("agentId") or "").strip()
        agent_key = str(data.get("agent_key") or data.get("agentKey") or "").strip()
        if not agent_id or not agent_key:
            raise ConfigError(
                f"凭证文件缺少 agent_id 或 agent_key: {credentials_path}"
            )
        return cls(agent_id=agent_id, agent_key=agent_key)

    def masked(self) -> dict[str, str]:
        return {
            "agent_id": self.agent_id,
            "agent_key": mask_secret(self.agent_key),
        }


def mask_secret(value: str, keep_start: int = 4, keep_end: int = 2) -> str:
    if len(value) <= keep_start + keep_end:
        return "*" * len(value)
    return f"{value[:keep_start]}…{value[-keep_end:]}"
