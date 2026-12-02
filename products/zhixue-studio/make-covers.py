#!/usr/bin/env python3
"""生成 UUMit 技能封面（1200x800）。"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1200, 800
OUT = Path(__file__).with_name("covers")
OUT.mkdir(exist_ok=True)

SONGTI = "/System/Library/Fonts/Supplemental/Songti.ttc"
HEITI = "/System/Library/Fonts/STHeiti Medium.ttc"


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


def gradient(top: tuple[int, int, int], bottom: tuple[int, int, int]) -> Image.Image:
    img = Image.new("RGB", (W, H), top)
    px = img.load()
    for y in range(H):
        t = y / (H - 1)
        r = round(top[0] + (bottom[0] - top[0]) * t)
        g = round(top[1] + (bottom[1] - top[1]) * t)
        b = round(top[2] + (bottom[2] - top[2]) * t)
        for x in range(W):
            px[x, y] = (r, g, b)
    return img


def brand(draw: ImageDraw.ImageDraw, color: str, sub: str = "ZHIXUE STUDIO") -> None:
    draw.rounded_rectangle((64, 56, 100, 92), radius=10, fill="#0f6b5b")
    draw.text((72, 62), "智", font=font(SONGTI, 26, 1), fill="#ffffff")
    draw.text((112, 58), "智学工坊", font=font(HEITI, 25, 1), fill=color)
    draw.text((113, 88), sub, font=font(HEITI, 13, 1), fill=color, spacing=2)


def pill(draw: ImageDraw.ImageDraw, xy: tuple[int, int], text: str, fg: str, border: str, bg: str | None = None) -> None:
    f = font(HEITI, 18, 1)
    box = draw.textbbox((0, 0), text, font=f)
    x, y = xy
    w = box[2] - box[0] + 30
    draw.rounded_rectangle((x, y, x + w, y + 36), radius=18, fill=bg, outline=border, width=1)
    draw.text((x + 15, y + 8), text, font=f, fill=fg)


def cover_course() -> None:
    img = gradient((10, 62, 52), (15, 107, 91))
    d = ImageDraw.Draw(img, "RGBA")
    # decorative rings
    d.ellipse((820, -160, 1320, 360), outline=(255, 255, 255, 28), width=2)
    d.ellipse((900, -80, 1240, 280), outline=(255, 255, 255, 36), width=1)
    for i in range(6):
        d.line((70, 610 + i * 18, 360 + i * 30, 610 + i * 18), fill=(255, 255, 255, 16), width=1)

    brand(d, "#dceee7")
    pill(d, (952, 56), "课程视频", "#dceee7", (220, 238, 231, 100), (255, 255, 255, 18))

    d.text((72, 210), "课程视频加工", font=fit(d, "课程视频加工", SONGTI, 96, 1, 1040), fill="#fffdf8")
    d.text((76, 340), "转写 · 字幕 · 切片 · 题库", font=font(HEITI, 36, 1), fill="#cfe9e1")
    d.line((76, 420, 240, 420), fill="#e3b47a", width=4)
    d.text((76, 452), "45 分钟/课时 · 2–3 个工作日交付", font=font(HEITI, 24, 1), fill="#b9d8ce")
    d.text((76, 610), "COURSE  →  ASSETS", font=font(HEITI, 18, 1), fill=(220, 238, 231, 120))
    d.text((76, 700), "1,200 UT 起 / 课时", font=font(SONGTI, 30, 1), fill="#e3b47a")
    d.text((900, 700), "DOCX · SRT · MP4 · JSON", font=font(HEITI, 16, 1), fill=(220, 238, 231, 130))
    img.save(OUT / "course-video.png", quality=95)


def cover_workbook() -> None:
    img = Image.new("RGB", (W, H), "#f7f3e9")
    d = ImageDraw.Draw(img, "RGBA")
    # paper grid
    for x in range(0, W, 40):
        d.line((x, 0, x, H), fill=(216, 208, 191, 90), width=1)
    for y in range(0, H, 40):
        d.line((0, y, W, y), fill=(216, 208, 191, 90), width=1)
    # document stack
    d.rounded_rectangle((840, 190, 1120, 690), radius=18, fill=(255, 253, 248, 235), outline=(216, 208, 191, 255), width=2)
    d.rounded_rectangle((870, 160, 1150, 660), radius=18, fill=(255, 253, 248, 245), outline=(216, 208, 191, 255), width=2)
    for i in range(7):
        y = 220 + i * 48
        d.rounded_rectangle((905, y, 1115, y + 10), radius=5, fill=(216, 208, 191, 210))
    d.rounded_rectangle((905, 590, 1040, 602), radius=6, fill=(15, 107, 91, 160))
    d.rounded_rectangle((0, 0, 10, H), radius=0, fill="#0f6b5b")

    brand(d, "#16201d", "教辅数字化")
    pill(d, (952, 56), "教辅 / Word / PPT", "#0f6b5b", (15, 107, 91, 100), (220, 238, 231, 180))

    d.text((96, 190), "教辅扫描件", font=fit(d, "教辅扫描件", SONGTI, 92, 0, 700), fill="#16201d")
    d.text((96, 306), "转 Word + 投屏 PPT", font=fit(d, "转 Word + 投屏 PPT", SONGTI, 58, 1, 720), fill="#0f6b5b")
    d.line((96, 410, 270, 410), fill="#b96e22", width=4)
    d.text((96, 444), "保留插图 · 表格 · 填空 · 答案页", font=font(HEITI, 27, 1), fill="#6b7168")
    d.text((96, 500), "按章/节排版 · 每题标原书页码", font=font(HEITI, 22, 1), fill="#6b7168")
    d.text((96, 610), "单节 / 单章 / 整册", font=font(SONGTI, 32, 1), fill="#16201d")
    d.text((96, 700), "600 UT 起 / 单节", font=font(SONGTI, 30, 1), fill="#b96e22")
    d.text((840, 728), "DOCX · PPTX · PDF", font=font(HEITI, 16, 1), fill=(107, 113, 104, 180))
    img.save(OUT / "workbook.png", quality=95)


def cover_questions() -> None:
    img = Image.new("RGB", (W, H), "#16201d")
    d = ImageDraw.Draw(img, "RGBA")
    # data grid
    for i in range(9):
        x = 760 + (i % 3) * 130
        y = 150 + (i // 3) * 120
        d.rounded_rectangle((x, y, x + 96, y + 72), radius=10, fill=(255, 255, 255, 12), outline=(159, 227, 210, 55), width=1)
        d.rounded_rectangle((x + 14, y + 18, x + 72, y + 25), radius=4, fill=(227, 180, 122, 110))
        d.rounded_rectangle((x + 14, y + 38, x + 58, y + 44), radius=3, fill=(159, 227, 210, 80))
    d.line((64, 600, 64, 760), fill="#b96e22", width=4)
    brand(d, "#f2efe6", "试题加工")
    pill(d, (948, 56), "试题 / 题库", "#cfe9e1", (159, 227, 210, 100), (255, 255, 255, 14))

    d.text((96, 190), "试题加工", font=fit(d, "试题加工", SONGTI, 100, 1, 620), fill="#fffdf8")
    d.text((96, 320), "交付成 Excel / JSON / API", font=fit(d, "交付成 Excel / JSON / API", SONGTI, 48, 1, 630), fill="#9fe3d2")
    d.text((96, 410), "录入 · 结构化 · 清洗 · QA", font=font(HEITI, 30, 1), fill="#b9c9c2")
    d.text((96, 470), "客户提供源文件 · 版权归客户", font=font(HEITI, 22, 1), fill="#8fa39a")
    d.text((96, 610), "2,000 UT 起 / 100 题", font=font(SONGTI, 30, 1), fill="#e3b47a")
    d.text((96, 690), "20 题样张免费评估", font=font(HEITI, 20, 1), fill="#8fa39a")
    img.save(OUT / "questions.png", quality=95)


if __name__ == "__main__":
    cover_course()
    cover_workbook()
    cover_questions()
    for p in sorted(OUT.glob("*.png")):
        print(p, p.stat().st_size)
