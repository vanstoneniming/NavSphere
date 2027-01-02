#!/usr/bin/env python3
"""把智学工坊的服务上架到 UUMit 技能市场。

用法：
    python3 publish-uumit.py --dry-run
    python3 publish-uumit.py

凭证读取：~/.config/uumit/credentials.json
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
import urllib.error
import urllib.request

BASE = "https://api.uumit.com"
CRED = pathlib.Path.home() / ".config" / "uumit" / "credentials.json"
OUT = pathlib.Path(__file__).with_name("uumit-skills-published.json")

SKILLS = [
    {
        "name": "课程视频加工｜转写·字幕·切片·题库",
        "description": (
            "把课程视频加工成可复用的内容资产，按 45 分钟/课时计价。\n\n"
            "基础转写 1,200 UT/课时：文字稿 DOCX + SRT 字幕 + 1 轮修改。\n"
            "字幕切片 3,600 UT/课时：转写 + 字幕 + 5 条短视频切片 + 5 张封面。\n"
            "题库生成 6,000 UT/课时：转写 + 知识点标注 + 20 道题（含答案/解析）+ Excel/JSON。\n"
            "全流程 10,800 UT/课时：转写 + 字幕 + 5 条切片 + 20 道题 + 课程元数据 + LMS 可导入包。\n\n"
            "加急 24 小时 +50%；额外修改 500 UT/轮；10 课时 9 折，30 课时 8.5 折。\n"
            "客户需确认拥有课程视频和讲义的版权或合法授权；不接盗版、破解、去 DRM 内容。"
        ),
        "mode": "online",
        "category": "教育培训",
        "pricing_model": "fixed",
        "ut_price": "1200",
        "delivery_hours": 72,
        "tags": ["课程视频", "字幕", "切片", "转写"],
        "input_requirements_text": (
            "1) 视频/音频源文件（MP4/MOV/MKV/MP3/WAV）；"
            "2) PPT/讲义/术语表（可选）；"
            "3) 课时数量、交付物（转写/字幕/切片/题目/全流程）；"
            "4) 截止时间、是否加急；"
            "5) 版权或授权说明。"
        ),
        "deliverables": [
            "文字稿 DOCX",
            "SRT/VTT 字幕",
            "短视频切片 MP4",
            "封面 PNG/JPG",
            "题目 Excel/JSON",
        ],
        "service_boundary": (
            "按 ≤45 分钟/课时计价，超时按 1.5 课时；默认 1 轮修改；"
            "标准周期 2–3 个工作日；加急 +50%；"
            "仅处理客户有权使用的课程视频和讲义；不接盗版、破解、去 DRM 内容；"
            "转写为 AI + 人工校对，不承诺 100% 准确，专有名词以术语表为准。"
        ),
        "supports_custom_quote": True,
    },
    {
        "name": "试题加工｜录入·结构化·清洗·Excel/JSON",
        "description": (
            "客户提供试题源文件（PDF、扫描件、Word、Excel、图片），我们做录入、结构化和清洗。"
            "不销售题目内容，版权归客户，客户对源材料版权和授权负责。\n\n"
            "基础录入 2,000 UT/100 题：题干 + 选项 + 答案。\n"
            "结构化加工 6,000 UT/100 题：+ 题型/难度/知识点/章节/年份/考试类型。\n"
            "清洗整理 10,000 UT/100 题：+ 去重/缺答案检查/格式统一/QA 报告。\n"
            "API 封装 30,000 UT 起：按 openapi.yaml 部署到客户自己的域名/服务器。\n\n"
            "100 题起；先做 20 题样张免费评估；加急 +30%；"
            "公式/图片处理 +50 UT/题；二次校对 +50 UT/题。"
        ),
        "mode": "online",
        "category": "教育培训",
        "pricing_model": "fixed",
        "ut_price": "2000",
        "delivery_hours": 72,
        "tags": ["题库", "试题录入", "数据整理", "Excel"],
        "input_requirements_text": (
            "1) 试题源文件（PDF/扫描件/Word/Excel/图片）；"
            "2) 答案文件（如有）；"
            "3) 字段模板（题干/选项/答案/解析/知识点/难度等）；"
            "4) 题量、截止时间、是否加急；"
            "5) 客户确认拥有数字化、加工和使用权的说明。"
        ),
        "deliverables": [
            "Excel/CSV",
            "JSON",
            "QA 报告（重复题/缺答案/格式异常）",
            "可选 API（部署到客户环境）",
        ],
        "service_boundary": (
            "100 题起；先做 20 题样张免费评估；"
            "只做加工/整理/技术交付，不销售题目内容，不宣称官方合作；"
            "客户提供源文件并保证拥有数字化、加工和使用权；"
            "不接盗版教辅、考试作弊、代写作业、伪造材料、爬取受限数据；"
            "加工成果归客户，项目结束后按约定删除源文件；"
            "解析/答案如由我方辅助生成，需客户校对。"
        ),
        "supports_custom_quote": True,
    },
]


def load_credentials() -> tuple[str, str]:
    d = json.loads(CRED.read_text(encoding="utf-8"))
    return str(d["api_key"]), str(d["user_id"])


def api(method: str, path: str, body: dict | None, api_key: str, user_id: str):
    req = urllib.request.Request(
        BASE + path,
        data=json.dumps(body, ensure_ascii=False).encode("utf-8") if body else None,
        headers={
            "X-Api-Key": api_key,
            "X-Platform-User-Id": user_id,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method=method,
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def list_skills(api_key: str, user_id: str) -> dict[str, dict]:
    resp = api("GET", "/api/v1/skills", None, api_key, user_id)
    items = (resp.get("data") or {}).get("items") or []
    return {str(item.get("name") or ""): item for item in items}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if args.dry_run:
        print(json.dumps(SKILLS, ensure_ascii=False, indent=2))
        return 0

    api_key, user_id = load_credentials()
    existing = list_skills(api_key, user_id)
    results = []
    for payload in SKILLS:
        if payload["name"] in existing:
            data = existing[payload["name"]]
            print(f"已存在，跳过: {payload['name']} | id={data.get('id')}")
        else:
            try:
                resp = api("POST", "/api/v1/skills", payload, api_key, user_id)
            except urllib.error.HTTPError as exc:
                print(f"发布失败: {payload['name']}")
                print(exc.read().decode("utf-8", "replace")[:1000])
                return 1
            data = resp.get("data") or {}
            print(
                f"已提交: {data.get('name') or payload['name']} | id={data.get('id')} "
                f"| status={data.get('status')} | audit={data.get('audit_status')}"
            )
        results.append(
            {
                "name": data.get("name") or payload["name"],
                "id": data.get("id"),
                "status": data.get("status"),
                "audit_status": data.get("audit_status"),
                "ut_price": data.get("ut_price"),
                "pricing_model": data.get("pricing_model"),
                "delivery_hours": data.get("delivery_hours"),
            }
        )

    OUT.write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"结果已写入: {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
