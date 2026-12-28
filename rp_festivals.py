"""新春限定。日期计算、管理页、聊天日历和实际选图共用同一份排期。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from functools import lru_cache

from lunar_python import Lunar


@dataclass(frozen=True)
class Festival:
    key: str
    asset: str
    code: str
    name: str
    lunar: str
    custom: str
    # 正月初一为 1，除夕为 0。腊月习俗按上一个农历年的实际月长换算。
    day: int
    month: int = 1
    duration: int = 1
    zodiac: str = ""

    @property
    def period(self) -> str:
        return f"{self.zodiac}年{self.lunar}" if self.zodiac else self.lunar


FESTIVALS = (
    Festival(
        "kekezi_cny_candy",
        "A",
        "小年",
        "小年糖瓜甜",
        "腊月廿三、廿四",
        "祭灶、吃糖瓜",
        23,
        month=12,
        duration=2,
    ),
    Festival(
        "kekezi_cny_market",
        "B",
        "年货",
        "年货大街",
        "腊月廿七、廿八",
        "赶年集、办年货",
        27,
        month=12,
        duration=2,
    ),
    Festival("kekezi_cny_eve", "C", "除夕", "除夕守岁夜", "除夕", "吃年夜饭、守岁", 0),
    Festival("kekezi_cny_lion", "D", "醒狮", "瑞狮贺新春", "正月初一", "拜年、舞狮", 1),
    Festival(
        "kekezi_cny_sheep",
        "E",
        "开泰",
        "三阳开泰",
        "正月初四",
        "迎神、贺羊年",
        4,
        zodiac="羊",
    ),
    Festival(
        "kekezi_cny_wealth", "F", "财神", "财神可可子", "正月初五", "破五、迎财神", 5
    ),
    Festival(
        "kekezi_cny_stars", "G", "星灯", "星灯祈愿", "正月初八", "顺星、点灯祈福", 8
    ),
    Festival(
        "kekezi_cny_lantern",
        "H",
        "元宵",
        "上元万灯会",
        "正月十五",
        "赏花灯、猜灯谜",
        15,
    ),
)
BY_KEY = {f.key: f for f in FESTIVALS}
BY_CODE = {alias: f for f in FESTIVALS for alias in (f.code, f.name)}


@dataclass(frozen=True)
class Schedule:
    year: int
    zodiac: str
    dates: dict[str, tuple[date, ...]]


@lru_cache(maxsize=32)
def schedule(year: int) -> Schedule:
    """按春节所在年份排期。生肖以农历正月初一换年，闰月不重复触发。"""
    spring = Lunar.fromYmd(year, 1, 1)
    first = date.fromisoformat(spring.getSolar().toYmd())
    zodiac = spring.getYearShengXiao()
    dates = {}
    for f in FESTIVALS:
        if f.zodiac and f.zodiac != zodiac:
            dates[f.key] = ()
            continue
        if f.month == 12:
            lunar = Lunar.fromYmd(year - 1, 12, f.day)
            start = date.fromisoformat(lunar.getSolar().toYmd())
        else:
            start = first + timedelta(days=f.day - 1)
        dates[f.key] = tuple(start + timedelta(days=i) for i in range(f.duration))
    return Schedule(year, zodiac, dates)


def upcoming_year(day: date) -> int:
    """元宵过后，日历默认展示下一次春节。"""
    return day.year + int(day > schedule(day.year).dates["kekezi_cny_lantern"][0])


def on_date(day: date, selected: list[str]) -> str | None:
    if day.month > 3 or not selected:
        return None
    dates = schedule(day.year).dates
    return next((key for key in selected if day in dates[key]), None)
