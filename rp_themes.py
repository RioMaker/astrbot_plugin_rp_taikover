"""RP 主题目录与按北京时间生效的四季、节日、限时活动规则。"""

from __future__ import annotations

import json
import random
from collections.abc import Sequence
from datetime import datetime
from functools import lru_cache

from lunar_python import Solar

if __package__:
    from . import rp_festivals
    from .rp_core import CHINA_TZ
else:
    import rp_festivals
    from rp_core import CHINA_TZ

DEFAULT = "default"
COSMOS = "kekezi_cosmos"
WINTER_SNOW = "kekezi_winter"  # 保留已有全局配置和已保存的雪球安排。
WINTER_GINGERBREAD = "kekezi_winter_gingerbread"
WINTER_WHALE = "kekezi_winter_whale"
WINTER = (WINTER_SNOW, WINTER_GINGERBREAD, WINTER_WHALE)
SUMMER = "kekezi_summer"
SPRING_TRAIN = "kekezi_spring_train"
SPRING_GARDEN = "kekezi_spring_garden"
SPRING_RABBIT = "kekezi_spring_rabbit"
SPRING = (SPRING_TRAIN, SPRING_GARDEN, SPRING_RABBIT)
AUTUMN_MAPLE = "kekezi_autumn_maple"
AUTUMN_CHESTNUT = "kekezi_autumn_chestnut"
AUTUMN_MOON = "kekezi_autumn_moon"
AUTUMN = (AUTUMN_MAPLE, AUTUMN_CHESTNUT, AUTUMN_MOON)
SEASON_SHORTCUTS = {"春": SPRING, "秋": AUTUMN, "冬": WINTER}

RP_THEMES = {
    "默认": (DEFAULT, "默认主题"),
    "星": (COSMOS, "可可子宇宙"),
    "冬雪": (WINTER_SNOW, "冬季雪球"),
    "冬饼": (WINTER_GINGERBREAD, "姜饼工坊"),
    "冬鲸": (WINTER_WHALE, "极光鲸航"),
    "夏": (SUMMER, "可可子夏季花火大会"),
    "春车": (SPRING_TRAIN, "樱花号列车"),
    "春花": (SPRING_GARDEN, "秘密花园"),
    "春兔": (SPRING_RABBIT, "樱饼兔的成长日记"),
    "秋枫": (AUTUMN_MAPLE, "枫川放灯夜"),
    "秋栗": (AUTUMN_CHESTNUT, "栗鼠烘焙屋"),
    "秋月": (AUTUMN_MOON, "月见原的笛声"),
}
THEME_NAMES = dict(RP_THEMES.values())
CATALOG = {key: (code, name) for code, (key, name) in RP_THEMES.items()}
CATALOG.update({f.key: (f.code, f.name) for f in rp_festivals.FESTIVALS})
TERMS = {"spring": "立春", "summer": "立夏", "autumn": "立秋", "winter": "立冬"}


def manual_theme(code: str) -> str | None:
    """管理员预览常驻主题，不受排期限制。"""
    if code in SEASON_SHORTCUTS:
        return random.choice(SEASON_SHORTCUTS[code])
    return RP_THEMES[code][0] if code in RP_THEMES else None


def _public_codes(pool: list[str]) -> dict[str, tuple[str, ...]]:
    """清单和点选共用代号表，季节简称也只能抽到表内的主题。"""
    codes = {CATALOG[key][0]: (key,) for key in pool}
    for code, group in SEASON_SHORTCUTS.items():
        choices = tuple(key for key in pool if key in group)
        if choices:
            codes[code] = choices
    return codes


def public_theme(code: str, pool: list[str]) -> str | None:
    festival = rp_festivals.BY_CODE.get(code)
    choices = _public_codes(pool).get(festival.code if festival else code)
    if not choices:
        return None
    return choices[0] if len(choices) == 1 else random.choice(choices)


def example_command(pool: Sequence[str], defaults: Sequence[str]) -> str:
    """汇总图和文字备用清单都只示范一条当前能使用的指令。"""
    key = next((key for key in defaults if key in pool), pool[0])
    return f"/rp {CATALOG[key][0]}"


def theme_list(pool: list[str], defaults: list[str] | None = None) -> str:
    if not pool:
        return "当前没有可指定的主题。直接发送 /rp 查看今日 RP。"
    defaults = defaults or []
    lines = [f"【当前可用主题 · {len(pool)} 套】"]
    for code, choices in _public_codes(pool).items():
        if code in SEASON_SHORTCUTS:
            label = (
                f"{code}季随机（{len(choices)} 套）"
                if len(choices) > 1
                else f"同「{CATALOG[choices[0]][0]}」"
            )
        else:
            label = CATALOG[choices[0]][1]
            if choices[0] in defaults:
                label += "（默认）" if len(defaults) == 1 else "（默认候选）"
        lines.append(f"{code}　{label}")
    lines.append(f"示例：{example_command(pool, defaults)}")
    return "\n".join(lines)


def default_plan() -> dict:
    return {
        "seasons": {
            "spring": list(SPRING),
            "summer": [SUMMER],
            "autumn": list(AUTUMN),
            "winter": list(WINTER),
        },
        "events": [],
        "festivals": list(rp_festivals.BY_KEY),
        "public_themes": list(CATALOG),
    }


@lru_cache(maxsize=16)
def season_starts(year: int) -> dict[str, datetime]:
    """节气表中的交节时刻已是北京时间。以年中取表，避免取到相邻年的节点。"""
    table = Solar.fromYmd(year, 6, 1).getLunar().getJieQiTable()
    return {
        season: datetime.fromisoformat(table[name].toYmdHms()).replace(tzinfo=CHINA_TZ)
        for season, name in TERMS.items()
    }


def season_at(when: datetime) -> str:
    local = when.astimezone(CHINA_TZ)
    season = "winter"
    for key, start in season_starts(local.year).items():
        if local < start:
            break
        season = key
    return season


def _pool(themes: object, catalog: dict = THEME_NAMES) -> list[str]:
    if not isinstance(themes, list) or any(
        not isinstance(key, str) or key not in catalog for key in themes
    ):
        raise ValueError("主题列表包含未上架的主题，请重新选择。")
    # 即使重复提交同一个主题，也不能增加它的随机权重。
    return list(dict.fromkeys(themes))


def _minute(value: object, yearly: bool) -> str:
    if not isinstance(value, str):
        raise TypeError("请填写活动的起止时间。")
    full = "2000-" + value if yearly else value
    try:
        stamp = datetime.fromisoformat(full)
    except ValueError:
        raise ValueError("请检查活动日期与时间。") from None
    if stamp.tzinfo or stamp.isoformat(timespec="minutes") != full:
        raise ValueError("请输入精确到分钟的北京时间。")
    return value


def validate_plan(data: object) -> dict:
    if not isinstance(data, dict):
        raise TypeError("未收到主题安排。")
    seasons, events = data.get("seasons"), data.get("events")
    if not isinstance(seasons, dict) or seasons.keys() != TERMS.keys():
        raise ValueError("四季主题设置不完整。")
    if not isinstance(events, list):
        raise TypeError("活动列表格式错误。")
    # 旧版缺项时沿用原排期。显式清空返回表时不开放任何手动代号。
    clean = {
        "seasons": {k: _pool(seasons[k]) for k in TERMS},
        "events": [],
        "festivals": _pool(
            data.get("festivals", list(rp_festivals.BY_KEY)), rp_festivals.BY_KEY
        ),
        "public_themes": _pool(data.get("public_themes", list(CATALOG)), CATALOG),
    }
    for rule in events:
        if not isinstance(rule, dict) or type(rule.get("enabled")) is not bool:
            raise ValueError("活动缺少启用状态。")
        name, repeat = rule.get("name"), rule.get("repeat")
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 50:
            raise ValueError("活动名称需为 1 至 50 个字。")
        if repeat not in ("once", "yearly"):
            raise ValueError("请选择仅本次或每年重复。")
        yearly = repeat == "yearly"
        start, end = (_minute(rule.get(field), yearly) for field in ("start", "end"))
        # 年度规则允许 12 月到次年 1 月。同月同日倒序会意外覆盖几乎全年。
        if end < start and (not yearly or start[:5] == end[:5]):
            raise ValueError("结束时间不能早于开始时间。")
        themes = _pool(rule.get("themes"))
        if not themes:
            raise ValueError("每个活动至少需要一个主题。")
        clean["events"].append(
            {
                "name": name.strip(),
                "enabled": rule["enabled"],
                "repeat": repeat,
                "start": start,
                "end": end,
                "themes": themes,
            }
        )
    return clean


def read_plan(config) -> dict:
    raw = config.get("THEME_SCHEDULE", "")
    if raw == "":
        return default_plan()
    if not isinstance(raw, str):
        raise TypeError("主题安排应为 JSON 字符串。")
    return validate_plan(json.loads(raw))


def _active(rule: dict, minute: str) -> bool:
    """规范化的 ISO 分钟可直接按字典序比较，首尾分钟均生效。"""
    if not rule["enabled"]:
        return False
    start, end = rule["start"], rule["end"]
    if rule["repeat"] == "yearly":
        minute = minute[5:]
        if start > end:
            return minute >= start or minute <= end
    return start <= minute <= end


def resolve(
    plan: dict,
    enabled: bool,
    fallback: str,
    when: datetime,
    *,
    festival_enabled: bool = True,
) -> dict:
    """同一时刻分别计算默认出图和允许普通用户点选的全部主题。"""
    local = when.astimezone(CHINA_TZ)
    season = season_at(local)
    minute = local.strftime("%Y-%m-%dT%H:%M")
    festival = (
        rp_festivals.on_date(local.date(), plan["festivals"])
        if festival_enabled
        else None
    )
    active = [
        i for i, rule in enumerate(plan["events"]) if enabled and _active(rule, minute)
    ]

    # 优先级只决定不指定代号时的出图。关闭手动代号不会取消排期。
    event = active[0] if active else None
    if event is not None:
        source, pool = "event", plan["events"][event]["themes"]
    elif festival:
        source, pool = "festival", [festival]
    elif enabled and plan["seasons"][season]:
        source, pool = "season", plan["seasons"][season]
    else:
        source, pool = "global", [fallback]

    # 只限制有明确起止时间的活动主题和节日限定。重叠活动都可点选。
    available = set(THEME_NAMES)
    for rule in plan["events"]:
        available.difference_update(rule["themes"])
    for i in active:
        available.update(plan["events"][i]["themes"])
    if festival:
        available.add(festival)
    return {
        "season": season,
        "source": source,
        "themes": pool,
        "public_themes": [key for key in plan["public_themes"] if key in available],
        "event": event,
        "when": local.strftime("%Y-%m-%dT%H:%M:%S"),
    }


def festival_mode(config) -> bool:
    return config.get("FESTIVAL_MODE", True) is True


def current_selection(config, fallback: str) -> dict:
    try:
        plan = read_plan(config)
    except (ValueError, TypeError, RecursionError):
        # 配置损坏时保留自动出图，关闭手动代号，等待管理员修复。
        return {"themes": [fallback], "public_themes": []}
    return resolve(
        plan,
        config.get("SEASON_MODE") is True,
        fallback,
        datetime.now(CHINA_TZ),
        festival_enabled=festival_mode(config),
    )


def current_pool(config, fallback: str, *, public_only: bool = False) -> list[str]:
    selection = current_selection(config, fallback)
    return selection["public_themes" if public_only else "themes"]


def draw_theme(config, fallback: str) -> str:
    pool = current_pool(config, fallback)
    return pool[0] if len(pool) == 1 else random.choice(pool)
