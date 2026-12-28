"""秋日三景。评级分别叠放在水灯、栗形糖霜饼干和月面上。"""

from __future__ import annotations

from PIL import Image

if __package__:
    from .rp_kekezi import SeasonalScene
else:
    from rp_kekezi import SeasonalScene


class AutumnScene(SeasonalScene):
    folder = "autumn"

    def shade_for_text(self, art: Image.Image) -> Image.Image:
        # 把文字衬底收窄，避开两侧的灯面与月亮。
        extent = {
            "A70": 0.201,
            "A80": 0.149,
            "B80": 0.17,
            "C70": 0.201,
            "C80": 0.188,
            "C95": 0.158,
            "C100": 0.179,
        }.get(self.asset, 0.22)
        return self._tint(
            art,
            opacity=194 if self.daylight else 175,
            extent=extent,
            feather=0.082,
            top_fade=0.23,
            foot_start=0.935,
        )

    def column_layout(
        self, side: int, row: int, height: int
    ) -> tuple[float, float, int]:
        span, x, rows = 0.176, 0.106, (0.217, 0.43, 0.643)
        # 避开花栗鼠、月面和满分场景上方的锦鲤。
        if self.asset == "A80" and side == 1:
            # 右下角为顺流而下的灯，签文排在水灯上方。
            span, x, rows = 0.157, 0.091, (0.066, 0.248, 0.428)
        elif self.asset == "B80" and side == 0:
            rows = (0.064, 0.245, 0.427)
        elif self.asset == "B90" and side == 1:
            span, x, rows = 0.158, 0.094, (0.137, 0.49, 0.71)
        elif self.asset == "C90" and side == 1:
            span, x, rows = 0.164, 0.092, (0.185, 0.411, 0.635)
        elif self.asset == "A100" and side == 1:
            span, x, rows = 0.164, 0.094, (0.256, 0.466, 0.675)
        elif self.asset in ("C80", "C95", "C100", "B100") and side == 0:
            span, x = 0.17, 0.098
        return span, x, round(height * rows[row])


MAPLE = (
    AutumnScene(0, "A00", "雨打残灯", None, "#FFB49F", "#1A1221", daylight=False),
    AutumnScene(24, "A01", "逆风", None, "#D9D7FF", "#15182F", daylight=False),
    AutumnScene(49, "A25", "一叶小舟", None, "#245961", "#EEF9F5"),
    AutumnScene(
        59, "A50", "借一星火", (855, 705, 159), "#FFCB80", "#201830", daylight=False
    ),
    AutumnScene(
        69, "A60", "水底第二盏", (994, 652, 224), "#FFD695", "#291527", daylight=False
    ),
    AutumnScene(
        79, "A70", "桥那头的回信", (526, 677, 192), "#FFE4B3", "#14213D", daylight=False
    ),
    AutumnScene(89, "A80", "红叶引路", (1329, 664, 182), "#9E3924", "#FFF3E1"),
    AutumnScene(
        94, "A90", "一河枫灯", (615, 681, 264), "#FFCE80", "#15172F", daylight=False
    ),
    AutumnScene(
        99, "A95", "紫夜锦鲤", (1033, 434, 250), "#FAD5FF", "#1B1132", daylight=False
    ),
    AutumnScene(100, "A100", "鲤跃天河", (1000, 532, 291), "#9B3323", "#FFF3E4"),
)


CHESTNUT = (
    AutumnScene(0, "B00", "最后一颗也焦了", None, "#FFD78D", "#221423", daylight=False),
    AutumnScene(24, "B01", "栗子失踪案", None, "#FFDAA2", "#211930", daylight=False),
    AutumnScene(49, "B25", "分你一半", None, "#854723", "#FFF3DF"),
    AutumnScene(59, "B50", "第一块饼干", (876, 686, 132), "#94401A", "#FFF4DF"),
    AutumnScene(69, "B60", "栗子小挞", (632, 711, 145), "#984318", "#FFF3DE"),
    AutumnScene(79, "B70", "奶油打雪仗", (871, 807, 160), "#903C2A", "#FFF2E9"),
    AutumnScene(89, "B80", "银杏窗开张", (628, 748, 164), "#8A4821", "#FFF4DC"),
    AutumnScene(94, "B90", "栗子山出炉", (1136, 631, 169), "#8D4323", "#FFF4E3"),
    AutumnScene(
        99, "B95", "月光试吃会", (575, 678, 178), "#EFCFFF", "#1D1034", daylight=False
    ),
    AutumnScene(100, "B100", "银杏树上的总店", (630, 668, 218), "#853818", "#FFF1D8"),
)


MOON = (
    AutumnScene(0, "C00", "无月之夜", None, "#B8DDFF", "#071125", daylight=False),
    AutumnScene(24, "C01", "漏掉的拍子", None, "#C9DBFE", "#11192B", daylight=False),
    AutumnScene(49, "C25", "芒草在听", None, "#D6EBFF", "#1B2142", daylight=False),
    AutumnScene(
        59, "C50", "月初生", (1051, 294, 124), "#FFD9B8", "#221936", daylight=False
    ),
    AutumnScene(
        69, "C60", "弦月小调", (523, 304, 172), "#FFDFA5", "#141938", daylight=False
    ),
    AutumnScene(
        79, "C70", "银浪和声", (1150, 351, 241), "#C8FAFF", "#101F38", daylight=False
    ),
    AutumnScene(
        89, "C80", "风送金辉", (478, 256, 212), "#FFD687", "#131C37", daylight=False
    ),
    AutumnScene(
        94, "C90", "一曲月圆", (1168, 290, 263), "#BBE5FF", "#131635", daylight=False
    ),
    AutumnScene(
        99, "C95", "紫霄月阶", (479, 210, 282), "#F0CFFF", "#1F1242", daylight=False
    ),
    AutumnScene(100, "C100", "月宫开演", (511, 255, 291), "#633D79", "#FFF2F2"),
)


def scene_for_score(scenes: tuple[AutumnScene, ...], score: int) -> AutumnScene:
    if not 0 <= score <= 100:
        raise ValueError("RP 必须在 0 到 100 之间")
    return next(scene for scene in scenes if score <= scene.max_rp)
