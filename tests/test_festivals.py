"""节日与常驻主题隔离。只按农历日期和北京时间开放对应场景。"""

import json
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest.mock import Mock

import pytest
from lunar_python import Lunar
from PIL import Image

import rp_festivals as festivals
import rp_newyear
import rp_themes as themes
from rp_core import CHINA_TZ, ContentStore, RankCatalog, select_content_path
from rp_renderer_effects import RpImageRenderer

ROOT = Path(__file__).resolve().parents[1]
SHEEP = festivals.BY_CODE["开泰"].key


def local(stamp):
    return datetime.fromisoformat(stamp).replace(tzinfo=CHINA_TZ)


def test_seasonal_calendar_and_lunar_new_year_boundary():
    schedule = festivals.schedule(2027)
    assert schedule.zodiac == "羊"
    expected = {
        "小年": ("01-30", "01-31"),
        "年货": ("02-03", "02-04"),
        "除夕": ("02-05",),
        "醒狮": ("02-06",),
        "开泰": ("02-09",),
        "财神": ("02-10",),
        "星灯": ("02-13",),
        "元宵": ("02-20",),
    }
    assert len(festivals.BY_KEY) == len(expected)
    for code, days in expected.items():
        key = festivals.BY_CODE[code].key
        assert schedule.dates[key] == tuple(
            date.fromisoformat("2027-" + day) for day in days
        )
    assert festivals.upcoming_year(date(2027, 2, 20)) == 2027
    assert festivals.upcoming_year(date(2027, 2, 21)) == 2028
    assert festivals.upcoming_year(date(2026, 12, 31)) == 2027


@pytest.mark.parametrize("year", [1900, 2024, 2026, 2027, 2028, 2039, 2051, 2100])
def test_eve_after_both_lunar_month_lengths_and_sheep_gate(year):
    table = festivals.schedule(year)
    spring = date.fromisoformat(Lunar.fromYmd(year, 1, 1).getSolar().toYmd())
    assert table.dates[festivals.BY_CODE["除夕"].key] == (spring - timedelta(days=1),)
    assert table.dates[SHEEP] == (
        (spring + timedelta(days=3),) if (year - 2027) % 12 == 0 else ()
    )
    days = [d for dates in table.dates.values() for d in dates]
    assert len(set(days)) == len(days) == (10 if table.zodiac == "羊" else 9)
    plan = themes.default_plan()
    for offset in range(-10, 16):
        d = spring + timedelta(days=offset)
        match = festivals.on_date(d, plan["festivals"])
        assert bool(match) == (d in days)
        if match:
            assert d in table.dates[match]


@pytest.mark.parametrize(
    "stamp, code",
    [
        ("2027-02-08T15:59:59", None),
        ("2027-02-08T16:00:00", "开泰"),
        ("2027-02-09T15:59:59", "开泰"),
        ("2027-02-09T16:00:00", "财神"),
        ("2028-01-29T04:00:00", None),
        ("2039-01-27T04:00:00", "开泰"),
    ],
)
def test_whole_beijing_day_without_seasons(stamp, code):
    when = datetime.fromisoformat(stamp + "+00:00")
    picked = themes.resolve(themes.default_plan(), False, themes.COSMOS, when)
    assert picked["themes"] == [festivals.BY_CODE[code].key if code else themes.COSMOS]
    assert picked["source"] == ("festival" if code else "global")


def test_spring_term_and_overlapping_event_priority():
    start = themes.season_starts(2027)["spring"]
    plan = themes.default_plan()
    before = start - timedelta(seconds=1)
    for when, pool in [(before, list(themes.WINTER)), (start, list(themes.SPRING))]:
        assert themes.resolve(plan, True, themes.DEFAULT, when)["themes"] == [
            festivals.BY_CODE["年货"].key
        ]
        assert (
            themes.resolve(plan, True, themes.DEFAULT, when, festival_enabled=False)[
                "themes"
            ]
            == pool
        )
    plan["events"] = [
        {
            "enabled": True,
            "name": "线下赛",
            "repeat": "once",
            "start": "2027-02-09T12:00",
            "end": "2027-02-09T12:30",
            "themes": [themes.COSMOS],
        }
    ]
    plan = themes.validate_plan(plan)
    when = local("2027-02-09T12:30:59")
    result = themes.resolve(plan, True, themes.DEFAULT, when)
    assert result["event"] == 0 and result["themes"] == [themes.COSMOS]
    assert themes.resolve(plan, False, themes.DEFAULT, when)["themes"] == [SHEEP]
    when += timedelta(seconds=1)
    assert themes.resolve(plan, True, themes.DEFAULT, when)["themes"] == [SHEEP]
    plan["festivals"].remove(SHEEP)
    assert themes.resolve(plan, True, themes.DEFAULT, when)["themes"] == list(
        themes.SPRING
    )
    plan["seasons"]["spring"] = []
    assert themes.resolve(plan, True, themes.DEFAULT, when)["themes"] == [
        themes.DEFAULT
    ]


def test_old_plan_preserves_selections_and_explicit_empty_list():
    plan = themes.default_plan()
    plan["seasons"]["spring"] = []
    plan.pop("festivals")
    upgraded = themes.read_plan({"THEME_SCHEDULE": json.dumps(plan)})
    assert upgraded == {**plan, "festivals": list(festivals.BY_KEY)}
    assert themes.validate_plan({**plan, "festivals": []})["festivals"] == []
    assert themes.validate_plan({**plan, "festivals": [SHEEP, SHEEP]})["festivals"] == [
        SHEEP
    ]
    assert not themes.festival_mode({"FESTIVAL_MODE": False})
    assert not themes.current_pool(
        {"THEME_SCHEDULE": "!"}, themes.DEFAULT, public_only=True
    )


@pytest.mark.parametrize(
    "value", [None, False, "开泰", [[]], [themes.DEFAULT], ["unknown"]]
)
def test_only_festival_keys_are_accepted(value):
    with pytest.raises(ValueError):
        themes.validate_plan({**themes.default_plan(), "festivals": value})


def test_no_season_event_or_global_setting_can_bypass_dates():
    plan = themes.default_plan()
    plan["seasons"]["spring"] = [SHEEP]
    with pytest.raises(ValueError):
        themes.validate_plan(plan)
    plan = themes.default_plan()
    plan["events"] = [
        {
            "enabled": True,
            "name": "越界",
            "repeat": "yearly",
            "start": "01-01T00:00",
            "end": "12-31T23:59",
            "themes": [SHEEP],
        }
    ]
    with pytest.raises(ValueError):
        themes.validate_plan(plan)
    assert not set(themes.THEME_NAMES).intersection(festivals.BY_KEY)
    assert themes.manual_theme("开泰") is None


@pytest.mark.parametrize("f", festivals.FESTIVALS, ids=lambda f: f.asset)
def test_ten_tiers_calendar_art_and_actual_image(f, tmp_path, monkeypatch):
    resource = ROOT / "resource"
    with Image.open(ROOT / "pages/themes/art" / (f.key + ".jpg")) as thumb:
        assert thumb.width == 600
        thumb.verify()
    scenes = rp_newyear.SCENES[f.asset]
    assert [s.max_rp for s in scenes] == [0, 24, 49, 59, 69, 79, 89, 94, 99, 100]
    for s in scenes:
        with Image.open(resource / "background" / "cny" / (s.asset + ".jpg")) as im:
            assert im.size == (1672, 941)
            im.verify()
    for n in range(101):
        scene = rp_newyear.scene_for_score(f.asset, n)
        assert scene.asset.startswith(f.asset)
        assert (scene.badge(960, 540) is None) == (n < 50)
    catalog = RankCatalog.from_file(resource / "ranks.json")
    renderer = RpImageRenderer(resource, catalog, {"GLOBAL_THEME": f.key})
    assert renderer.global_theme == themes.DEFAULT
    config = {"SEASON_MODE": False, "FESTIVAL_MODE": True}
    renderer._config = config
    dates = festivals.schedule(2027).dates[f.key]
    now = Mock(wraps=datetime)
    now.now.return_value = local(dates[0].isoformat())
    monkeypatch.setattr(themes, "datetime", now)
    record = ContentStore.from_file(select_content_path(resource)).make_fortune(93)
    record.update(date=dates[0].isoformat(), user_name="小咚", rp_id="fenya")
    monkeypatch.setattr(
        renderer,
        "_render_default",
        Mock(side_effect=AssertionError("unexpected fallback")),
    )
    auto = renderer.render_rp_image(record, tmp_path / "auto.png")
    manual = renderer.render_rp_image(record, tmp_path / "manual.png", theme=f.key)
    assert auto.read_bytes() == manual.read_bytes()
    config["FESTIVAL_MODE"] = False
    assert themes.current_pool(config, themes.COSMOS) == [themes.COSMOS]
