"""可可子冬季场景。雪景使用原画光色，评级跟随雪球或雪人肚子。"""

from __future__ import annotations

from PIL import Image

if __package__:
    from .rp_kekezi import SeasonalScene
else:
    from rp_kekezi import SeasonalScene


class WinterScene(SeasonalScene):
    folder = "winter"

    def column_layout(
        self, side: int, row: int, height: int
    ) -> tuple[float, float, int]:
        span, x, y = super().column_layout(side, row, height)
        if self.max_rp == 100 and side == 0:
            # 左列避让雪人。
            span, x = 0.207, 0.123
        return span, x, y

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
