"""可可子主题共用的原画坐标、缩放与文字衬底。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

from PIL import Image, ImageChops


@dataclass(frozen=True)
class Scene:
    max_rp: int
    asset: str
    name: str
    # 以 1672 × 941 为参考，记录评级或分数的中心与边长。None 表示画面中央留空。
    orb: tuple[int, int, int] | None
    accent: str
    background: str

    def badge(self, width: int, height: int) -> tuple[int, int, int] | None:
        if self.orb is None:
            return None
        x, y, size = self.orb
        return (
            round(x * width / 1672),
            round(y * height / 941),
            round(size * height / 941),
        )

    def column_layout(
        self, side: int, row: int, height: int
    ) -> tuple[float, float, int]:
        """列宽和中心距侧边的比例，以及标签在插画上的纵坐标。"""
        return 0.23, 0.14, round(height * (0.218 + row * 0.21))

    def load(
        self, folder: Path, width: int, height: int | None = None
    ) -> Image.Image | None:
        try:
            with Image.open(folder / f"{self.asset}.jpg") as source:
                if height is None:
                    height = round(width * source.height / source.width)
                return source.convert("RGB").resize(
                    (width, height), Image.Resampling.LANCZOS
                )
        except OSError:
            return None

    def _tint(
        self,
        art: Image.Image,
        *,
        opacity: int,
        extent: float = 0.298,
        feather: float = 0.085,
        top_fade: float = 0.20,
        foot_start: float = 0.87,
    ) -> Image.Image:
        """只在两侧加文字衬底，底部渐隐。中央的脸、双手和评级保持原色。"""
        width, height = art.size
        # 先生成一维蒙版，避免在 Python 中逐像素处理整幅插画。
        side = Image.new("L", (width, 1))
        side.putdata(
            [
                round(
                    opacity
                    * max(0, min(1, (extent - min(x, width - 1 - x) / width) / feather))
                )
                for x in range(width)
            ]
        )
        vertical = Image.new("L", (1, height))
        vertical.putdata(
            [
                round(
                    255
                    * min(1, y / (top_fade * height), (height - y) / (0.22 * height))
                )
                for y in range(height)
            ]
        )
        shade = ImageChops.multiply(side.resize(art.size), vertical.resize(art.size))
        foot = Image.new("L", (1, height))
        foot.putdata(
            [
                round(
                    255
                    * max(0, (y / (height - 1) - foot_start) / (1 - foot_start)) ** 1.5
                )
                for y in range(height)
            ]
        )
        shade = ImageChops.screen(shade, foot.resize(art.size))
        return Image.composite(Image.new("RGBA", art.size, self.background), art, shade)


@dataclass(frozen=True)
class SeasonalScene(Scene):
    """季节插画共用 16:9 画幅，分数显示在插画下方。"""

    folder: ClassVar[str]
    # 部分窄列需要为宜忌指定分句位置，只在排版时使用。
    advice_breaks: ClassVar[dict[str, str]] = {}
    daylight: bool = True

    def artwork(self, resource_dir: Path, score: int, width: int) -> Image.Image | None:
        art = self.load(
            resource_dir / "background" / self.folder, width, round(width * 9 / 16)
        )
        return art.convert("RGBA") if art is not None else None

    def column_layout(
        self, side: int, row: int, height: int
    ) -> tuple[float, float, int]:
        _, _, y = super().column_layout(side, row, height)
        if self.max_rp == 100:
            # 为满分画面上方的冰城或彩虹花火留白。
            y += (36, 14, 1)[row]
        return 0.223, 0.137, y


_CLAUSE_STARTS = (
    "不要",
    "没保存",
    "因为",
    "就",
    "才",
    "跟着",
    "别",
    "再",
    "可以",
    "如果",
    "还是",
    "容易",
    "记得",
    "需要",
    "之后",
    "可能",
    "建议",
    "忘记",
    "但是",
    "不然",
)
_TAIKO_TERMS = {"音符", "太鼓", "全良", "全连"}


def balance_lines(draw, font, span: int, lines: list[str]) -> list[str]:
    """优先在标点或分句处折行，避免孤字或拆开英文单词。"""
    text = "".join(lines)
    marks = "，。？！、,.!?；："
    choices = []
    for pos in range(2, len(text) - 1):
        left, right = text[:pos], text[pos:]
        if right[0] in marks + "）】”》」" or left[-1] in "（【“《「":
            continue
        pair = text[pos - 1 : pos + 1]
        if (pair.isascii() and pair.isalnum()) or pair in _TAIKO_TERMS:
            continue
        a, b = draw.textlength(left, font=font), draw.textlength(right, font=font)
        if max(a, b) > span:
            continue
        priority = (
            0 if left[-1] in marks else 1 if right.startswith(_CLAUSE_STARTS) else 2
        )
        choices.append((priority, abs(a - b), -pos))
    if not choices:
        return lines
    split = -min(choices)[2]
    return [text[:split], text[split:]]
