"""将同一次历史查询中的每日 RP 按自然月绘制成一张长图。"""

from __future__ import annotations

import calendar
import math
from collections.abc import Mapping, Sequence
from datetime import date
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any

from lunar_python import Solar
from PIL import Image, ImageDraw, ImageOps

if TYPE_CHECKING:
    from .rp_renderer import RpImageRenderer


MARGIN = 56
DAY_WIDTH, DAY_HEIGHT = 152, 164
WIDTH = MARGIN * 2 + 7 * DAY_WIDTH
HEADER, MONTH_TITLE, WEEKDAYS, FOOTER = 166, 288, 58, 84
MONTH_BOTTOM = 56
PAPER, INK, RED, BLUE = "#FFF8E9", "#19364C", "#D94932", "#087F91"
TERM_ROWS = (
    ("小寒", "大寒", "立春", "雨水", "惊蛰", "春分"),
    ("清明", "谷雨", "立夏", "小满", "芒种", "夏至"),
    ("小暑", "大暑", "立秋", "处暑", "白露", "秋分"),
    ("寒露", "霜降", "立冬", "小雪", "大雪", "冬至"),
)
SEASONS = (("春", "#217D5C"), ("夏", "#087F91"), ("秋", "#B95628"), ("冬", "#37669A"))


@lru_cache(maxsize=32)
def _solar_terms(year: int) -> dict[int, dict[int, str]]:
    """节气表包含相邻年份。按公历年筛选，再从当日历法取中文名（含冬至）。"""
    table = Solar.fromYmd(year, 6, 1).getLunar().getJieQiTable()
    months: dict[int, dict[int, str]] = {}
    for day in table.values():
        if day.getYear() == year:
            months.setdefault(day.getMonth(), {})[day.getDay()] = (
                day.getLunar().getJieQi()
            )
    return months


@lru_cache(maxsize=2)
def _term_art(resource_dir: Path) -> dict[str, Image.Image]:
    """按节气名索引插画。文件缺失时仍保留节气名和日期。"""
    try:
        with Image.open(resource_dir / "calendar" / "solar-terms.png") as source:
            sheet = source.convert("RGBA")
    except OSError:
        return {}
    # 1536 × 1024 原画中相邻插画之间的留白位置，避免等分时切到枝叶。
    xs = (0, 266, 518, 766, 1008, 1261, 1536)
    ys = (0, 280, 515, 751, 1024)
    icons = {}
    for row, names in enumerate(TERM_ROWS):
        for col, name in enumerate(names):
            tile = sheet.crop((xs[col], ys[row], xs[col + 1], ys[row + 1]))
            bounds = tile.getchannel("A").point(lambda a: a if a > 8 else 0).getbbox()
            if bounds:
                icons[name] = ImageOps.contain(
                    tile.crop(bounds), (42, 36), Image.Resampling.LANCZOS
                )
    return icons


@lru_cache(maxsize=2)
def _season_art(resource_dir: Path) -> tuple[Image.Image, ...]:
    """从上到下四幅等高的横景，裁去相邻两幅间的边线。"""
    try:
        with Image.open(resource_dir / "calendar" / "seasons.png") as source:
            sheet = source.convert("RGB")
    except OSError:
        return ()
    return tuple(
        sheet.crop(
            (0, i * sheet.height // 4 + 2, sheet.width, (i + 1) * sheet.height // 4 - 2)
        ).resize((WIDTH, MONTH_TITLE), Image.Resampling.LANCZOS)
        for i in range(4)
    )


def _season(month: int) -> int:
    # 以立春、立夏、立秋、立冬所在月份划分四季，1 月沿用上年冬景。
    return (month - 2) % 12 // 3


def _month_background(resource_dir: Path, month: int, height: int) -> Image.Image:
    art = _season_art(resource_dir)
    if not art:
        return Image.new("RGB", (WIDTH, height), PAPER)
    sky = art[_season(month)]
    # 标题左下的天空色沿两侧延伸，日期格下方没有插画。
    panel = Image.new("RGB", (WIDTH, height), sky.getpixel((0, MONTH_TITLE - 1)))
    panel.paste(sky, (0, 0))
    return panel


def _draw_term(
    panel: Image.Image,
    draw: ImageDraw.ImageDraw,
    renderer: RpImageRenderer,
    x: int,
    y: int,
    name: str,
    accent: str,
) -> None:
    """节气固定在日期同行，下面的评级和分数区域专供 RP 使用。"""
    icon = _term_art(renderer.resource_dir).get(name)
    if icon:
        panel.paste(icon, (x + 65 - icon.width // 2, y + 22 - icon.height // 2), icon)
    draw.text(
        (x + DAY_WIDTH - 10, y + 21),
        name,
        font=renderer.font(24, True),
        fill=accent,
        anchor="rm",
        stroke_width=1,
        stroke_fill="#FFFEF9",
    )


def _banner() -> Image.Image:
    """青海波纹和红蓝鼓点。"""
    # 放大绘制曲线后再缩回，避免圆弧边缘出现锯齿。
    banner = Image.new("RGB", (WIDTH * 3, HEADER * 3), INK)
    draw = ImageDraw.Draw(banner)

    def box(*coords: int) -> tuple[int, ...]:
        return tuple(3 * value for value in coords)

    for row in range(7):
        y = row * 32
        for x in range(48 * (row % 2), WIDTH + 48, 96):
            for r in (48, 37, 26, 15):
                draw.pieslice(
                    box(x - r, y - r, x + r, y + r),
                    180,
                    360,
                    fill=INK,
                    outline="#24455A",
                    width=6,
                )
    for x, y, r, color in (
        (WIDTH - 206, 92, 48, "#36C6DC"),
        (WIDTH - 108, 74, 60, "#FF5F43"),
    ):
        draw.ellipse(
            box(x - r, y - r, x + r, y + r), fill=color, outline="#FFF3D8", width=21
        )
        for dx in (-r // 3, r // 3):
            draw.ellipse(box(x + dx - 5, y - 12, x + dx + 5, y + 1), fill="#1F2735")
        draw.arc(box(x - 15, y - 3, x + 15, y + 19), 8, 172, fill="#1F2735", width=12)
    for x, y in ((WIDTH - 294, 106), (WIDTH - 251, 34), (WIDTH - 40, 131)):
        draw.polygon(
            [
                box(x + dx, y + dy)
                for dx, dy in (
                    (0, -15),
                    (4, -4),
                    (14, 0),
                    (4, 4),
                    (0, 15),
                    (-4, 4),
                    (-14, 0),
                    (-4, -4),
                )
            ],
            fill="#FFCF5A",
        )
    draw.rectangle(box(0, HEADER - 6, WIDTH, HEADER), fill="#FFC051")
    return banner.resize((WIDTH, HEADER), Image.Resampling.LANCZOS)


def _month(
    renderer: RpImageRenderer,
    year: int,
    month: int,
    weeks: list[list[int]],
    scores: dict[int, int],
    icons: dict[str, Image.Image | None],
) -> Image.Image:
    top = MONTH_TITLE + WEEKDAYS
    height = top + len(weeks) * DAY_HEIGHT + MONTH_BOTTOM
    panel = _month_background(renderer.resource_dir, month, height)
    draw = ImageDraw.Draw(panel, "RGBA")
    season, accent = SEASONS[_season(month)]
    terms = _solar_terms(year)[month]
    draw.rounded_rectangle((MARGIN, 60, MARGIN + 61, 121), radius=14, fill=accent)
    draw.text(
        (MARGIN + 30, 89),
        season,
        font=renderer.font(42, True),
        fill="white",
        anchor="mm",
    )
    draw.text(
        (MARGIN + 80, 89),
        f"{year} 年 {month} 月",
        font=renderer.font(58, True),
        fill=INK,
        anchor="lm",
    )
    average = sum(scores.values()) / len(scores)
    stats = (
        ("记录天数", len(scores)),
        ("平均 RP", f"{average:.1f}"),
        ("最高 RP", max(scores.values())),
    )
    for i, (label, value) in enumerate(stats):
        cx = MARGIN + 56 + 136 * i
        draw.text(
            (cx, 176), str(value), font=renderer.font(37, True), fill=INK, anchor="mm"
        )
        draw.text(
            (cx, 220), label, font=renderer.font(24, True), fill="#425E69", anchor="mm"
        )

    for col, label in enumerate("一二三四五六日"):
        x = MARGIN + col * DAY_WIDTH
        color = BLUE if col == 5 else RED if col == 6 else INK
        draw.rectangle((x, MONTH_TITLE, x + DAY_WIDTH, top), fill=accent)
        draw.text(
            (x + DAY_WIDTH // 2, MONTH_TITLE + WEEKDAYS // 2),
            "周" + label,
            font=renderer.font(27, True),
            fill="white",
            anchor="mm",
        )
        for row, week in enumerate(weeks):
            day = week[col]
            y = top + row * DAY_HEIGHT
            score = scores.get(day)
            fill = "white" if day else (255, 255, 255, 80)
            if score == 100:
                fill = (255, 239, 176, 228)
            draw.rectangle(
                (x, y, x + DAY_WIDTH - 1, y + DAY_HEIGHT - 1),
                fill=fill,
                outline=(90, 92, 92, 52),
            )
            if not day:
                continue
            draw.text(
                (x + 12, y + 20),
                str(day),
                font=renderer.font(24, True),
                fill=color,
                anchor="lm",
            )
            if day in terms:
                _draw_term(panel, draw, renderer, x, y, terms[day], accent)
            if score is None:
                continue

            center = x + DAY_WIDTH // 2
            rank_y = y + 83
            rank = renderer.rank_catalog.for_score(score)
            if rank.icon not in icons:
                icons[rank.icon] = renderer._load_icon(rank.icon, (92, 80))
            icon = icons[rank.icon]
            # 未评级的内置图是全透明的。缺图时也保留等级名和实际分数。
            if icon and icon.getbbox():
                panel.paste(
                    icon, (center - icon.width // 2, rank_y - icon.height // 2), icon
                )
            else:
                draw.text(
                    (center, rank_y),
                    rank.name,
                    font=renderer.font(26, True),
                    fill="#617186",
                    anchor="mm",
                )
            draw.text(
                (center, y + 144),
                f"RP {score}",
                font=renderer.font(31, True),
                fill=RED if score == 100 else INK,
                anchor="mm",
            )
    return panel


def draw_history_calendar(
    renderer: RpImageRenderer, user_name: str, records: Sequence[Mapping[str, Any]]
) -> Image.Image:
    if not records:
        raise ValueError("没有可绘制的 RP 记录")
    days = {date.fromisoformat(r["date"]): int(r["luck_value"]) for r in records}
    months: dict[tuple[int, int], dict[int, int]] = {}
    for day in sorted(days):
        months.setdefault((day.year, day.month), {})[day.day] = days[day]
    cal = calendar.Calendar(firstweekday=calendar.MONDAY)
    grids = {key: cal.monthdayscalendar(*key) for key in months}

    # 稀疏记录可能跨很多年。先算尺寸，逐月缩放并拼接，避免分配整幅原尺寸长图。
    height = (
        HEADER
        + FOOTER
        + sum(
            MONTH_TITLE + WEEKDAYS + DAY_HEIGHT * len(weeks) + MONTH_BOTTOM
            for weeks in grids.values()
        )
    )
    scale = min(1.0, math.sqrt(16_000_000 / (WIDTH * height)), 65_000 / height)
    canvas = Image.new("RGB", (round(WIDTH * scale), round(height * scale)), PAPER)
    offset = 0

    def append(panel: Image.Image) -> None:
        nonlocal offset
        y = round(offset * scale)
        offset += panel.height
        if scale < 1:
            panel = panel.resize(
                (canvas.width, round(offset * scale) - y), Image.Resampling.LANCZOS
            )
        canvas.paste(panel, (0, y))

    banner = _banner()
    draw = ImageDraw.Draw(banner)
    title_font = renderer.font(52, True)
    name = renderer._truncate_text(
        draw, " ".join(user_name.split()) or "我", title_font, 510
    )
    draw.text(
        (MARGIN, 56), f"{name} 的 RP 月历", font=title_font, fill="#FFFAED", anchor="lm"
    )
    period = f"{min(days):%Y.%m.%d}"
    if len(days) > 1:
        period += f"   至   {max(days):%Y.%m.%d}"
    subtitle = f"{period}     ·     共 {len(days)} 条记录"
    draw.text(
        (MARGIN + 2, 118),
        subtitle,
        font=renderer.font(26, True),
        fill="#FFDA83",
        anchor="lm",
    )
    append(banner)
    icons: dict[str, Image.Image | None] = {}
    for (year, month), weeks in grids.items():
        append(_month(renderer, year, month, weeks, months[year, month], icons))

    footer = Image.new("RGB", (WIDTH, FOOTER), PAPER)
    draw = ImageDraw.Draw(footer)
    draw.text(
        (MARGIN, 42),
        "/rp   历史   详情      查看每日签文和宜忌",
        font=renderer.font(25, True),
        fill=INK,
        anchor="lm",
    )
    draw.text(
        (WIDTH - MARGIN, 42),
        "北京时间",
        font=renderer.font(24, True),
        fill="#657483",
        anchor="rm",
    )
    append(footer)
    return canvas
