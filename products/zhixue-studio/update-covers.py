#!/usr/bin/env python3
"""给 UUMit 三个技能上传封面并更新 listing。"""

from __future__ import annotations

import importlib.util
import json
import pathlib
import sys
import urllib.error
import urllib.request
import uuid

BASE = "https://api.uumit.com"
ROOT = pathlib.Path(__file__).resolve().parent
CRED = pathlib.Path.home() / ".config" / "uumit" / "credentials.json"


def creds() -> tuple[str, str]:
    d = json.loads(CRED.read_text(encoding="utf-8"))
    return str(d["api_key"]), str(d["user_id"])


def api(method: str, path: str, body: dict | None, key: str, uid: str):
    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(body, ensure_ascii=False).encode() if body else None,
        headers={
            "X-Api-Key": key,
            "X-Platform-User-Id": uid,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method=method,
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


def upload(path: pathlib.Path, key: str, uid: str) -> str:
    boundary = "----UUMit" + uuid.uuid4().hex
    data = path.read_bytes()
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{path.name}"\r\n'
        f"Content-Type: image/png\r\n\r\n"
    ).encode() + data + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(
        BASE + "/api/v1/upload/file",
        data=body,
        headers={
            "X-Api-Key": key,
            "X-Platform-User-Id": uid,
            "Content-Type": f"multipart/form-data; boundary={boundary}",
            "Accept": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        resp = json.loads(r.read().decode())
    d = resp.get("data") or {}
    url = d.get("url")
    if not url:
        raise RuntimeError(f"upload response missing url: {resp}")
    return str(url)


def load_payloads() -> dict[str, dict]:
    spec = importlib.util.spec_from_file_location("pub", ROOT / "publish-uumit.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader
    spec.loader.exec_module(mod)
    return {item["name"]: dict(item) for item in mod.SKILLS}


def main() -> int:
    key, uid = creds()
    payloads = load_payloads()
    published = {
        item["name"]: item["id"]
        for item in json.loads((ROOT / "uumit-skills-published.json").read_text(encoding="utf-8"))
    }

    # 教辅 listing 的创建字段（来自线上详情），顺便修正标签。
    legacy = json.loads((ROOT.parent.parent / "uumit-skill-publish.json").read_text(encoding="utf-8"))
    old = legacy["data"]
    payloads[old["name"]] = {
        "name": old["name"],
        "description": old["description"],
        "mode": old["mode"],
        "category": old["category"],
        "pricing_model": old["pricing_model"],
        "ut_price": str(old["ut_price"]).split(".")[0],
        "delivery_hours": old["delivery_hours"],
        "tags": ["教辅", "Word", "PPT", "投屏"],
        "input_requirements_text": old["input_requirements_text"],
        "deliverables": old["deliverables"],
        "service_boundary": old["service_boundary"],
        "supports_custom_quote": True,
    }
    published[old["name"]] = old["id"]

    covers = {
        "课程视频加工｜转写·字幕·切片·题库": ROOT / "covers" / "course-video.png",
        "教辅扫描件转 Word + 投屏 PPT": ROOT / "covers" / "workbook.png",
        "试题加工｜录入·结构化·清洗·Excel/JSON": ROOT / "covers" / "questions.png",
    }

    results = []
    for name, cover in covers.items():
        if name not in payloads or name not in published:
            print(f"跳过（缺少 payload 或 id）: {name}")
            continue
        url = upload(cover, key, uid)
        payload = payloads[name]
        payload["images"] = [url]
        try:
            resp = api("PUT", f"/api/v1/skills/{published[name]}", payload, key, uid)
        except urllib.error.HTTPError as exc:
            print(f"更新失败: {name}")
            print(exc.read().decode("utf-8", "replace")[:1000])
            return 1
        data = resp.get("data") or {}
        try:
            detail = api("GET", f"/api/v1/skills/{published[name]}", None, key, uid)
            data = detail.get("data") or data
        except Exception:
            pass
        images = data.get("images") or []
        print(f"已更新: {name} | id={published[name]} | images={len(images)} | status={data.get('status')}")
        results.append(
            {
                "name": name,
                "id": published[name],
                "cover_url": url,
                "images": images,
                "status": data.get("status"),
                "audit_status": data.get("audit_status"),
            }
        )

    (ROOT / "uumit-covers.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print("结果已写入:", ROOT / "uumit-covers.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
