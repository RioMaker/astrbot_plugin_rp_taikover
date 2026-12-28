"""可可子夏季花火大会。50 分起评级落在太鼓鼓面中央。"""

from __future__ import annotations

from dataclasses import dataclass

from PIL import Image

if __package__:
    from .rp_kekezi import SeasonalScene
else:
    from rp_kekezi import SeasonalScene


@dataclass(frozen=True, kw_only=True)
class SummerScene(SeasonalScene):
    folder = "summer"
    daylight: bool = False
    # 文字衬底的不透明度、宽度、羽化宽度和顶部渐变高度。
    tint: tuple[int, float, float, float]

    def shade_for_text(self, art: Image.Image) -> Image.Image:
        opacity, extent, feather, top_fade = self.tint
        return self._tint(
            art,
            opacity=opacity,
            extent=extent,
            feather=feather,
            top_fade=top_fade,
            foot_start=0.927,
        )

    def column_layout(
        self, side: int, row: int, height: int
    ) -> tuple[float, float, int]:
        span, x, y = super().column_layout(side, row, height)
        # 避让烟花、鼓棒和偏向一侧的太鼓。
        if self.asset == "H50" and row == 0:
            y += round(height * 0.032)
        elif self.asset == "H70":
            span, x = (0.189, 0.113) if side == 0 else (0.192, 0.119)
            y += round(height * (0.06, 0.022, 0)[row])
        elif self.asset == "H90":
            y += round(height * (0.062, 0.025, 0.004)[row])
        elif self.asset in ("H60", "H80", "H95"):
            span, x = 0.214, 0.129
        elif self.asset == "H100":
            span, x = (0.187, 0.113) if side == 0 else (0.202, 0.127)
        return span, x, y


SCENES = (
    SummerScene(
        0, "H00", "祭典中止", None, "#8ADBFF", "#040E27", tint=(152, 0.28, 0.10, 0.25)
    ),
    SummerScene(
        24,
        "H01",
        "酷暑难耐",
        None,
        "#135583",
        "#E6F7FF",
        daylight=True,
        tint=(197, 0.291, 0.093, 0.26),
    ),
    SummerScene(
        49,
        "H25",
        "草莓刨冰",
        None,
        "#983558",
        "#FFF0F3",
        daylight=True,
        tint=(193, 0.289, 0.09, 0.25),
    ),
    SummerScene(
        59,
        "H50",
        "初次鼓响",
        (862, 642, 123),
        "#FFDFEA",
        "#221D49",
        tint=(173, 0.28, 0.095, 0.29),
    ),
    SummerScene(
        69,
        "H60",
        "暮色鼓声",
        (1029, 715, 167),
        "#FFC28E",
        "#321826",
        tint=(182, 0.269, 0.084, 0.295),
    ),
    SummerScene(
        79,
        "H70",
        "银色花火",
        (557, 710, 202),
        "#B6E6FF",
        "#081839",
        tint=(186, 0.251, 0.081, 0.312),
    ),
    SummerScene(
        89,
        "H80",
        "黄金祭典",
        (904, 675, 227),
        "#FFDC80",
        "#24131F",
        tint=(184, 0.265, 0.085, 0.286),
    ),
    SummerScene(
        94,
        "H90",
        "绯色狂欢",
        (829, 682, 248),
        "#FFB0D6",
        "#301135",
        tint=(184, 0.271, 0.089, 0.35),
    ),
    SummerScene(
        99,
        "H95",
        "紫电雷鸣",
        (960, 546, 270),
        "#E0C3FF",
        "#190D35",
        tint=(184, 0.259, 0.081, 0.30),
    ),
    SummerScene(
        100,
        "H100",
        "盛夏大祭典",
        (635, 565, 321),
        "#FFDA86",
        "#150E32",
        tint=(201, 0.246, 0.072, 0.354),
    ),
)


def scene_for_score(score: int) -> SummerScene:
    if not 0 <= score <= 100:
        raise ValueError("RP 必须在 0 到 100 之间")
    return next(scene for scene in SCENES if score <= scene.max_rp)
