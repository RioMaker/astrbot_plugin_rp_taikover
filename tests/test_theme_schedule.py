import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock

import pytest
from PIL import Image

import rp_autumn
import rp_spring
import rp_themes as themes
from rp_core import CHINA_TZ, RankCatalog
from rp_renderer_effects import RpImageRenderer

ROOT = Path(__file__).resolve().parents[1]


def at(stamp):
    return datetime.fromisoformat(stamp).replace(tzinfo=CHINA_TZ)


def event(start="12-25T00:00", end="12-25T23:59", **extra):
    return {
        "name": "圣诞节",
        "start": start,
        "end": end,
        "repeat": "yearly",
        "enabled": True,
        "themes": [themes.COSMOS],
        **extra,
    }


@pytest.mark.parametrize("year", [2025, 2026, 2027, 2028, 2032])
def test_solar_term_transitions_are_exact_instants_in_china(year):
    starts = themes.season_starts(year)
    previous = "winter"
    for (season, moment), month in zip(starts.items(), [2, 5, 8, 11], strict=True):
        assert (moment.year, moment.month, moment.tzinfo) == (year, month, CHINA_TZ)
        assert themes.season_at(moment - timedelta(seconds=1)) == previous
        assert (
            themes.season_at(moment.astimezone(timezone(timedelta(hours=-7)))) == season
        )
        previous = season
    assert themes.season_at(at(f"{year}-01-01")) == "winter"
    assert themes.season_at(at(f"{year}-12-31")) == "winter"


def test_default_pools_and_global_fallback():
    plan = themes.default_plan()
    assert themes.season_starts(2026)["spring"] == at("2026-02-04T04:02:08")
    for month, pool in [
        (3, list(themes.SPRING)),
        (6, [themes.SUMMER]),
        (9, list(themes.AUTUMN)),
        (12, list(themes.WINTER)),
    ]:
        now = at(f"2026-{month:02d}-15")
        assert themes.resolve(plan, True, themes.COSMOS, now)["themes"] == pool
        assert themes.resolve(plan, False, themes.COSMOS, now)["themes"] == [
            themes.COSMOS
        ]
    plan["seasons"]["winter"].clear()
    assert (
        themes.resolve(plan, True, themes.DEFAULT, at("2026-01-15"))["source"]
        == "global"
    )
    assert themes.read_plan({})["seasons"]["winter"] == list(themes.WINTER)


def test_public_selection_upgrade_empty_and_invalid_schedule():
    old = themes.default_plan()
    old.pop("public_themes")
    old["seasons"]["winter"] = [themes.WINTER_WHALE]
    config = {"THEME_SCHEDULE": json.dumps(old), "FESTIVAL_MODE": False}
    plan = themes.read_plan(config)
    assert plan["public_themes"] == list(themes.CATALOG)
    assert plan["seasons"] == old["seasons"]
    assert themes.current_pool(config, themes.COSMOS, public_only=True) == list(
        themes.THEME_NAMES
    )
    assert themes.current_pool(config, themes.COSMOS) == [themes.COSMOS]
    for raw in (json.dumps({**old, "public_themes": []}), "not json"):
        config["THEME_SCHEDULE"] = raw
        assert themes.current_pool(config, themes.COSMOS, public_only=True) == []
        assert themes.draw_theme(config, themes.COSMOS) == themes.COSMOS
    assert themes.public_theme("星", []) is None
    assert themes.public_theme("春", []) is None
    assert "没有可指定" in themes.theme_list([])
    assert "示例" not in themes.theme_list([])


@pytest.mark.parametrize("value", [None, False, "星", ["no-such-theme"], [1], [[]]])
def test_bad_public_selection_is_rejected(value):
    with pytest.raises(ValueError):
        themes.validate_plan({**themes.default_plan(), "public_themes": value})


def test_season_transition_changes_default_without_hiding_public_choices(monkeypatch):
    plan = themes.default_plan()
    allowed = [themes.WINTER_GINGERBREAD, themes.WINTER_WHALE]
    plan["public_themes"] = [*allowed, allowed[0], themes.AUTUMN_MOON]
    plan = themes.validate_plan(plan)
    assert plan["public_themes"] == [*allowed, themes.AUTUMN_MOON]
    start = themes.season_starts(2027)["winter"]
    before = themes.resolve(plan, True, themes.DEFAULT, start - timedelta(seconds=1))
    active = themes.resolve(plan, True, themes.DEFAULT, start)
    assert before["themes"] == list(themes.AUTUMN)
    assert active["themes"] == list(themes.WINTER)
    assert before["public_themes"] == active["public_themes"] == plan["public_themes"]
    choose = Mock(return_value=allowed[1])
    monkeypatch.setattr(themes.random, "choice", choose)
    listing = themes.theme_list(active["public_themes"], active["themes"])
    assert "冬饼　姜饼工坊" in listing and "冬鲸　极光鲸航" in listing
    assert "冬季随机（2 套）" in listing and listing.count("/rp") == 1
    assert "冬雪" not in listing and "秋月" in listing
    assert listing.count("（默认候选）") == 2
    assert themes.public_theme("秋", active["public_themes"]) == themes.AUTUMN_MOON
    for code in ("春", "默认", "冬雪"):
        assert themes.public_theme(code, active["public_themes"]) is None
    choose.assert_not_called()
    assert themes.public_theme("冬", active["public_themes"]) == allowed[1]
    choose.assert_called_once_with(tuple(allowed))


def test_overlapping_events_and_festival_share_listing_but_only_first_event_wins():
    plan = themes.default_plan()
    sheep = "kekezi_cny_sheep"
    plan["public_themes"] = [themes.COSMOS, sheep, themes.SPRING_TRAIN, themes.SUMMER]
    period = ("02-09T09:30", "02-09T09:35")
    plan["events"] = [
        event(*period, themes=[themes.SUMMER]),
        event(*period, themes=[themes.SUMMER, themes.COSMOS]),
    ]

    def pick(stamp):
        return themes.resolve(plan, True, themes.DEFAULT, at("2027-02-09T" + stamp))

    before = pick("09:29:59")
    assert before["themes"] == [sheep]
    assert before["public_themes"] == [sheep, themes.SPRING_TRAIN]
    active = pick("09:30:00")
    assert active["source"] == "event" and active["event"] == 0
    assert active["themes"] == [themes.SUMMER]
    assert active["public_themes"] == plan["public_themes"]
    for code, key in zip(
        ("星", "开泰", "春车", "夏"), plan["public_themes"], strict=True
    ):
        assert themes.public_theme(code, active["public_themes"]) == key
    assert themes.public_theme("三阳开泰", active["public_themes"]) == sheep
    assert pick("09:35:59")["themes"] == [themes.SUMMER]
    after = pick("09:36:00")
    assert (
        after["themes"] == [sheep] and after["public_themes"] == before["public_themes"]
    )

    # 关闭手动点选不取消自动排期，节日、活动都能覆盖当季主题。
    plan["public_themes"] = [themes.SPRING_TRAIN]
    assert pick("09:31:00")["themes"] == [themes.SUMMER]
    assert pick("09:36:00")["themes"] == [sheep]
    assert pick("09:31:00")["public_themes"] == [themes.SPRING_TRAIN]
    plan["festivals"].remove(sheep)
    assert pick("09:36:00")["themes"] == list(themes.SPRING)
    plan["events"][0]["enabled"] = False
    assert pick("09:31:00")["event"] == 1


def test_event_priority_inclusive_minutes_and_one_time_expiry():
    plan = themes.default_plan()
    contest = event(
        "2027-12-24T09:30",
        "2027-12-25T19:30",
        repeat="once",
        themes=[themes.SUMMER, themes.DEFAULT],
    )
    plan["events"] = [contest, event()]
    plan = themes.validate_plan(plan)

    def pick(stamp, enabled=True):
        return themes.resolve(plan, enabled, themes.SPRING_GARDEN, at(stamp))["themes"]

    assert pick("2027-12-24T09:29:59") == list(themes.WINTER)
    assert pick("2027-12-24T09:30") == contest["themes"]
    assert pick("2027-12-25T19:30:59") == contest["themes"]
    assert pick("2027-12-25T19:31") == [themes.COSMOS]
    assert pick("2027-12-25T12:00", False) == [themes.SPRING_GARDEN]
    assert pick("2028-12-24T12:00") == list(themes.WINTER)
    assert pick("2028-12-25T12:00") == [themes.COSMOS]
    plan["events"][0]["enabled"] = False
    assert pick("2027-12-25T12:00") == [themes.COSMOS]


@pytest.mark.parametrize(
    "stamp,active",
    [
        ("2026-12-30T23:59", False),
        ("2026-12-31T23:59", True),
        ("2027-01-01T00:00", True),
        ("2027-01-02T02:00:59", True),
        ("2027-01-02T02:01", False),
        ("2027-07-06T12:00", False),
        ("2027-12-31T23:59", True),
        ("2028-02-29T12:00", True),
        ("2029-02-28T12:00", False),
        ("2029-03-01T12:00", False),
    ],
)
def test_yearly_cross_year_and_leap_day(stamp, active):
    plan = themes.default_plan()
    plan["events"] = [
        event("12-31T12:00", "01-02T02:00"),
        event("02-29T00:00", "02-29T23:59"),
    ]
    result = themes.resolve(themes.validate_plan(plan), True, themes.DEFAULT, at(stamp))
    assert (result["source"] == "event") == active


@pytest.mark.parametrize(
    "patch",
    [
        {"themes": []},
        {"themes": ["unknown"]},
        {"themes": [["default"]]},
        {"name": "  "},
        {"repeat": "monthly"},
        {"enabled": 1},
        {"start": "02-30T00:00"},
        {"end": "12-25T24:00"},
        {"end": "12-25T13:90"},
        {"end": "12-25T00:00:00"},
        {"start": "12-25T19:00", "end": "12-25T18:00"},
        {"repeat": "once", "start": "2028-01-01T12:00", "end": "2027-12-31T12:00"},
        {"repeat": "once", "start": "2027-02-29T00:00", "end": "2028-02-29T23:59"},
    ],
)
def test_invalid_event_is_rejected(patch):
    plan = themes.default_plan()
    plan["events"] = [event(**patch)]
    with pytest.raises(ValueError):
        themes.validate_plan(plan)


def test_renderer_picks_again_per_request_and_manual_choice_wins(monkeypatch):
    resource = ROOT / "resource"
    plan = themes.default_plan()
    pair = [themes.SPRING_RABBIT, themes.SPRING_GARDEN]
    plan["seasons"] = {k: [*pair, pair[0]] for k in themes.TERMS}
    config = {
        "GLOBAL_THEME": themes.COSMOS,
        "SEASON_MODE": True,
        "FESTIVAL_MODE": False,
        "THEME_SCHEDULE": json.dumps(plan),
    }
    renderer = RpImageRenderer(
        resource, RankCatalog.from_file(resource / "ranks.json"), config
    )
    choose = Mock(side_effect=pair)
    monkeypatch.setattr(themes.random, "choice", choose)
    monkeypatch.setattr(
        renderer,
        "THEME_RENDERERS",
        {k: Mock(return_value=k) for k in themes.THEME_NAMES},
    )
    monkeypatch.setattr(renderer, "_save", lambda canvas, _: canvas)
    record = {"date": "2026-03-28", "luck_value": 80}
    assert renderer.render_rp_image(record) == pair[0]
    assert renderer.render_rp_image(record, theme=themes.SUMMER) == themes.SUMMER
    assert renderer.render_rp_image(record) == pair[1]
    assert choose.call_count == 2 and choose.call_args.args == (pair,)
    assert record == {"date": "2026-03-28", "luck_value": 80}
    config["THEME_SCHEDULE"] = "malformed"
    assert renderer.render_rp_image(record) == themes.COSMOS
    config["SEASON_MODE"] = False
    assert renderer.render_rp_image(record) == themes.COSMOS


@pytest.mark.parametrize(
    "season, scenes",
    [
        (rp_spring, rp_spring.TRAIN),
        (rp_spring, rp_spring.GARDEN),
        (rp_spring, rp_spring.RABBIT),
        (rp_autumn, rp_autumn.MAPLE),
        (rp_autumn, rp_autumn.CHESTNUT),
        (rp_autumn, rp_autumn.MOON),
    ],
)
def test_seasonal_files_and_grade_boundaries(season, scenes):
    assert [s.max_rp for s in scenes] == [0, 24, 49, 59, 69, 79, 89, 94, 99, 100]
    for scene in scenes:
        with Image.open(
            ROOT / "resource/background" / scene.folder / (scene.asset + ".jpg")
        ) as img:
            assert img.size == (1672, 941)
            img.verify()
    for score in range(101):
        scene = season.scene_for_score(scenes, score)
        assert (scene.orb is None) == (score < 50)
        assert scene.asset[0] == scenes[0].asset[0]


def test_catalog_and_page_assets_match_settings():
    schema = json.loads((ROOT / "_conf_schema.json").read_text())
    assert schema["SEASON_MODE"]["default"] is False
    assert schema["THEME_SCHEDULE"]["invisible"]
    assert list(themes.THEME_NAMES.items()) == list(
        zip(
            schema["GLOBAL_THEME"]["options"],
            schema["GLOBAL_THEME"]["labels"],
            strict=True,
        )
    )
    for key in themes.THEME_NAMES:
        assert (ROOT / f"pages/themes/art/{key}.jpg").is_file()
    assert [
        p.relative_to(ROOT).as_posix() for p in (ROOT / "pages").glob("*/index.html")
    ] == ["pages/themes/index.html"]


def test_autumn_schedule_defaults_and_explicit_old_selections():
    start = themes.season_starts(2027)["autumn"]
    end = themes.season_starts(2027)["winter"]
    plan = themes.read_plan({"THEME_SCHEDULE": ""})

    def pick(when):
        return themes.resolve(plan, True, themes.COSMOS, when)["themes"]

    assert pick(start - timedelta(seconds=1)) == [themes.SUMMER]
    assert pick(start) == list(themes.AUTUMN)
    assert pick(end - timedelta(seconds=1)) == list(themes.AUTUMN)
    assert pick(end) == list(themes.WINTER)
    # 旧版已经保存的空列表和手工选择，不能因为更新而被覆盖。
    for saved in ([], [themes.SUMMER, themes.SPRING_RABBIT]):
        plan["seasons"]["autumn"] = saved
        plan["events"] = [
            event("10-01T00:00", "10-03T23:59", themes=[themes.AUTUMN_MOON])
        ]
        plan = themes.read_plan({"THEME_SCHEDULE": json.dumps(plan)})
        assert pick(start) == (saved or [themes.COSMOS])
        assert pick(at("2027-10-02T12:30")) == [themes.AUTUMN_MOON]


def test_winter_schedule_preserves_old_selections_and_activities():
    start = themes.season_starts(2026)["winter"]
    end = themes.season_starts(2027)["spring"]
    plan = themes.read_plan({})
    assert themes.resolve(plan, True, themes.DEFAULT, start)["themes"] == list(
        themes.WINTER
    )
    assert themes.resolve(
        plan, True, themes.DEFAULT, end - timedelta(seconds=1), festival_enabled=False
    )["themes"] == list(themes.WINTER)
    for saved in ([], ["kekezi_winter"], [themes.WINTER_WHALE, themes.SUMMER]):
        plan["seasons"]["winter"] = saved
        plan["events"] = [event(themes=[themes.WINTER_GINGERBREAD])]
        plan = themes.read_plan({"THEME_SCHEDULE": json.dumps(plan)})
        assert themes.resolve(plan, True, themes.COSMOS, start)["themes"] == (
            saved or [themes.COSMOS]
        )
        assert themes.resolve(plan, True, themes.COSMOS, at("2026-12-25T12:00"))[
            "themes"
        ] == [themes.WINTER_GINGERBREAD]


@pytest.mark.parametrize(
    "season, codes, pool",
    [
        ("秋", ("秋枫", "秋栗", "秋月"), themes.AUTUMN),
        ("冬", ("冬雪", "冬饼", "冬鲸"), themes.WINTER),
    ],
)
def test_random_shortcut_is_independent_of_scheduled_pool(
    monkeypatch, season, codes, pool
):
    choose = Mock(side_effect=pool)
    monkeypatch.setattr(themes.random, "choice", choose)
    assert [themes.manual_theme(season) for _ in pool] == list(pool)
    assert all(call.args == (pool,) for call in choose.call_args_list)
    assert [themes.manual_theme(key) for key in codes] == list(pool)
    assert choose.call_count == 3
