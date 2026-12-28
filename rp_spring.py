"""春日三景。车头牌、花心、樱饼兔肚皮分别承载 50 分起的评级。"""

from __future__ import annotations

from PIL import Image

if __package__:
    from .rp_kekezi import SeasonalScene
else:
    from rp_kekezi import SeasonalScene

# 这些构图两侧需要为花枝、列车或伸展的双臂留出更多空间。
NARROW = {"T90", "T100", "G100", "R100", "T80", "G80", "T95", "G95", "R95"}


class SpringScene(SeasonalScene):
    folder = "spring"

    def shade_for_text(self, art: Image.Image) -> Image.Image:
        opacity = 199 if self.daylight else 170
        extent = 0.26 if self.max_rp >= 94 else 0.281
        top_fade = 0.35 if self.max_rp == 100 else 0.255
        if self.asset in NARROW:
            extent = 0.239
        if self.asset == "R00":
            top_fade = 0.38
        return self._tint(
            art,
            opacity=opacity,
            extent=extent,
            feather=0.082,
            top_fade=top_fade,
            foot_start=0.933,
        )

    def column_layout(
        self, side: int, row: int, height: int
    ) -> tuple[float, float, int]:
        span, x, y = super().column_layout(side, row, height)
        if self.max_rp >= 94:
            span, x = 0.201, 0.124
        if self.asset in NARROW:
            span, x = 0.177, 0.108
        if self.asset in ("T100", "R100") and side == 0:
            y += round((0.085, 0.039, 0.009)[row] * height)
        if self.asset == "T90" and side == 1:
            y += round((0.052, 0.022, 0.005)[row] * height)
        if self.asset == "R00":
            y += round((0.077, 0.04, 0.0)[row] * height)
        if self.asset == "T80" and side == 1:
            y = round((0.104, 0.414, 0.647)[row] * height)
        if self.asset in ("T60", "T70", "R60", "R80"):
            span, x = 0.195, 0.119
        if self.asset == "T01" and side == 0:
            span, x = 0.19, 0.11
            y = round((0.175, 0.363, 0.68)[row] * height)
        if self.asset == "R70" and side == 0:
            y = round((0.16, 0.338, 0.61)[row] * height)
        if self.asset == "G95":
            y += round((0.063, 0.022, 0.0)[row] * height)
        if self.asset == "R95":
            y += round((0.056, 0.027, 0.0)[row] * height)
        return span, x, y


TRAIN = (
    SpringScene(0, "T00", "凋零终点站", None, "#FFC4C0", "#210F23", daylight=False),
    SpringScene(24, "T01", "错过的列车", None, "#B8E1FF", "#112744", daylight=False),
    SpringScene(49, "T25", "春日候车亭", None, "#854034", "#FFF2EA"),
    SpringScene(59, "T50", "初樱车头牌", (857, 700, 124), "#1C5F83", "#ECF9FF"),
    SpringScene(69, "T60", "春风启程", (1038, 592, 191), "#8E4127", "#FFF3E9"),
    SpringScene(79, "T70", "沿途花开", (596, 631, 218), "#215989", "#E5F6FF"),
    SpringScene(89, "T80", "黄金花海", (621, 665, 231), "#874313", "#FFF6D8"),
    SpringScene(94, "T90", "千本樱盛放", (591, 632, 261), "#953352", "#FFF0F4"),
    SpringScene(
        99, "T95", "月下夜樱", (1085, 573, 270), "#E4BCFF", "#160D36", daylight=False
    ),
    SpringScene(100, "T100", "开往春天的奇迹", (1052, 582, 281), "#92354A", "#FFF4E6"),
)

GARDEN = (
    SpringScene(0, "G00", "枯萎的花园", None, "#FFCA91", "#231626", daylight=False),
    SpringScene(24, "G01", "等不到发芽", None, "#305A78", "#E6F1FC"),
    SpringScene(49, "G25", "第一片新叶", None, "#386038", "#F0FAE9"),
    SpringScene(59, "G50", "初绽雏菊", (865, 646, 91), "#216151", "#EAF9EA"),
    SpringScene(69, "G60", "橙光金盏", (804, 586, 95), "#92411A", "#FFF1D9"),
    SpringScene(
        79, "G70", "银色月光花", (1021, 620, 137), "#ACEBFF", "#0F243D", daylight=False
    ),
    SpringScene(89, "G80", "向阳而生", (612, 585, 164), "#804409", "#FFF8DC"),
    SpringScene(94, "G90", "春樱盛开", (1020, 544, 179), "#903058", "#FFF2F5"),
    SpringScene(
        99, "G95", "紫夜花灵", (621, 543, 234), "#E1BCFF", "#21133B", daylight=False
    ),
    SpringScene(100, "G100", "云端秘密花园", (591, 616, 300), "#864170", "#FFF5ED"),
)

RABBIT = (
    SpringScene(0, "R00", "最后一串团子", None, "#FFBFD2", "#211531", daylight=False),
    SpringScene(24, "R01", "空空的便当", None, "#334773", "#E8EFFB"),
    SpringScene(49, "R25", "花见野餐", None, "#963A4B", "#FFF3EF"),
    SpringScene(59, "R50", "掌心初遇", (846, 777, 103), "#824055", "#FEEDF6"),
    SpringScene(69, "R60", "双手捧春", (1039, 579, 158), "#93491D", "#FFF2E3"),
    SpringScene(79, "R70", "怀中好梦", (817, 728, 189), "#315B85", "#E7F6FB"),
    SpringScene(89, "R80", "暖阳抱抱", (997, 628, 230), "#884018", "#FFF4D9"),
    SpringScene(94, "R90", "花见好朋友", (630, 675, 264), "#8F3452", "#FFEFF3"),
    SpringScene(
        99, "R95", "月夜同行", (953, 644, 297), "#E7CAFF", "#1B1038", daylight=False
    ),
    SpringScene(100, "R100", "飞往彩虹神社", (1003, 654, 324), "#8A3458", "#FFF1E3"),
)


def scene_for_score(scenes: tuple[SpringScene, ...], score: int) -> SpringScene:
    if not 0 <= score <= 100:
        raise ValueError("RP 必须在 0 到 100 之间")
    return next(scene for scene in scenes if score <= scene.max_rp)
