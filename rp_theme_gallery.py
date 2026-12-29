"""为聊天和管理页生成同一张可点选主题汇总图。"""

from __future__ import annotations

from functools import lru_cache
from io import BytesIO
from typing import TYPE_CHECKING

from PIL import Image, ImageDraw, ImageOps

if __package__:
    from . import rp_themes as themes
else:
    import rp_themes as themes

if TYPE_CHECKING:
    from .rp_renderer import RpImageRenderer


MARGIN, GAP, HEADER = 32, 22, 126
WIDTH, PREVIEW, CAPTION = 540, 288, 86
HEIGHT = PREVIEW + CAPTION
INK, GREEN, PAPER = "#173b40", "#087768", "#edf6f1"


def _drum() -> Image.Image:
    """管理页标题旁的小鼓。"""
    icon = Image.new("RGBA", (240, 216))
    draw = ImageDraw.Draw(icon)
    draw.rounded_rectangle((12, 16, 228, 200), 92, "#56bdaf", INK, 13)
    draw.ellipse((12, 16, 196, 200), "#fff8e6", INK, 13)
    draw.ellipse((43, 47, 165, 169), "#fa765c")
    for x in (78, 130):
        draw.rounded_rectangle((x - 6, 83, x + 6, 106), 6, INK)
    draw.arc((82, 95, 126, 137), 12, 168, INK, 11)
    return icon.rotate(15, expand=True, resample=Image.Resampling.BICUBIC).resize(
        (98, 90), Image.Resampling.LANCZOS
    )


def render_gallery(renderer: RpImageRenderer, selection: dict) -> bytes:
    """缓存键包含开放顺序和默认候选，排期切换、改勾选后立即换图。"""
    return _render(
        renderer, tuple(selection["public_themes"]), tuple(selection["themes"])
    )


@lru_cache(maxsize=4)
def _render(
    renderer: RpImageRenderer, pool: tuple[str, ...], defaults: tuple[str, ...]
) -> bytes:
    if not pool:
        raise ValueError("没有可展示的主题")
    columns = 1 if len(pool) == 1 else 2
    rows, extra = divmod(len(pool), columns)
    width = MARGIN * 2 + WIDTH * columns + GAP * (columns - 1)
    bottom = HEADER + rows * (HEIGHT + GAP)
    height = bottom + (HEIGHT if extra else 112) + MARGIN
    canvas = Image.new("RGB", (width, height), PAPER)
    draw = ImageDraw.Draw(canvas)

    def label(x, y, text, size, color=INK, anchor="lm"):
        draw.text(
            (x, y), text, color, font=renderer.font(size, bold=True), anchor=anchor
        )

    drum = _drum()
    canvas.paste(drum, (MARGIN - 7, 18), drum)
    label(MARGIN + 100, 62, "RP 主题一览", 58)
    label(width - MARGIN, 64, f"{len(pool)}  套可选", 36, GREEN, "rm")

    mask = Image.new("L", (WIDTH, PREVIEW))
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, WIDTH - 1, PREVIEW + 30), 26, 255)
    art = renderer.resource_dir.parent / "pages" / "themes" / "art"
    for index, key in enumerate(pool):
        code, name = themes.CATALOG[key]
        row, col = divmod(index, columns)
        x, y = MARGIN + col * (WIDTH + GAP), HEADER + row * (HEIGHT + GAP)
        right, base = x + WIDTH - 1, y + HEIGHT - 1
        draw.rounded_rectangle((x, y + 4, right, base + 4), 26, "#d4e8de")
        draw.rounded_rectangle((x, y, right, base), 26, "white")
        try:
            with Image.open(art / f"{key}.jpg") as source:
                preview = ImageOps.fit(source, mask.size, Image.Resampling.LANCZOS)
            canvas.paste(preview, (x, y), mask)
        except OSError:
            label(x + WIDTH // 2, y + PREVIEW // 2, "预览暂缺", 36, GREEN, "mm")

        if key in defaults:
            badge = "默认出图" if len(defaults) == 1 else "默认候选"
            draw.rounded_rectangle((x + 14, y + 14, x + 158, y + 62), 14, "#ffebae")
            label(x + 86, y + 38, badge, 29, "#743610", "mm")
        center = y + PREVIEW + CAPTION // 2
        label(x + 20, center, name, 38)
        draw.rounded_rectangle(
            (right - 128, center - 30, right - 16, center + 30), 18, GREEN
        )
        label(right - 72, center, code, 40, "white", "mm")

    # 奇数套时，示例填入末行空位。其余情况放在底部横栏。
    x = MARGIN + (WIDTH + GAP if extra else 0)
    draw.rounded_rectangle((x, bottom, width - MARGIN, height - MARGIN), 26, INK)
    cx, cy = (x + width - MARGIN) // 2, (bottom + height - MARGIN) // 2
    # 麦圆体的空格只有约 0.1 em，留足间距让用户看清指令分隔。
    example = themes.example_command(pool, defaults).replace(" ", "    ")
    if extra:
        label(cx, cy - 61, "指令示例", 40, "#a7eddb", "mm")
        label(cx, cy + 38, example, 78, "white", "mm")
    else:
        label(cx - 40, cy, "指令示例", 38, "#a7eddb", "rm")
        draw.line((cx - 13, cy - 21, cx - 13, cy + 21), "#69948f", 3)
        label(cx + 14, cy, example, 52, "white")
    out = BytesIO()
    canvas.save(out, "JPEG", quality=88, optimize=True)
    return out.getvalue()
