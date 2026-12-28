"""冬季三景。评级跟随雪球与雪人、雪花姜饼的糖霜和鲸鱼的白色肚皮。"""

from __future__ import annotations

from typing import ClassVar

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


# 左右两列分别避开姜饼、鲸鳍和人物。每组为三行标签相对画幅的高度。
_ROWS = {
    ("B70", 1): (0.120, 0.370, 0.730),
    ("B95", 0): (0.125, 0.397, 0.694),
    ("B100", 0): (0.115, 0.391, 0.688),
    ("B100", 1): (0.158, 0.436, 0.773),
    ("W60", 1): (0.128, 0.375, 0.715),
    ("W70", 1): (0.192, 0.380, 0.562),
    ("W80", 0): (0.156, 0.360, 0.725),
    ("W80", 1): (0.115, 0.373, 0.690),
    ("W90", 0): (0.126, 0.320, 0.724),
    ("W95", 1): (0.101, 0.455, 0.692),
    ("W100", 0): (0.268, 0.486, 0.722),
    ("W100", 1): (0.119, 0.360, 0.734),
}


class WinterStoryScene(SeasonalScene):
    folder = "winter"
    advice_breaks: ClassVar[dict[str, str]] = {
        line.replace("\n", ""): line
        for line in (
            "解决一个一直\n看不顺眼的小问题",
            "在没有备份的\n情况下大胆尝试",
            "把脑子里的想法\n记录下来",
            "因为一局掉一个良\n就怀疑人生",
            "相信第一眼\n看中的那首歌",
            "主动联系一个\n很久没联系的人",
            "因为最后一个音符\n掉可怒刷十局",
            "挑战一首比平时\n稍难的谱面",
        )
    }

    def _column_style(self) -> tuple[float, float, float]:
        """列宽、中心距侧边和衬底宽度，均为画幅比例。"""
        if self.asset in ("B00", "W00", "B25"):
            return 0.223, 0.137, 0.273
        if self.max_rp <= 59:
            return 0.199, 0.121, 0.251
        if self.max_rp <= 94:
            return 0.175, 0.105, 0.228
        if self.max_rp == 99:
            return 0.163, 0.099, 0.201
        if self.asset == "B100":
            return 0.180, 0.105, 0.201
        return 0.180, 0.107, 0.219

    def column_layout(
        self, side: int, row: int, height: int
    ) -> tuple[float, float, int]:
        span, x, _ = self._column_style()
        rows = _ROWS.get((self.asset, side))
        y = (
            round(height * rows[row])
            if rows
            else super().column_layout(side, row, height)[2]
        )
        if self.max_rp == 59 and row == 1:
            span, x = 0.223, 0.131
        elif self.asset == "B80" and side == 0:
            span, x = 0.164, 0.098
        elif self.asset == "B100" and side == 1:
            span, x = (0.180, 0.108) if row == 1 else (0.157, 0.094)
        if row == 2:
            # 推荐 BPM 和星级的第二行需要容纳完整短句。
            span, x = max(0.175, span), max(0.104, x)
        return span, x, y

    def shade_for_text(self, art: Image.Image) -> Image.Image:
        _, _, extent = self._column_style()
        return self._tint(
            art,
            opacity=199 if self.daylight else 170,
            extent=extent,
            feather=0.069,
            top_fade=0.35 if self.max_rp == 100 else 0.26,
            foot_start=0.937,
        )


GINGERBREAD = (
    WinterStoryScene(
        0, "B00", "焦黑的姜饼屋", None, "#FFBD9B", "#29172A", daylight=False
    ),
    WinterStoryScene(24, "B01", "面粉大作战", None, "#754044", "#FFF4E8"),
    WinterStoryScene(49, "B25", "揉进一场雪", None, "#8D4626", "#FFF3DA"),
    WinterStoryScene(59, "B50", "第一片糖霜", (856, 703, 119), "#66452B", "#FFF8EF"),
    WinterStoryScene(69, "B60", "肉桂出炉", (607, 512, 178), "#934018", "#FFF1E3"),
    WinterStoryScene(79, "B70", "冰糖银花", (1111, 526, 214), "#345680", "#F0F8FF"),
    WinterStoryScene(89, "B80", "蜂蜜流金", (562, 365, 259), "#804212", "#FFF6DC"),
    WinterStoryScene(94, "B90", "莓果旋舞", (1010, 497, 277), "#923254", "#FFF0F4"),
    WinterStoryScene(
        99, "B95", "午夜糖果橱窗", (584, 408, 286), "#F1C7FF", "#291538", daylight=False
    ),
    WinterStoryScene(
        100, "B100", "云上姜饼钟楼", (640, 499, 331), "#9F3D33", "#FFF3E9"
    ),
)


WHALE = (
    WinterStoryScene(
        0, "W00", "熄灯的海岬", None, "#A8DFFF", "#08152A", daylight=False
    ),
    WinterStoryScene(24, "W01", "雾中等候", None, "#B4DBED", "#10263B", daylight=False),
    WinterStoryScene(49, "W25", "冰下的星光", None, "#1B5E7E", "#ECFAFF"),
    WinterStoryScene(59, "W50", "掌心初啼", (852, 614, 90), "#1A5879", "#ECF8FF"),
    WinterStoryScene(69, "W60", "迎着晨曦", (1142, 535, 169), "#91451E", "#FFF4E4"),
    WinterStoryScene(
        79, "W70", "银月伴游", (877, 680, 248), "#ABE4FF", "#0D2741", daylight=False
    ),
    WinterStoryScene(89, "W80", "追逐日光", (1139, 514, 268), "#874318", "#FFF6E5"),
    WinterStoryScene(
        94, "W90", "玫色跃浪", (542, 552, 281), "#FFBDDB", "#211938", daylight=False
    ),
    WinterStoryScene(
        99, "W95", "穿过紫夜", (1122, 444, 292), "#E0C2FF", "#171337", daylight=False
    ),
    WinterStoryScene(
        100,
        "W100",
        "鲸背上的银河",
        (915, 654, 368),
        "#B4EDFF",
        "#0B193F",
        daylight=False,
    ),
)


def scene_for_score(
    score: int, scenes: tuple[SeasonalScene, ...] = SCENES
) -> SeasonalScene:
    if not 0 <= score <= 100:
        raise ValueError("RP 必须在 0 到 100 之间")
    return next(scene for scene in scenes if score <= scene.max_rp)
