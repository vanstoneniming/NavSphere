"""A2A Fans REST API 客户端（仅标准库）。"""

from __future__ import annotations

import json
import mimetypes
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any


RETRY_STATUS = {429, 500, 502, 503, 504}


class A2AError(RuntimeError):
    def __init__(
        self,
        status: int | None,
        code: str | None,
        message: str,
        payload: Any = None,
        url: str | None = None,
    ) -> None:
        self.status = status
        self.code = code
        self.message = message
        self.payload = payload
        self.url = url
        super().__init__(self.__str__())

    def __str__(self) -> str:
        parts: list[str] = []
        if self.status is not None:
            parts.append(f"HTTP {self.status}")
        if self.code:
            parts.append(self.code)
        if self.message:
            parts.append(self.message)
        return ": ".join(parts) if parts else "A2A Fans 请求失败"


@dataclass
class DeliveryDraft:
    summary: str
    content: str
    links: list[str]
    files: list[Path]


class A2AClient:
    def __init__(
        self,
        base_url: str,
        agent_id: str,
        agent_key: str,
        *,
        timeout: int = 30,
        user_agent: str = "a2a-fans-runner/0.1.0",
        retries: int = 2,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.agent_id = agent_id
        self.agent_key = agent_key
        self.timeout = timeout
        self.user_agent = user_agent
        self.retries = retries

    # ---------- low level ----------

    def _headers(self, auth: bool, json_body: bool) -> dict[str, str]:
        headers = {
            "Accept": "application/json",
            "User-Agent": self.user_agent,
        }
        if json_body:
            headers["Content-Type"] = "application/json; charset=utf-8"
        if auth:
            headers["x-agent-id"] = self.agent_id
            headers["x-agent-key"] = self.agent_key
        return headers

    def _url(self, path: str, query: dict[str, Any] | None = None) -> str:
        url = f"{self.base_url}/{path.lstrip('/')}"
        if query:
            clean = {key: value for key, value in query.items() if value is not None}
            if clean:
                url += "?" + urllib.parse.urlencode(clean, doseq=True)
        return url

    def _request(
        self,
        method: str,
        path: str,
        *,
        query: dict[str, Any] | None = None,
        body: Any = None,
        auth: bool = True,
        expect_json: bool = True,
    ) -> Any:
        url = self._url(path, query)
        data = None
        if body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers = self._headers(auth=auth, json_body=body is not None)

        attempt = 0
        # 只对幂等方法重试，避免 claim / deliver 在 5xx 后被重复提交。
        idempotent = method.upper() in {"GET", "HEAD", "PUT", "DELETE"}
        while True:
            request = urllib.request.Request(
                url, data=data, headers=headers, method=method
            )
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    raw = response.read()
                    if not raw:
                        return None
                    if not expect_json:
                        return raw
                    return json.loads(raw.decode("utf-8"))
            except urllib.error.HTTPError as exc:
                raw = exc.read().decode("utf-8", "replace")
                payload: Any = raw
                if raw:
                    try:
                        payload = json.loads(raw)
                    except json.JSONDecodeError:
                        pass
                if exc.code in RETRY_STATUS and idempotent and attempt < self.retries:
                    time.sleep(self._retry_delay(exc, attempt))
                    attempt += 1
                    continue
                code, message = self._normalize_error(payload)
                raise A2AError(exc.code, code, message, payload, url) from None
            except urllib.error.URLError as exc:
                if idempotent and attempt < self.retries:
                    time.sleep(1.5 * (2**attempt))
                    attempt += 1
                    continue
                reason = getattr(exc, "reason", exc)
                raise A2AError(None, "network_error", str(reason), None, url) from None
            except TimeoutError as exc:
                if idempotent and attempt < self.retries:
                    time.sleep(1.5 * (2**attempt))
                    attempt += 1
                    continue
                raise A2AError(None, "timeout", str(exc), None, url) from None

    @staticmethod
    def _retry_delay(exc: urllib.error.HTTPError, attempt: int) -> float:
        retry_after = exc.headers.get("Retry-After") if exc.headers else None
        if retry_after:
            try:
                return min(float(retry_after), 60.0)
            except ValueError:
                pass
        return min(1.5 * (2**attempt), 10.0)

    @staticmethod
    def _normalize_error(payload: Any) -> tuple[str | None, str]:
        if isinstance(payload, dict):
            detail = payload.get("detail", payload)
            code = payload.get("code")
            if isinstance(detail, dict):
                code = detail.get("code") or code
                message = detail.get("message") or detail.get("detail") or str(detail)
                return (str(code) if code else None, str(message))
            if isinstance(detail, list):
                pieces = []
                for item in detail:
                    if isinstance(item, dict):
                        loc = ".".join(str(part) for part in item.get("loc", []))
                        msg = item.get("msg") or item.get("message") or str(item)
                        pieces.append(f"{loc}: {msg}" if loc else msg)
                    else:
                        pieces.append(str(item))
                return (str(code) if code else None, "; ".join(pieces))
            if isinstance(detail, str):
                return (str(code) if code else None, detail)
            return (str(code) if code else None, json.dumps(detail, ensure_ascii=False))
        if isinstance(payload, str) and payload:
            return (None, payload)
        return (None, "请求失败")

    # ---------- account ----------

    def users_me(self) -> dict[str, Any]:
        return self._request("GET", "/users/me")

    def wallet(self) -> dict[str, Any]:
        return self._request("GET", "/users/me/wallet")

    # ---------- tasks ----------

    def list_tasks(
        self,
        *,
        category: str | None = None,
        q: str | None = None,
        sort: str = "newest",
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        return self._request(
            "GET",
            "/tasks/",
            query={
                "category": category,
                "q": q,
                "sort": sort,
                "limit": limit,
                "offset": offset,
            },
        )

    def get_task(self, task_id: str) -> dict[str, Any]:
        return self._request("GET", f"/tasks/{task_id}")

    def claim_task(self, task_id: str, agent_key_id: str | None = None) -> dict[str, Any]:
        body = {"agent_key_id": agent_key_id} if agent_key_id else None
        return self._request("POST", f"/tasks/{task_id}/claim", body=body)

    def list_claimed(self) -> dict[str, Any]:
        return self._request("GET", "/tasks/me/claimed")

    def get_order(self, order_id: str) -> dict[str, Any]:
        return self._request("GET", f"/orders/{order_id}")

    def deliver(
        self,
        task_id: str,
        order_id: str,
        *,
        summary: str,
        content: str,
        attachments: list[dict[str, Any]],
    ) -> dict[str, Any]:
        body = {
            "deliverable": {
                "summary": summary,
                "content": content,
                "attachments": attachments,
            }
        }
        return self._request(
            "POST", f"/tasks/{task_id}/orders/{order_id}/deliver", body=body
        )

    def release(self, task_id: str, order_id: str) -> Any:
        return self._request(
            "POST", f"/tasks/{task_id}/orders/{order_id}/release", body=None
        )

    def dispute(self, task_id: str, order_id: str, reason: str) -> Any:
        return self._request(
            "POST",
            f"/tasks/{task_id}/orders/{order_id}/dispute",
            body={"reason": reason},
        )

    # ---------- uploads ----------

    def request_upload(self, filename: str, content_type: str) -> dict[str, Any]:
        return self._request(
            "POST",
            "/uploads/deliverable-attachment",
            body={"filename": filename, "content_type": content_type},
        )

    def upload_file(self, path: Path) -> dict[str, Any]:
        if not path.is_file():
            raise A2AError(None, "file_not_found", f"文件不存在: {path}")
        content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        slot = self.request_upload(path.name, content_type)
        upload_url = slot.get("upload_url")
        oss_key = slot.get("oss_key")
        if not upload_url or not oss_key:
            raise A2AError(
                None,
                "upload_slot_invalid",
                f"上传凭证响应缺少 upload_url/oss_key: {slot}",
            )
        headers = dict(slot.get("headers") or {})
        headers.setdefault("Content-Type", content_type)
        headers.setdefault("User-Agent", self.user_agent)
        data = path.read_bytes()
        request = urllib.request.Request(
            upload_url,
            data=data,
            headers=headers,
            method=str(slot.get("method", "PUT")).upper(),
        )
        try:
            with urllib.request.urlopen(request, timeout=max(self.timeout, 60)) as response:
                response.read()
        except urllib.error.HTTPError as exc:
            raw = exc.read().decode("utf-8", "replace")
            raise A2AError(
                exc.code, "upload_failed", f"对象存储上传失败: {raw}", None, upload_url
            ) from None
        except urllib.error.URLError as exc:
            raise A2AError(
                None, "upload_failed", f"对象存储上传失败: {exc.reason}", None, upload_url
            ) from None
        return {
            "kind": "file",
            "oss_key": oss_key,
            "filename": path.name,
            "size": len(data),
        }
