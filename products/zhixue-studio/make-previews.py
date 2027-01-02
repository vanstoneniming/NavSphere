#!/usr/bin/env python3
"""生成 UUMit 技能详情页预览图（1200x800）。"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1200, 800
OUT = Path(__file__).with_name("previews")
OUT.mkdir(exist_ok=True)

SONGTI = "/System/Library/Fonts/Supplemental/Songti.ttc"
HEITI = "/System/Library/Fonts/STHeiti Medium.ttc"

INK = "#16201d"
MUTED = "#6b7168"
LINE = "#d8d0bf"
PAPER = "#f7f3e9"
WHITE = "#fffdf8"
TEAL = "#0f6b5b"
TEAL_DEEP = "#0a4a3f"
TEAL_WASH = "#dceee7"
AMBER = "#b96e22"
AMBER_WASH = "#f4e4ce"


def font(path: str, size: int, index: int = 0) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size, index=index)


def fit(draw: ImageDraw.ImageDraw, text: str, path: str, size: int, index: int, max_width: int) -> ImageFont.FreeTypeFont:
    while size > 20:
        f = font(path, size, index)
        box = draw.textbbox((0, 0), text, font=f)
        if box[2] - box[0] <= max_width:
            return f
        size -= 2
    return font(path, size, index)


def paper() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img, "RGBA")
    for x in range(0, W, 40):
        d.line((x, 0, x, H), fill=(216, 208, 191, 55), width=1)
    for y in range(0, H, 40):
        d.line((0, y, W, y), fill=(216, 208, 191, 55), width=1)
    d.rectangle((0, 0, 10, H), fill=TEAL)
    return img, d


def dark() -> tuple[Image.Image, ImageDraw.ImageDraw]:
    img = Image.new("RGB", (W, H), INK)
    d = ImageDraw.Draw(img, "RGBA")
    for x in range(0, W, 48):
        d.line((x, 0, x, H), fill=(255, 255, 255, 8), width=1)
    for y in range(0, H, 48):
        d.line((0, y, W, y), fill=(255, 255, 255, 8), width=1)
    return img, d


def brand(d: ImageDraw.ImageDraw, color: str, sub: str) -> None:
    d.rounded_rectangle((64, 56, 100, 92), radius=10, fill=TEAL)
    d.text((72, 62), "智", font=font(SONGTI, 26, 1), fill="#ffffff")
    d.text((112, 58), "智学工坊", font=font(HEITI, 25, 1), fill=color)
    d.text((113, 88), sub, font=font(HEITI, 13, 1), fill=color)


def pill(d: ImageDraw.ImageDraw, xy: tuple[int, int], text: str, fg: str, border: str, bg: str | None = None) -> None:
    f = font(HEITI, 18, 1)
    box = d.textbbox((0, 0), text, font=f)
    x, y = xy
    w = box[2] - box[0] + 30
    d.rounded_rectangle((x, y, x + w, y + 36), radius=18, fill=bg, outline=border, width=1)
    d.text((x + 15, y + 8), text, font=f, fill=fg)


def heading(d: ImageDraw.ImageDraw, text: str, color: str = INK, y: int = 148, size: int = 58) -> None:
    d.text((72, y), text, font=fit(d, text, SONGTI, size, 1, 1056), fill=color)


def note(d: ImageDraw.ImageDraw, text: str, color: str = MUTED, y: int = 720) -> None:
    d.text((72, y), text, font=font(HEITI, 22, 1), fill=color)


def card(d: ImageDraw.ImageDraw, x: int, y: int, w: int, h: int, num: str, title: str, lines: list[str]) -> None:
    d.rounded_rectangle((x, y, x + w, y + h), radius=16, fill=WHITE, outline=LINE, width=1)
    d.text((x + 20, y + 18), num, font=font(HEITI, 14, 1), fill=AMBER)
    d.text((x + 20, y + 48), title, font=font(HEITI, 22, 1), fill=INK)
    yy = y + 94
    for line in lines:
        d.ellipse((x + 22, yy + 7, x + 28, yy + 13), fill=TEAL)
        d.text((x + 38, yy), line, font=font(HEITI, 16, 1), fill=MUTED)
        yy += 32


def arrow(d: ImageDraw.ImageDraw, x1: int, y1: int, x2: int, y2: int, color: str = TEAL) -> None:
    d.line((x1, y1, x2 - 10, y2), fill=color, width=2)
    d.polygon([(x2, y2), (x2 - 12, y2 - 7), (x2 - 12, y2 + 7)], fill=color)


def course_flow() -> None:
    img, d = paper()
    brand(d, INK, "课程视频 / 交付流程")
    pill(d, (924, 56), "4 步交付", TEAL, (15, 107, 91, 90), TEAL_WASH)
    heading(d, "从素材到交付，4 步完成")
    cards = [
        ("01", "提交素材", ["视频/音频", "PPT/术语表", "课时与截止时间"]),
        ("02", "样片确认", ["3–5 分钟样片", "字幕/切片风格", "1 轮确认"]),
        ("03", "批量加工", ["转写/字幕", "切片/题目", "按课时打包"]),
        ("04", "打包交付", ["DOCX/SRT", "MP4/封面", "Excel/JSON"]),
    ]
    xs = [64, 340, 616, 892]
    for x, (num, title, lines) in zip(xs, cards):
        card(d, x, 290, 244, 250, num, title, lines)
    for x in [308, 584, 860]:
        arrow(d, x, 415, x + 26, 415)
    for i, text in enumerate(["45 分钟/课时", "2–3 个工作日", "1 轮修改", "加急 24h +50%"]):
        pill(d, (72 + i * 230, 620), text, TEAL_DEEP, (15, 107, 91, 80), TEAL_WASH)
    note(d, "交付物可按需组合：只要转写、只要切片，或全流程打包。", MUTED, 720)
    img.save(OUT / "course-video-1.png", quality=95)


def course_deliverables() -> None:
    img, d = paper()
    brand(d, INK, "课程视频 / 交付物")
    pill(d, (904, 56), "一套课 4 种资产", TEAL, (15, 107, 91, 90), TEAL_WASH)
    heading(d, "一套课，四种交付物")
    cards = [
        ("01", "文字稿 DOCX", ["逐字稿", "术语校对", "可按段落拆分"]),
        ("02", "字幕 SRT/VTT", ["时间轴对齐", "中英双语可选", "可直接导入剪辑"]),
        ("03", "短视频切片", ["5 条/课时", "封面 5 张", "适合社媒分发"]),
        ("04", "题目 Excel/JSON", ["20 道/课时", "答案 + 解析", "可导入题库"]),
    ]
    xs = [64, 340, 616, 892]
    for x, (num, title, lines) in zip(xs, cards):
        card(d, x, 290, 244, 260, num, title, lines)
    d.rounded_rectangle((64, 600, 1136, 672), radius=14, fill=TEAL_WASH, outline=(15, 107, 91, 50))
    d.text((88, 620), "全流程包再加：课程元数据 + LMS 可导入包", font=font(HEITI, 20, 1), fill=TEAL_DEEP)
    note(d, "所有交付物按课时打包，提供网盘链接或平台交付。", MUTED, 720)
    img.save(OUT / "course-video-2.png", quality=95)


def workbook_before_after() -> None:
    img, d = paper()
    brand(d, INK, "教辅数字化 / 前后对比")
    pill(d, (884, 56), "扫描件 → Word", TEAL, (15, 107, 91, 90), TEAL_WASH)
    heading(d, "扫描件，变成可编辑 Word")

    # scanned page
    d.rounded_rectangle((72, 280, 420, 660), radius=14, fill=(232, 228, 218), outline=(200, 192, 178), width=2)
    d.rectangle((96, 310, 396, 630), fill=(244, 241, 233))
    for i in range(11):
        w = 280 - (i % 4) * 30
        d.rounded_rectangle((116, 330 + i * 26, 116 + w, 338 + i * 26), radius=4, fill=(180, 174, 162))
    d.text((96, 672), "扫描件 / 图片版", font=font(HEITI, 16, 1), fill=MUTED)

    arrow(d, 450, 470, 540, 470)

    # clean page
    d.rounded_rectangle((570, 280, 1128, 660), radius=14, fill=WHITE, outline=LINE, width=2)
    d.text((596, 308), "第 3 节 · 二次函数", font=font(SONGTI, 26, 1), fill=INK)
    d.line((596, 350, 1080, 350), fill=LINE, width=1)
    for i, w in enumerate([420, 480, 360, 440]):
        d.rounded_rectangle((596, 374 + i * 36, 596 + w, 384 + i * 36), radius=4, fill=(216, 208, 191))
    d.rounded_rectangle((596, 530, 1080, 620), radius=8, fill=TEAL_WASH)
    d.text((612, 546), "答案与解析", font=font(HEITI, 18, 1), fill=TEAL_DEEP)
    d.text((612, 576), "保留插图、表格、填空，按章/节排版", font=font(HEITI, 15, 1), fill=TEAL_DEEP)
    d.text((570, 672), "可编辑 Word（.docx）", font=font(HEITI, 16, 1), fill=MUTED)

    for i, text in enumerate(["保留插图", "保留表格", "保留填空", "标注页码"]):
        pill(d, (72 + i * 200, 710), text, TEAL_DEEP, (15, 107, 91, 80), TEAL_WASH)
    img.save(OUT / "workbook-1.png", quality=95)


def workbook_ppt() -> None:
    img, d = paper()
    brand(d, INK, "教辅数字化 / 投屏 PPT")
    pill(d, (904, 56), "16:9 投屏", TEAL, (15, 107, 91, 90), TEAL_WASH)
    heading(d, "一题一页，答案页单独成页")

    # slide 1
    d.rounded_rectangle((72, 280, 600, 574), radius=12, fill=WHITE, outline=LINE, width=2)
    d.text((96, 304), "第 3 节 · 二次函数", font=font(HEITI, 16, 1), fill=MUTED)
    d.text((96, 340), "已知二次函数 y=x²-2x+3，", font=font(SONGTI, 25, 1), fill=INK)
    d.text((96, 378), "其顶点坐标是？", font=font(SONGTI, 25, 1), fill=INK)
    for i, opt in enumerate(["A. (1,2)", "B. (1,3)", "C. (-1,2)", "D. (-1,3)"]):
        x = 96 + (i % 2) * 240
        y = 440 + (i // 2) * 54
        d.rounded_rectangle((x, y, x + 210, y + 40), radius=8, fill=PAPER, outline=LINE)
        d.text((x + 12, y + 9), opt, font=font(HEITI, 16, 1), fill=INK)
    d.text((96, 540), "一题一页 · 适合投屏讲解", font=font(HEITI, 14, 1), fill=MUTED)

    # answer slide
    d.rounded_rectangle((632, 280, 1128, 500), radius=12, fill=TEAL, outline=TEAL)
    d.text((656, 304), "答案页", font=font(HEITI, 17, 1), fill=(255, 255, 255, 180))
    d.text((656, 344), "A. (1,2)", font=font(SONGTI, 30, 1), fill=WHITE)
    d.text((656, 398), "配方得 y=(x-1)²+2", font=font(HEITI, 18, 1), fill=(255, 255, 255, 190))
    d.text((656, 432), "顶点为 (1,2)", font=font(HEITI, 18, 1), fill=(255, 255, 255, 190))

    # knowledge network
    d.rounded_rectangle((632, 524, 1128, 640), radius=12, fill=WHITE, outline=LINE, width=2)
    d.text((656, 542), "每节知识网络", font=font(HEITI, 16, 1), fill=MUTED)
    nodes = [(700, 600), (790, 580), (880, 600), (970, 580)]
    for i in range(len(nodes) - 1):
        d.line((nodes[i][0] + 28, nodes[i][1] + 14, nodes[i + 1][0], nodes[i + 1][1] + 14), fill=(15, 107, 91, 100), width=2)
    for x, y in nodes:
        d.ellipse((x, y, x + 56, y + 28), fill=TEAL_WASH, outline=(15, 107, 91, 80))
    d.text((700, 606), "二次函数", font=font(HEITI, 11, 1), fill=TEAL_DEEP)
    d.text((790, 586), "图像", font=font(HEITI, 11, 1), fill=TEAL_DEEP)
    d.text((880, 606), "顶点", font=font(HEITI, 11, 1), fill=TEAL_DEEP)
    d.text((970, 586), "最值", font=font(HEITI, 11, 1), fill=TEAL_DEEP)

    note(d, "交付：Word + 16:9 PPT + 答案页 + 知识网络", MUTED, 700)
    img.save(OUT / "workbook-2.png", quality=95)


def questions_flow() -> None:
    img, d = paper()
    brand(d, INK, "试题加工 / 加工流程")
    pill(d, (904, 56), "100 题起", TEAL, (15, 107, 91, 90), TEAL_WASH)
    heading(d, "从源文件到结构化题库")

    cards = [
        ("01", "录入", ["题干/选项", "答案", "公式/图片"]),
        ("02", "结构化", ["题型/难度", "知识点/章节", "年份/考试类型"]),
        ("03", "清洗", ["去重", "缺答案检查", "格式统一"]),
        ("04", "QA 交付", ["抽样校对", "QA 报告", "Excel/JSON"]),
    ]
    xs = [64, 340, 616, 892]
    for x, (num, title, lines) in zip(xs, cards):
        card(d, x, 270, 244, 230, num, title, lines)
    for x in [308, 584, 860]:
        arrow(d, x, 385, x + 26, 385)

    # table mockup
    d.rounded_rectangle((64, 546, 1136, 684), radius=12, fill=WHITE, outline=LINE, width=2)
    headers = ["题号", "题型", "难度", "知识点", "答案"]
    xs2 = [86, 210, 390, 520, 1000]
    for x, h in zip(xs2, headers):
        d.text((x, 562), h, font=font(HEITI, 14, 1), fill=MUTED)
    d.line((86, 590, 1114, 590), fill=LINE, width=1)
    rows = [("1", "选择", "3", "二次函数", "A"), ("2", "填空", "2", "顶点式", "2"), ("3", "解答", "4", "最值", "见解析")]
    for r, row in enumerate(rows):
        for x, val in zip(xs2, row):
            d.text((x, 606 + r * 24), val, font=font(HEITI, 13, 1), fill=INK)
    note(d, "先做 20 题样张免费评估，确认字段和格式后再批量。", MUTED, 720)
    img.save(OUT / "questions-1.png", quality=95)


def questions_deliverables() -> None:
    img, d = paper()
    brand(d, INK, "试题加工 / 交付格式")
    pill(d, (904, 56), "数据归客户", TEAL, (15, 107, 91, 90), TEAL_WASH)
    heading(d, "交付成 Excel / JSON / API")

    # Excel card
    d.rounded_rectangle((64, 270, 388, 620), radius=16, fill=WHITE, outline=LINE, width=2)
    d.text((88, 292), "Excel / CSV", font=font(HEITI, 23, 1), fill=INK)
    for i in range(6):
        y = 342 + i * 36
        d.rectangle((88, y, 364, y + 28), fill=(PAPER if i % 2 == 0 else WHITE), outline=(216, 208, 191))
        d.text((96, y + 6), ["题号", "题干", "答案", "知识点", "难度", "解析"][i], font=font(HEITI, 12, 1), fill=MUTED)

    # JSON card
    d.rounded_rectangle((412, 270, 760, 620), radius=16, fill=INK, outline=INK)
    d.text((436, 292), "JSON", font=font(HEITI, 23, 1), fill=WHITE)
    code = [
        "{",
        '  "id": "q_math_9_00123",',
        '  "stem": "已知二次函数…",',
        '  "type": "single_choice",',
        '  "answer": "A",',
        '  "knowledge_points": ["二次函数"]',
        "}",
    ]
    for i, line in enumerate(code):
        d.text((436, 338 + i * 28), line, font=font(HEITI, 13, 1), fill=(207, 233, 225) if i % 2 else (255, 255, 255, 220))

    # API card
    d.rounded_rectangle((784, 270, 1136, 620), radius=16, fill=TEAL, outline=TEAL)
    d.text((808, 292), "可选 API", font=font(HEITI, 23, 1), fill=WHITE)
    d.text((808, 340), "部署到客户环境", font=font(HEITI, 16, 1), fill=(255, 255, 255, 190))
    for i, ep in enumerate(["GET /v1/questions", "GET /v1/exams", "POST /v1/papers/generate"]):
        d.rounded_rectangle((808, 390 + i * 46, 1112, 426 + i * 46), radius=8, fill=(255, 255, 255, 18), outline=(255, 255, 255, 50))
        d.text((820, 400 + i * 46), ep, font=font(HEITI, 12, 1), fill=(220, 238, 231))

    note(d, "客户提供源文件并保证授权；我们只做加工，不销售题目内容。", MUTED, 680)
    d.text((72, 720), "100 题起 · 20 题样张免费评估 · 加急 +30%", font=font(HEITI, 20, 1), fill=AMBER)
    img.save(OUT / "questions-2.png", quality=95)


if __name__ == "__main__":
    course_flow()
    course_deliverables()
    workbook_before_after()
    workbook_ppt()
    questions_flow()
    questions_deliverables()
    for p in sorted(OUT.glob("*.png")):
        print(p, p.stat().st_size)
