"""可可子冬季场景。雪景使用原画光色，评级跟随雪球或雪人肚子。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PIL import Image

if __package__:
    from .rp_kekezi import Scene
else:
    from rp_kekezi import Scene


@dataclass(frozen=True)
class WinterScene(Scene):
    daylight: bool = True

    def artwork(self, resource_dir: Path, score: int, width: int) -> Image.Image | None:
        # 原画宽度相差 1 像素，所有档位统一使用 16:9 画幅。
        art = self.load(
            resource_dir / "background" / "winter", width, round(width * 9 / 16)
        )
        return art.convert("RGBA") if art is not None else None

    def shade_for_text(self, art: Image.Image) -> Image.Image:
        # 满分时让出冰城堡，初雪成团时避开靠近底边的小雪球。
        castle = self.max_rp == 100
        return self._tint(
            art,
            opacity=135 if castle else (172 if self.daylight else 146),
            extent=0.263 if castle else 0.284,
            feather=0.098,
            top_fade=0.33 if castle else 0.23,
            foot_start=0.938 if self.max_rp == 59 else 0.905,
        )


SCENES = (
    WinterScene(0, "S00", "永夜雷暴", None, "#8AD4FF", "#050C24", daylight=False),
    WinterScene(24, "S01", "风雪独行", None, "#B5DDFF", "#0C1C36", daylight=False),
    WinterScene(49, "S25", "掌心初雪", None, "#385980", "#EAF4FF"),
    WinterScene(59, "S50", "初雪成团", (845, 799, 96), "#254D83", "#F0F7FF"),
    WinterScene(69, "S60", "晨光暖雪", (847, 651, 115), "#91421F", "#FFF3E8"),
    WinterScene(79, "S70", "银霜满林", (901, 484, 153), "#27587C", "#EAF8FF"),
    WinterScene(89, "S80", "雪映金霞", (616, 397, 192), "#8F400C", "#FFF4E4"),
    WinterScene(94, "S90", "绯霞飞雪", (1060, 326, 233), "#923562", "#FFF0F5"),
    WinterScene(
        99, "S95", "极光托雪", (824, 270, 280), "#DFC1FF", "#130E35", daylight=False
    ),
    WinterScene(100, "S100", "虹光冰城", (649, 701, 321), "#6E3295", "#F2F6FF"),
)


def scene_for_score(score: int) -> WinterScene:
    if not 0 <= score <= 100:
        raise ValueError("RP 必须在 0 到 100 之间")
    return next(scene for scene in SCENES if score <= scene.max_rp)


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
