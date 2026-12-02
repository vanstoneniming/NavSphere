#!/usr/bin/env python3
"""给 UUMit 技能上传详情页预览图。

- 第一张为封面，后续为详情页轮播图。
- 读取 uumit-covers.json 的封面 URL。
- 读取 publish-uumit.py 的创建字段。
"""

from __future__ import annotations

import argparse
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

PREVIEWS = {
    "课程视频加工｜转写·字幕·切片·题库": [
        ROOT / "previews" / "course-video-1.png",
        ROOT / "previews" / "course-video-2.png",
    ],
    "教辅扫描件转 Word + 投屏 PPT": [
        ROOT / "previews" / "workbook-1.png",
        ROOT / "previews" / "workbook-2.png",
    ],
    "试题加工｜录入·结构化·清洗·Excel/JSON": [
        ROOT / "previews" / "questions-1.png",
        ROOT / "previews" / "questions-2.png",
    ],
}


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
    url = (resp.get("data") or {}).get("url")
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
    parser = argparse.ArgumentParser()
    parser.add_argument("--only", help="只更新名称包含该文本的服务")
    args = parser.parse_args()

    key, uid = creds()
    payloads = load_payloads()
    covers = {
        item["name"]: item["cover_url"]
        for item in json.loads((ROOT / "uumit-covers.json").read_text(encoding="utf-8"))
    }
    published = {
        item["name"]: item["id"]
        for item in json.loads((ROOT / "uumit-skills-published.json").read_text(encoding="utf-8"))
    }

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

    results = []
    out = ROOT / "uumit-previews.json"
    if out.exists():
        try:
            results = json.loads(out.read_text(encoding="utf-8"))
        except Exception:
            results = []
    by_name = {item.get("name"): item for item in results if item.get("name")}

    for name, files in PREVIEWS.items():
        if args.only and args.only not in name:
            continue
        if name not in payloads or name not in published or name not in covers:
            print("跳过（缺少 payload/id/cover）:", name)
            continue
        urls = [upload(f, key, uid) for f in files]
        payload = payloads[name]
        payload["images"] = [covers[name], *urls]
        try:
            api("PUT", f"/api/v1/skills/{published[name]}", payload, key, uid)
        except urllib.error.HTTPError as exc:
            print("更新失败:", name)
            print(exc.read().decode("utf-8", "replace")[:1000])
            return 1
        detail = api("GET", f"/api/v1/skills/{published[name]}", None, key, uid).get("data") or {}
        share = api("GET", f"/api/v1/share/skills/{published[name]}", None, key, uid)
        share_data = (share.get("data") or {}).get("data") or {}
        cover_image_url = share_data.get("cover_image_url")
        preview_images = share_data.get("preview_images") or []
        images = detail.get("images") or [
            item.get("url") for item in (share_data.get("attachments") or []) if item.get("url")
        ]
        print(
            f"已更新: {name} | id={published[name]} "
            f"| images={len(images)} "
            f"| cover={cover_image_url} "
            f"| previews={len(preview_images)}"
        )
        by_name[name] = {
            "name": name,
            "id": published[name],
            "cover_url": covers[name],
            "preview_urls": urls,
            "images": images,
            "cover_image_url": cover_image_url,
            "preview_images": preview_images,
            "status": detail.get("status"),
            "audit_status": detail.get("audit_status"),
        }

    out.write_text(
        json.dumps(list(by_name.values()), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print("结果已写入:", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
