"""新春八景。按审核稿为糖瓜、招牌、红包、额镜、小羊、元宝、星盘和宫灯定位评级。"""

from __future__ import annotations

from PIL import Image

if __package__:
    from .rp_kekezi import SeasonalScene
else:
    from rp_kekezi import SeasonalScene


# 收窄文字衬底，并在两边的手、醒狮和小羊面部保留原画亮度。
_CLEAR = {
    "A01": ((0.192, 0.461), (0, 0)),
    "B70": ((0, 0), (0.31, 0.587)),
    "B95": ((0, 0), (0.233, 0.502)),
    "D60": ((0.421, 0.665), (0, 0)),
    "D70": ((0, 0), (0.33, 0.60)),
    "D80": ((0.338, 0.605), (0.342, 0.60)),
    "E01": ((0, 0), (0.458, 0.753)),
    "E25": ((0.415, 0.71), (0, 0)),
    "E80": ((0.602, 0.91), (0.404, 0.736)),
    "E95": ((0.409, 0.702), (0.403, 0.713)),
    "E100": ((0.526, 0.853), (0.373, 0.723)),
    "F100": ((0, 0), (0.25, 0.525)),
}
# 粉雅样卡的衬底不透明度、边缘宽度。
_PINK = {
    "A": (200, 0.219),
    "B": (207, 0.186),
    "C": (186, 0.216),
    "D": (209, 0.195),
    "E": (195, 0.205),
    "F": (187, 0.216),
    "G": (171, 0.216),
    "H": (185, 0.215),
}

# (原画, 左右列) → (列宽, 中心距侧边, 三行纵坐标)，均为画幅比例。
_COLUMNS = {
    ("A01", 0): (0.167, 0.102, (0.081, 0.478, 0.703)),
    ("B01", 1): (0.157, 0.092, (0.346, 0.554, 0.755)),
    ("B70", 0): (0.152, 0.09, (0.185, 0.416, 0.689)),
    ("B70", 1): (0.149, 0.087, (0.112, 0.588, 0.77)),
    ("B90", 0): (0.155, 0.093, (0.198, 0.437, 0.673)),
    ("B90", 1): (0.15, 0.088, (0.198, 0.437, 0.673)),
    ("B95", 1): (0.156, 0.089, (0.092, 0.526, 0.745)),
    ("D60", 0): (0.155, 0.09, (0.071, 0.251, 0.694)),
    ("D70", 1): (0.157, 0.091, (0.064, 0.236, 0.647)),
    ("D80", 0): (0.157, 0.091, (0.064, 0.236, 0.647)),
    ("D80", 1): (0.157, 0.091, (0.064, 0.236, 0.647)),
    ("D90", 0): (0.151, 0.09, (0.166, 0.366, 0.633)),
    ("D90", 1): (0.176, 0.106, (0.166, 0.366, 0.633)),
    ("E01", 1): (0.157, 0.092, (0.095, 0.291, 0.767)),
    ("E25", 0): (0.156, 0.09, (0.076, 0.265, 0.718)),
    ("E80", 0): (0.171, 0.102, (0.081, 0.265, 0.463)),
    ("E80", 1): (0.171, 0.102, (0.082, 0.266, 0.747)),
    ("E90", 0): (0.17, 0.101, (0.14, 0.342, 0.557)),
    ("E90", 1): (0.17, 0.101, (0.14, 0.342, 0.557)),
    ("E95", 0): (0.16, 0.093, (0.082, 0.255, 0.719)),
    ("E95", 1): (0.16, 0.093, (0.082, 0.255, 0.719)),
    ("E100", 0): (0.171, 0.105, (0.055, 0.220, 0.393)),
    ("E100", 1): (0.171, 0.105, (0.07, 0.255, 0.736)),
    ("F90", 0): (0.176, 0.106, (0.235, 0.47, 0.702)),
    ("F90", 1): (0.152, 0.088, (0.235, 0.47, 0.702)),
    ("F100", 1): (0.153, 0.09, (0.136, 0.557, 0.764)),
    ("H90", 0): (0.163, 0.10, (0.269, 0.469, 0.678)),
    ("H90", 1): (0.176, 0.106, (0.269, 0.469, 0.678)),
    ("H100", 0): (0.153, 0.090, (0.317, 0.515, 0.71)),
}


class NewYearScene(SeasonalScene):
    folder = "cny"

    def shade_for_text(self, art: Image.Image) -> Image.Image:
        if self.max_rp == 94:
            opacity, extent = _PINK[self.asset[0]]
            return self._tint(
                art,
                opacity=opacity,
                extent=extent,
                feather=0.072,
                top_fade=0.40 if self.asset == "H90" else 0.223,
                foot_start=0.933,
            )
        opacity = 203 if self.daylight else 181
        if self.asset in _CLEAR:
            shaded = self._tint(
                art,
                opacity=opacity,
                extent=0.208,
                feather=0.070,
                top_fade=0.10,
                foot_start=0.933,
            )
            mask = Image.new("L", (2, art.height))
            mask.putdata(
                [
                    round(
                        255
                        * max(
                            0,
                            min(
                                1,
                                (y / art.height - lo) / 0.054,
                                (hi - y / art.height) / 0.054,
                            ),
                        )
                    )
                    for y in range(art.height)
                    for lo, hi in _CLEAR[self.asset]
                ]
            )
            return Image.composite(
                art, shaded, mask.resize(art.size, Image.Resampling.NEAREST)
            )
        extent = 0.214
        if self.orb:
            x, _, size = self.orb
            extent = min(
                extent, max(0.157, (min(x, 1672 - x) - size * 0.48) / 1672 - 0.005)
            )
        top = 0.32 if self.max_rp == 100 else 0.216
        if self.asset in ("B100", "D100", "H100", "B01"):
            top = 0.43
        return self._tint(
            art,
            opacity=opacity,
            extent=extent,
            feather=0.068,
            top_fade=top,
            foot_start=0.933,
        )

    def column_layout(
        self, side: int, row: int, height: int
    ) -> tuple[float, float, int]:
        span, x, rows = 0.176, 0.106, (0.217, 0.430, 0.643)
        if self.asset in ("D100", "H100", "B100"):
            rows = (0.317, 0.515, 0.71)
        elif self.max_rp != 94:
            if self.max_rp == 100:
                rows = (0.267, 0.475, 0.682)
            if self.orb:
                cx, _, size = self.orb
                if ((1672 - cx) if side else cx) - size * 0.5 < 370:
                    span, x = 0.156, 0.092
        span, x, rows = _COLUMNS.get((self.asset, side), (span, x, rows))
        if side == 0 and row == 2 and self.asset in ("B70", "E95"):
            # 推荐 BPM 较长，放宽底行以免另起整行。
            span, x = 0.176, 0.099 if self.asset == "B70" else 0.1
        return span, x, round(height * rows[row])


# 强调色、文字衬底、日间模式。多档共用的配色在此统一维护。
_NIGHT = ("#FFD198", "#1C1929", False)
_CANDY = ("#97391B", "#FFF3DC", True)
_FROST = ("#FFDAB0", "#221931", False)
_VIOLET = ("#FFDBAD", "#1E1435", False)
_SUNRISE = ("#9B2D23", "#FFF6E3", True)
_MORNING = ("#943229", "#FFF3E6", True)
_MARKET = ("#973227", "#FFF4DC", True)
_EVE = ("#FFCE89", "#281527", False)
_LION = ("#9A271A", "#FFF1DD", True)
_PLUM = ("#FFC7AC", "#331E31", False)
_SHEEP = ("#9B3545", "#FFF3EC", True)
_WEALTH = ("#FFDA84", "#0B2B29", False)
_BRONZE = ("#FFDA84", "#261919", False)
_STARS = ("#D1CEFF", "#121731", False)
_GALAXY = ("#F3CEFF", "#161535", False)
_LANTERN = ("#FFD392", "#241632", False)
_DRAGON = ("#FFD295", "#281430", False)

SCENES = {
    "A": (
        NewYearScene(0, "A00", "糖锅糊了", None, *_NIGHT),
        NewYearScene(24, "A01", "糖丝缠上了", None, *_NIGHT),
        NewYearScene(49, "A25", "麦芽糖回温", None, *_CANDY),
        NewYearScene(59, "A50", "第一颗糖瓜", (826, 724, 227), *_CANDY),
        NewYearScene(69, "A60", "糖衣刚刚好", (995, 655, 296), *_CANDY),
        NewYearScene(79, "A70", "月白糖霜", (709, 665, 286), *_FROST),
        NewYearScene(89, "A80", "金丝绕糖山", (649, 602, 296), *_CANDY),
        NewYearScene(94, "A90", "小年糖瓜甜", (619, 628, 282), *_CANDY),
        NewYearScene(99, "A95", "糖丝织月", (1008, 373, 304), *_VIOLET),
        NewYearScene(100, "A100", "糖龙飞过灶台", (1092, 523, 331), *_SUNRISE),
    ),
    "B": (
        NewYearScene(0, "B00", "年集散了", None, *_NIGHT),
        NewYearScene(24, "B01", "风车被吹跑了", None, *_MORNING),
        NewYearScene(49, "B25", "第一串糖葫芦", None, *_MARKET),
        NewYearScene(59, "B50", "小摊开张", (572, 441, 266), *_MARKET),
        NewYearScene(69, "B60", "橘香满铺", (1140, 361, 276), *_MARKET),
        NewYearScene(79, "B70", "银铃响过长街", (510, 418, 331), *_MARKET),
        NewYearScene(89, "B80", "风车转满街", (1174, 401, 289), *_MARKET),
        NewYearScene(94, "B90", "年货大街", (1186, 370, 295), *_MARKET),
        NewYearScene(99, "B95", "夜市开进云端", (652, 451, 299), *_VIOLET),
        NewYearScene(100, "B100", "云上大集", (590, 483, 319), *_SUNRISE),
    ),
    "C": (
        NewYearScene(0, "C00", "守岁睡着了", None, *_NIGHT),
        NewYearScene(24, "C01", "饺子露馅了", None, *_NIGHT),
        NewYearScene(49, "C25", "捏出小元宝", None, *_EVE),
        NewYearScene(59, "C50", "封好第一份祝福", (950, 692, 179), *_EVE),
        NewYearScene(69, "C60", "围炉分岁钱", (781, 655, 207), *_EVE),
        NewYearScene(79, "C70", "窗前等雪", (702, 553, 227), *_EVE),
        NewYearScene(89, "C80", "年夜饭开席", (565, 483, 217), *_EVE),
        NewYearScene(94, "C90", "除夕守岁夜", (654, 540, 220), *_EVE),
        NewYearScene(99, "C95", "紫焰寄家书", (1137, 441, 182), *_VIOLET),
        NewYearScene(100, "C100", "万家灯火迎新岁", (933, 508, 264), *_EVE),
    ),
    "D": (
        NewYearScene(0, "D00", "小狮打了个盹", None, *_NIGHT),
        NewYearScene(24, "D01", "红绸打了结", None, *_NIGHT),
        NewYearScene(49, "D25", "点睛前的练习", None, *_LION),
        NewYearScene(59, "D50", "醒狮睁眼", (1112, 538, 177), *_LION),
        NewYearScene(69, "D60", "锣鼓一响", (508, 383, 189), *_LION),
        NewYearScene(79, "D70", "银狮踏雪", (1164, 266, 209), *_LION),
        NewYearScene(89, "D80", "采青好彩头", (1217, 281, 217), *_LION),
        NewYearScene(94, "D90", "瑞狮贺新春", (590, 358, 197), *_LION),
        NewYearScene(99, "D95", "月下舞双狮", (1147, 279, 169), *_VIOLET),
        NewYearScene(100, "D100", "金狮跃上云霄", (642, 349, 194), *_SUNRISE),
    ),
    "E": (
        NewYearScene(0, "E00", "小羊躲哪儿了", None, *_PLUM),
        NewYearScene(24, "E01", "追不上小羊", None, *_MORNING),
        NewYearScene(49, "E25", "梅枝后的小客人", None, *_SHEEP),
        NewYearScene(59, "E50", "小羊认门", (687, 732, 209), *_SHEEP),
        NewYearScene(69, "E60", "铃铛响一声", (1097, 625, 266), *_SHEEP),
        NewYearScene(79, "E70", "雪里又来一只", (702, 722, 246), *_SHEEP),
        NewYearScene(89, "E80", "第三只来敲门", (970, 645, 259), *_SHEEP),
        NewYearScene(94, "E90", "三阳开泰", (715, 652, 233), *_SHEEP),
        NewYearScene(99, "E95", "踏上云朵桥", (791, 615, 339), *_VIOLET),
        NewYearScene(100, "E100", "三羊驮来春天", (891, 610, 339), *_SUNRISE),
    ),
    "F": (
        NewYearScene(0, "F00", "只剩一枚钱", None, *_NIGHT),
        NewYearScene(24, "F01", "铜钱溜走了", None, *_NIGHT),
        NewYearScene(49, "F25", "攒满小荷包", None, *_WEALTH),
        NewYearScene(59, "F50", "掌心第一锭", (876, 692, 212), *_WEALTH),
        NewYearScene(69, "F60", "小财神开张", (697, 602, 204), *_BRONZE),
        NewYearScene(79, "F70", "银泉捞金", (893, 545, 202), *_WEALTH),
        NewYearScene(89, "F80", "摇出一树金", (547, 570, 229), *_WEALTH),
        NewYearScene(94, "F90", "财神可可子", (1047, 499, 255), *_WEALTH),
        NewYearScene(99, "F95", "紫气聚宝盆", (518, 401, 209), *_VIOLET),
        NewYearScene(100, "F100", "金山开宝库", (669, 575, 281), *_WEALTH),
    ),
    "G": (
        NewYearScene(0, "G00", "风吹熄了灯", None, *_NIGHT),
        NewYearScene(24, "G01", "云里找星星", None, *_NIGHT),
        NewYearScene(49, "G25", "一盏未灭", None, *_STARS),
        NewYearScene(59, "G50", "一星入盘", (1047, 344, 217), *_STARS),
        NewYearScene(69, "G60", "北斗引路", (627, 495, 236), *_STARS),
        NewYearScene(79, "G70", "银汉照水", (1062, 503, 222), *_STARS),
        NewYearScene(89, "G80", "星河落满庭", (627, 443, 256), *_STARS),
        NewYearScene(94, "G90", "星灯祈愿", (617, 413, 242), *_STARS),
        NewYearScene(99, "G95", "紫微星门", (1045, 388, 241), *_VIOLET),
        NewYearScene(100, "G100", "银河应愿", (1020, 393, 246), *_GALAXY),
    ),
    "H": (
        NewYearScene(0, "H00", "错过灯会", None, *_NIGHT),
        NewYearScene(24, "H01", "流苏打结啦", None, *_NIGHT),
        NewYearScene(49, "H25", "扎一尾小金鱼", None, *_LANTERN),
        NewYearScene(59, "H50", "宫灯初亮", (699, 595, 229), *_LANTERN),
        NewYearScene(69, "H60", "挑灯过石桥", (1055, 540, 239), *_LANTERN),
        NewYearScene(79, "H70", "画舫追月", (622, 490, 246), *_LANTERN),
        NewYearScene(89, "H80", "鱼灯游古巷", (868, 622, 212), *_LANTERN),
        NewYearScene(94, "H90", "上元万灯会", (1121, 534, 258), *_LANTERN),
        NewYearScene(99, "H95", "紫夜双龙会", (629, 388, 232), *_VIOLET),
        NewYearScene(100, "H100", "万灯化龙", (513, 498, 281), *_DRAGON),
    ),
}


def scene_for_score(prefix: str, score: int) -> NewYearScene:
    if not 0 <= score <= 100:
        raise ValueError("RP 必须在 0 到 100 之间")
    return next(scene for scene in SCENES[prefix] if score <= scene.max_rp)
