import asyncio
import base64
import importlib
import inspect
import json
import random
import sys
import types
from collections import namedtuple
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from io import BytesIO
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import docstring_parser
import pytest
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]


class FakeEvent:
    def __init__(self, user_id="user-1", group_id="group-a", platform="test"):
        self.user_id = user_id
        self.group_id = group_id
        self.platform = platform
        self.messages = []
        self.stopped = False
        self.message_obj = None

    def get_sender_id(self):
        return self.user_id

    def get_sender_name(self):
        return f"昵称-{self.user_id}"

    def get_self_id(self):
        return "12345678"

    def get_group_id(self):
        return self.group_id

    def get_platform_name(self):
        return self.platform

    def plain_result(self, text):
        return text

    def chain_result(self, chain):
        return chain

    def image_result(self, path):
        return ("image", path)

    async def send(self, message):
        self.messages.append(message)

    def stop_event(self):
        self.stopped = True


@pytest.fixture
def plugin(tmp_path, monkeypatch):
    """仅替换 AstrBot 宿主，使用真实 RP 数据库和内容快照。"""

    def module(name, package=False):
        result = types.ModuleType(name)
        if package:
            result.__path__ = []
        monkeypatch.setitem(sys.modules, name, result)
        return result

    def identity(*_args, **_kwargs):
        return lambda target: target

    def llm_tool(name):
        def decorate(target):
            target.llm_tool_name = name
            return target

        return decorate

    astrbot = module("astrbot", True)
    api = module("astrbot.api", True)
    components = module("astrbot.api.message_components")
    event = module("astrbot.api.event", True)
    event_filter = module("astrbot.api.event.filter")
    star = module("astrbot.api.star")
    core = module("astrbot.core")
    astrbot.api = api
    api.message_components = components
    components.Plain = str
    components.Image = types.SimpleNamespace(fromBytes=lambda data: ("image", data))
    components.Node = namedtuple("Node", "uin name content")
    components.Nodes = namedtuple("Nodes", "nodes")
    api.logger = types.SimpleNamespace(
        **{
            name: lambda *_a, **_kw: None
            for name in ("debug", "info", "warning", "error", "exception")
        }
    )
    event.AstrMessageEvent = FakeEvent
    event.filter = types.SimpleNamespace(
        command=identity, permission_type=identity, llm_tool=llm_tool
    )
    event_filter.PermissionType = types.SimpleNamespace(ADMIN="ADMIN")
    star.Context = type("Context", (), {})
    star.Star = type("Star", (), {})
    star.StarTools = type("StarTools", (), {})
    star.register = identity
    core.AstrBotConfig = dict
    package_name = "rp_llm_test_package"
    package = module(package_name, True)
    package.__path__ = [str(ROOT)]
    package.__package__ = package_name
    try:
        main = importlib.import_module(f"{package_name}.main")
        instance = main.taikoRP.__new__(main.taikoRP)
        instance.resource_dir = ROOT / "resource"
        instance.rank_catalog = main.RankCatalog.from_file(ROOT / "resource/ranks.json")
        instance.content_store = main.ContentStore.from_file(
            main.select_content_path(ROOT / "resource")
        )
        instance.database = main.LuckDatabase(
            tmp_path / "rp.db", instance.content_store
        )
        instance.database.init()
        instance.renderer = main.RpImageRenderer(
            instance.resource_dir, instance.rank_catalog
        )
        instance.config = instance.renderer._config
        instance.admins_id = set()
        instance.send_rendered_rp = AsyncMock()
        yield instance
    finally:
        for name in list(sys.modules):
            if name.startswith(f"{package_name}."):
                sys.modules.pop(name, None)


def test_tool_docstrings_match_astrbot_parameter_contract(plugin):
    expected = {
        "get_today_rp": {"show_image": "boolean"},
        "get_rp_history": {
            "start_date": "string",
            "end_date": "string",
            "limit": "number",
        },
        "get_rp_statistics": {},
        "get_rp_leaderboard": {"limit": "number"},
    }
    tools = {
        method.llm_tool_name: method
        for _, method in inspect.getmembers(plugin, inspect.ismethod)
        if hasattr(method, "llm_tool_name")
    }
    assert set(tools) == set(expected)
    for name, method in tools.items():
        parsed = docstring_parser.parse(method.__doc__)
        assert {param.arg_name: param.type_name for param in parsed.params} == expected[
            name
        ]
        assert set(inspect.signature(method).parameters) - {"event"} == set(
            expected[name]
        )
        assert parsed.description


def test_command_and_tool_reuse_daily_record_and_track_new_group(plugin):
    event = FakeEvent()
    first = asyncio.run(plugin.get_today_rp(event, show_image=False))
    record = plugin.database.get_today_record(event.user_id)
    for key, value in record["content_fields"].items():
        assert f"{record['content_labels'][key]}：{value}" in first
    asyncio.run(plugin.rp(event))
    new_group = FakeEvent(group_id="group-b")
    second = asyncio.run(plugin.get_today_rp(new_group))
    assert first == second
    assert plugin.database.get_today_record(event.user_id) == record
    assert len(plugin.database.get_recent_records(event.user_id)) == 1
    assert plugin.send_rendered_rp.await_count == 2
    assert (
        plugin.database.get_group_leaderboard("test:group-b")[0]["user_id"]
        == event.user_id
    )
    assert not new_group.stopped
    assert new_group.messages == []


def test_legacy_theme_migrates_only_once(plugin):
    main = sys.modules[type(plugin).__module__]

    class Config(dict):
        save_config = Mock()

    config = Config(GLOBAL_THEME="default", USE_KEKEZI_BACKGROUND=False)
    main._migrate_legacy_theme(config)
    config.save_config.assert_not_called()
    config["USE_KEKEZI_BACKGROUND"] = True
    main._migrate_legacy_theme(config)
    assert config == {"GLOBAL_THEME": "kekezi_cosmos", "USE_KEKEZI_BACKGROUND": False}
    config["GLOBAL_THEME"] = "default"
    main._migrate_legacy_theme(config)
    assert config["GLOBAL_THEME"] == "default"
    config.save_config.assert_called_once_with()


def test_global_theme_used_for_group_private_tool_and_preview(
    plugin, tmp_path, monkeypatch
):
    main = sys.modules[type(plugin).__module__]
    monkeypatch.setattr(main.Star, "__init__", lambda self, context: None)
    monkeypatch.setattr(
        main.StarTools, "get_data_dir", lambda name: tmp_path, raising=False
    )
    monkeypatch.setattr(main, "LEGACY_DB_PATH", tmp_path / "missing.db")
    monkeypatch.setattr(main.Comp, "At", lambda qq: qq, raising=False)
    context = types.SimpleNamespace(get_config=lambda: {"admins_id": ["admin"]})
    config = {
        "GLOBAL_THEME": "default",
        "USE_KEKEZI_BACKGROUND": True,
        "FESTIVAL_MODE": False,
    }
    instance = main.taikoRP(context, config)
    renderer = instance.renderer
    renderer._kekezi_background = Mock(wraps=renderer._kekezi_background)
    group = FakeEvent()
    private = FakeEvent(user_id="user-2", group_id="")
    admin = FakeEvent(user_id="admin", group_id="group-b")
    asyncio.run(instance.rp(group))
    record = instance.database.get_today_record(group.user_id)
    asyncio.run(instance.get_today_rp(private))
    asyncio.run(instance.rp_test(admin, 100))
    assert renderer._kekezi_background.call_count == 3
    for event in (group, private, admin):
        assert event.messages[-1][0] == "image"
    config["GLOBAL_THEME"] = "default"
    asyncio.run(instance.rp(group))
    assert renderer._kekezi_background.call_count == 3
    assert group.messages[-1][0] == "image"
    assert instance.database.get_today_record(group.user_id) == record
    assert instance.database.get_today_record(admin.user_id) is None


def test_theme_codes_render_concurrently_without_changing_global_or_daily_rp(
    plugin, monkeypatch
):
    main = sys.modules[type(plugin).__module__]
    monkeypatch.setattr(main.Comp, "At", lambda qq: qq, raising=False)
    config = plugin.config
    themes = main.rp_themes
    plan = themes.default_plan()
    plan["seasons"] = {key: list(themes.THEME_NAMES) for key in themes.TERMS}
    config.update(
        GLOBAL_THEME=themes.COSMOS,
        SEASON_MODE=True,
        FESTIVAL_MODE=False,
        THEME_SCHEDULE=json.dumps(plan),
    )
    original = dict(config)
    del plugin.send_rendered_rp  # 同时走真实渲染、消息发送与临时文件清理流程

    class Capture(FakeEvent):
        def image_result(self, path):
            self.path = Path(path)
            return self.path.read_bytes()

    async def draw(code, group):
        event = Capture(group_id=group)
        await plugin.rp(event, code)
        assert event.stopped and len(event.messages) == 2
        assert not event.path.exists()
        return event.messages[-1]

    codes = [*themes.RP_THEMES, ""]
    groups = ("group-a", "group-b", "")

    async def run():
        return await asyncio.gather(
            *(draw(code, groups[i % len(groups)]) for i, code in enumerate(codes))
        )

    images = dict(zip(codes, asyncio.run(run())))
    auto = images.pop("")
    assert auto in images.values()
    assert len(set(images.values())) == len(images) == 12
    for season, options in (
        ("春", ("春车", "春花", "春兔")),
        ("秋", ("秋枫", "秋栗", "秋月")),
        ("冬", ("冬雪", "冬饼", "冬鲸")),
    ):
        assert asyncio.run(draw(season, "")) in {images[code] for code in options}
    assert config == original
    assert len(plugin.database.get_recent_records("user-1")) == 1
    record = plugin.database.get_today_record("user-1")
    for group in ("group-a", "group-b"):
        assert (
            plugin.database.get_group_leaderboard(f"test:{group}")[0]["luck_value"]
            == record["luck_value"]
        )
    config["SEASON_MODE"] = False
    assert asyncio.run(draw("", "")) == images["星"]
    config["GLOBAL_THEME"] = "kekezi_winter"
    assert asyncio.run(draw("", "")) == images["冬雪"]
    config["GLOBAL_THEME"] = "kekezi_summer"
    assert asyncio.run(draw("", "")) == images["夏"]
    config["GLOBAL_THEME"] = "default"
    assert asyncio.run(draw("", "")) == images["默认"]
    plan = main.rp_themes.default_plan()
    plan["seasons"] = {key: ["kekezi_spring_train"] for key in plan["seasons"]}
    plan["public_themes"] = [themes.SPRING_TRAIN, themes.COSMOS]
    config.update(SEASON_MODE=True, THEME_SCHEDULE=json.dumps(plan))
    assert asyncio.run(draw("", "")) == images["春车"]
    assert asyncio.run(draw("星", "group-a")) == images["星"]
    blocked = FakeEvent(group_id="group-b")
    asyncio.run(plugin.rp(blocked, "春兔"))
    assert "当前未开放" in blocked.messages[0]
    assert asyncio.run(draw("春", "group-b")) == images["春车"]
    assert asyncio.run(draw("", "group-b")) == images["春车"]
    assert plugin.database.get_today_record("user-1") == record


def gallery_bytes(message):
    assert len(message) == 1
    kind, data = message[0]
    assert kind == "image"
    with Image.open(BytesIO(data)) as image:
        assert image.format == "JPEG"
        image.verify()
    return data


@pytest.fixture
def gallery_labels(monkeypatch):
    """检查真正写进图片的文字，消除为麦圆体字距补的空格。"""
    labels = []
    original = ImageDraw.ImageDraw.text

    def record(draw, xy, text, *args, **kwargs):
        labels.append(" ".join(text.split()))
        return original(draw, xy, text, *args, **kwargs)

    monkeypatch.setattr(ImageDraw.ImageDraw, "text", record)
    return labels


def test_theme_gallery_includes_every_open_regular_theme_without_drawing(
    plugin, gallery_labels, monkeypatch
):
    themes = sys.modules[type(plugin).__module__].rp_themes
    open_image = Mock(wraps=Image.open)
    monkeypatch.setattr(Image, "open", open_image)
    plugin.config.update(
        GLOBAL_THEME=themes.COSMOS, SEASON_MODE=False, FESTIVAL_MODE=False
    )
    event = FakeEvent()
    asyncio.run(plugin.rp(event, "主题"))
    assert len(event.messages) == 1
    assert [c.args[0] for c in open_image.call_args_list] == [
        ROOT / "pages" / "themes" / "art" / f"{key}.jpg" for key in themes.THEME_NAMES
    ]
    gallery_bytes(event.messages[0])
    for code, (_, name) in themes.RP_THEMES.items():
        assert gallery_labels.count(code) == gallery_labels.count(name) == 1
    assert gallery_labels.count("默认出图") == 1
    assert [v for v in gallery_labels if "/rp" in v] == ["/rp 星"]
    assert "三阳开泰" not in gallery_labels and "预览暂缺" not in gallery_labels
    plugin.send_rendered_rp.assert_not_awaited()
    assert plugin.database.storage_stats()["record_count"] == 0


def test_theme_list_and_invalid_codes_never_draw(plugin, gallery_labels):
    themes = sys.modules[type(plugin).__module__].rp_themes
    plan = themes.default_plan()
    plan["public_themes"] = [themes.WINTER_SNOW]
    plugin.config.update(
        GLOBAL_THEME=themes.WINTER_SNOW,
        FESTIVAL_MODE=False,
        THEME_SCHEDULE=json.dumps(plan),
    )
    for args in [
        ("主题",),
        ("主题", "冬"),
        ("主题", "", "星"),
        ("雪",),
        ("冬", "星"),
        ("夏", "冬"),
        ("默认", "", "冬"),
        ("冬饼",),
        ("夏",),
        ("默认",),
    ]:
        event = FakeEvent()
        asyncio.run(plugin.rp(event, *args))
        assert event.stopped and len(event.messages) == 1
        if args == ("主题",):
            gallery_bytes(event.messages[0])
            assert "冬雪" in gallery_labels and "冬季雪球" in gallery_labels
            assert [v for v in gallery_labels if "/rp" in v] == ["/rp 冬雪"]
            assert set(themes.THEME_NAMES.values()) & set(gallery_labels) == {
                "冬季雪球"
            }
        else:
            assert "主题" in event.messages[0]
            assert (
                "冬季雪球" not in event.messages[0] and "示例" not in event.messages[0]
            )
    plugin.send_rendered_rp.assert_not_awaited()
    assert plugin.database.get_today_record("user-1") is None


def test_empty_theme_list_never_suggests_a_closed_code(plugin, monkeypatch):
    main = sys.modules[type(plugin).__module__]
    plan = main.rp_themes.default_plan()
    plan["public_themes"] = []
    plugin.config["THEME_SCHEDULE"] = json.dumps(plan)
    render = Mock()
    monkeypatch.setattr(main, "render_gallery", render)
    event = FakeEvent()
    asyncio.run(plugin.rp(event, "主题"))
    render.assert_not_called()
    assert event.messages == [main.rp_themes.theme_list([])]
    assert plugin.database.storage_stats()["record_count"] == 0


def test_gallery_example_tracks_default_and_skips_hidden_themes(plugin, gallery_labels):
    themes = sys.modules[type(plugin).__module__].rp_themes
    plan = themes.default_plan()
    plan["public_themes"] = list(themes.SPRING)
    plugin.config.update(THEME_SCHEDULE=json.dumps(plan), FESTIVAL_MODE=False)

    def gallery(default):
        plugin.config["GLOBAL_THEME"] = default
        event = FakeEvent()
        gallery_labels.clear()
        asyncio.run(plugin.rp(event, "主题"))
        return gallery_bytes(event.messages[0])

    hidden = gallery(themes.COSMOS)
    assert "可可子宇宙" not in gallery_labels and "默认出图" not in gallery_labels
    assert [v for v in gallery_labels if "/rp" in v] == ["/rp 春车"]
    visible = gallery(themes.SPRING_RABBIT)
    assert hidden != visible and gallery_labels.count("默认出图") == 1
    assert [v for v in gallery_labels if "/rp" in v] == ["/rp 春兔"]
    assert gallery(themes.COSMOS) == hidden


@pytest.mark.parametrize("stage", ["render", "send"])
def test_gallery_failure_falls_back_to_only_open_themes(plugin, monkeypatch, stage):
    main = sys.modules[type(plugin).__module__]
    plan = main.rp_themes.default_plan()
    plan["public_themes"] = [main.rp_themes.SUMMER]
    plugin.config.update(THEME_SCHEDULE=json.dumps(plan), FESTIVAL_MODE=False)
    event = FakeEvent()
    if stage == "render":
        monkeypatch.setattr(main, "render_gallery", Mock(side_effect=OSError()))
    else:

        async def send(message):
            if not isinstance(message, str):
                raise OSError("平台拒绝图片")
            event.messages.append(message)

        monkeypatch.setattr(event, "send", send)
    asyncio.run(plugin.rp(event, "主题"))
    assert len(event.messages) == 1
    assert "夏季花火大会" in event.messages[0] and "默认主题" not in event.messages[0]
    assert event.messages[0].count("/rp") == 1 and "/rp 夏" in event.messages[0]
    assert plugin.database.storage_stats()["record_count"] == 0


def test_only_public_event_choices_work_during_target_minutes(plugin, monkeypatch):
    main = sys.modules[type(plugin).__module__]
    themes = main.rp_themes
    clock = Mock(wraps=datetime)
    monkeypatch.setattr(themes, "datetime", clock)
    plan = themes.default_plan()
    plan["public_themes"] = [themes.WINTER_WHALE, themes.COSMOS]
    plan["seasons"]["winter"] = [themes.WINTER_WHALE]
    plan["events"] = [
        {
            "name": "跨年",
            "start": "12-31T23:59",
            "end": "01-01T00:00",
            "enabled": True,
            "repeat": "yearly",
            "themes": [themes.COSMOS],
        }
    ]
    plugin.config.update(THEME_SCHEDULE=json.dumps(plan), SEASON_MODE=True)
    for stamp, expected, code in [
        ("2026-12-31T23:58:59", themes.WINTER_WHALE, "冬鲸"),
        ("2026-12-31T23:59:00", themes.COSMOS, "星"),
        ("2027-01-01T00:00:59", themes.COSMOS, "星"),
        ("2027-01-01T00:01:00", themes.WINTER_WHALE, "冬鲸"),
    ]:
        clock.now.return_value = datetime.fromisoformat(stamp).replace(
            tzinfo=themes.CHINA_TZ
        )
        sender = FakeEvent()
        asyncio.run(plugin.rp(sender, "主题"))
        pool = [themes.WINTER_WHALE]
        if expected == themes.COSMOS:
            pool.append(themes.COSMOS)
        assert gallery_bytes(sender.messages[0]) == main.render_gallery(
            plugin.renderer, {"public_themes": pool, "themes": [expected]}
        )
        assert (
            themes.draw_theme(plugin.config, plugin.renderer.global_theme) == expected
        )
        asyncio.run(plugin.rp(sender, code))
        assert plugin.send_rendered_rp.await_args.kwargs["theme"] == expected
        asyncio.run(plugin.rp(sender, "冬"))
        assert plugin.send_rendered_rp.await_args.kwargs["theme"] == themes.WINTER_WHALE
        plugin.send_rendered_rp.reset_mock()
        blocked = ["夏", "冬雪", "默认"]
        if expected != themes.COSMOS:
            blocked.append("星")
        for denied in blocked:
            event = FakeEvent("denied")
            asyncio.run(plugin.rp(event, denied))
            assert "当前未开放" in event.messages[0]
        plugin.send_rendered_rp.assert_not_awaited()
        assert plugin.database.get_today_record("denied") is None


def test_festival_calendar_and_closed_themes_never_claim_rp(plugin, monkeypatch):
    main = sys.modules[type(plugin).__module__]
    clock = Mock(wraps=datetime)
    clock.now.return_value = datetime(2028, 1, 29, 12, tzinfo=main.rp_themes.CHINA_TZ)
    monkeypatch.setattr(main.rp_themes, "datetime", clock)
    monkeypatch.setattr(
        main.LuckDatabase, "today_string", staticmethod(lambda: "2028-01-29")
    )
    plugin.config["FESTIVAL_MODE"] = True
    for args, expected in [
        (("节日", "2027"), "02/09"),
        (("春节", "2028"), "猴年"),
        (("春节", "1899"), "用法"),
        (("节日", "2027", "1"), "用法"),
        (("开泰",), "当前未开放"),
        (("三阳开泰",), "当前未开放"),
    ]:
        event = FakeEvent()
        asyncio.run(plugin.rp(event, *args))
        assert event.stopped and expected in event.messages[0]
        assert all(
            f.name not in event.messages[0] and f"/rp {f.code}" not in event.messages[0]
            for f in main.rp_festivals.FESTIVALS
        )
    plugin.send_rendered_rp.assert_not_awaited()
    assert plugin.database.storage_stats()["record_count"] == 0


def test_sheep_theme_only_on_enabled_holiday_and_admin_preview(
    plugin, monkeypatch, gallery_labels
):
    main = sys.modules[type(plugin).__module__]
    clock = Mock(wraps=datetime)
    clock.now.return_value = datetime(2027, 2, 9, 12, tzinfo=main.rp_themes.CHINA_TZ)
    monkeypatch.setattr(main.rp_themes, "datetime", clock)
    monkeypatch.setattr(
        main.LuckDatabase, "today_string", staticmethod(lambda: "2027-02-09")
    )
    plugin.config["FESTIVAL_MODE"] = False
    event = FakeEvent()
    asyncio.run(plugin.rp(event, "开泰"))
    assert "当前未开放" in event.messages[0]
    assert plugin.database.storage_stats()["record_count"] == 0
    plugin.config["FESTIVAL_MODE"] = True
    asyncio.run(plugin.rp(event, "主题"))
    gallery_bytes(event.messages[-1])
    assert "开泰" in gallery_labels and "三阳开泰" in gallery_labels
    assert [v for v in gallery_labels if "/rp" in v] == ["/rp 开泰"]
    assert "预览暂缺" not in gallery_labels
    for code in ("开泰", "三阳开泰"):
        asyncio.run(plugin.rp(event, code))
        assert plugin.send_rendered_rp.await_args.kwargs["theme"] == "kekezi_cny_sheep"
    assert plugin.database.storage_stats()["record_count"] == 1
    plugin.send_rendered_rp.reset_mock()
    plan = main.rp_themes.default_plan()
    plan["public_themes"].remove("kekezi_cny_sheep")
    plugin.config["THEME_SCHEDULE"] = json.dumps(plan)
    for code in ("开泰", "三阳开泰"):
        denied = FakeEvent("new")
        asyncio.run(plugin.rp(denied, code))
        assert "当前未开放" in denied.messages[0]
    plugin.send_rendered_rp.assert_not_awaited()
    assert plugin.database.get_today_record("new") is None
    plugin.admins_id = {"admin"}
    plugin.config["FESTIVAL_MODE"] = False
    for f in main.rp_festivals.FESTIVALS:
        asyncio.run(plugin.rp_test(FakeEvent("admin"), 93, f.code))
        assert plugin.send_rendered_rp.await_args.kwargs["theme"] == f.key
    assert plugin.database.get_today_record("admin") is None


@pytest.mark.parametrize(
    "code,theme",
    [
        ("冬雪", "kekezi_winter"),
        ("冬饼", "kekezi_winter_gingerbread"),
        ("冬鲸", "kekezi_winter_whale"),
        ("夏", "kekezi_summer"),
        ("春车", "kekezi_spring_train"),
        ("春花", "kekezi_spring_garden"),
        ("春兔", "kekezi_spring_rabbit"),
        ("秋枫", "kekezi_autumn_maple"),
        ("秋栗", "kekezi_autumn_chestnut"),
        ("秋月", "kekezi_autumn_moon"),
    ],
)
def test_admin_preview_theme_never_overwrites_daily_rp(plugin, code, theme):
    plugin.admins_id = {"admin"}
    event = FakeEvent("admin")
    asyncio.run(plugin.rp_test(event, 100, code))
    call = plugin.send_rendered_rp.await_args
    assert call.kwargs["theme"] == theme
    assert call.args[1]["rp_id"] == "ji"
    asyncio.run(plugin.rp_test(event, 100, "未知"))
    assert "用法" in event.messages[-1]
    asyncio.run(plugin.rp_test(FakeEvent(), 100, code))
    plugin.send_rendered_rp.assert_awaited_once()
    assert plugin.database.storage_stats()["record_count"] == 0


def test_concurrent_daily_requests_share_one_record(plugin):
    with ThreadPoolExecutor(max_workers=4) as executor:
        records = list(
            executor.map(
                lambda seed: plugin.database.get_or_create_today(
                    "parallel", random.Random(seed)
                ),
                range(8),
            )
        )
    assert all(record == records[0] for record in records)
    assert len(plugin.database.get_recent_records("parallel")) == 1


def test_today_tool_validates_image_option_and_reports_database_error(
    plugin, monkeypatch
):
    event = FakeEvent()
    assert "布尔值" in asyncio.run(plugin.get_today_rp(event, show_image="false"))
    assert plugin.database.get_recent_records(event.user_id) == []
    monkeypatch.setattr(plugin.database, "get_or_create_today", lambda *_a: 1 / 0)
    assert "获取失败" in asyncio.run(plugin.get_today_rp(event, show_image=False))
    assert not event.stopped


def test_history_returns_saved_snapshots_and_filters_user_dates_and_limit(plugin):
    database = plugin.database
    for index, score in enumerate((0, 50, 100), 1):
        database.insert_record_for_test("user-1", f"2026-08-0{index}", score)
    database.insert_record_for_test("other-user", "2026-08-02", 99)
    expected = database.get_record("user-1", "2026-08-02")
    # 替换内容库后仍须返回抽取时的历史字段与版本标签。
    database.content_store = types.SimpleNamespace(field_labels={})
    event = FakeEvent()
    text = asyncio.run(plugin.get_rp_history(event, "2026-08-01", "2026-08-03", 2))
    assert "2026-08-01：" not in text
    assert text.index("2026-08-02：RP 50") < text.index("2026-08-03：RP 100")
    assert "RP 99" not in text
    for key, value in expected["content_fields"].items():
        assert f"{expected['content_labels'][key]}：{value}" in text
    assert database.storage_stats()["record_count"] == 4
    assert not event.stopped
    assert event.messages == []


def test_empty_history_never_creates_today_or_missing_dates(plugin):
    event = FakeEvent()
    assert "没有已保存" in asyncio.run(plugin.get_rp_history(event))
    assert "没有已保存" in asyncio.run(
        plugin.get_rp_history(event, "2026-08-01", "2026-08-01")
    )
    assert plugin.database.get_today_record(event.user_id) is None
    assert plugin.database.storage_stats()["record_count"] == 0


@pytest.mark.parametrize(
    "arguments",
    [
        {"start_date": "2026-02-30"},
        {"start_date": "20260801"},
        {"start_date": "2026-08-03", "end_date": "2026-08-01"},
        {"end_date": "2026-08-01' OR 1=1 --"},
        {"start_date": None},
        {"limit": True},
        {"limit": 2.5},
        {"limit": 0},
        {"limit": 366},
        {"limit": float("inf")},
    ],
)
def test_history_rejects_invalid_arguments_without_writes(plugin, arguments):
    assert "参数无效" in asyncio.run(plugin.get_rp_history(FakeEvent(), **arguments))
    assert plugin.database.storage_stats()["record_count"] == 0


def test_history_command_routes_single_date_and_recent_count(plugin):
    plugin.database.insert_record_for_test("user-1", "2026-08-01", 66)
    plugin.database.insert_record_for_test("user-1", "2026-08-02", 88)
    event = FakeEvent()
    asyncio.run(plugin.rp(event, "历史", "2026-08-01"))
    assert "2026-08-01：RP 66" in event.messages[-1]
    assert "2026-08-02：" not in event.messages[-1]
    asyncio.run(plugin.rp(event, "history", "details", "1"))
    assert "2026-08-02：RP 88" in event.messages[-1]
    assert "2026-08-01：" not in event.messages[-1]
    assert event.stopped


@pytest.mark.parametrize(
    "group_id, action, argument, count",
    [
        ("group-a", "历史", "", 30),
        ("", "history", "2", 2),
        ("group-a", "历史", "2026-08-08", 1),
    ],
)
def test_onebot_history_sends_one_forward_with_complete_days(
    plugin, group_id, action, argument, count
):
    event = FakeEvent(group_id=group_id, platform="aiocqhttp")
    for day in range(1, 32):
        plugin.database.insert_record_for_test(event.user_id, f"2026-08-{day:02d}", day)
    target = argument if count == 1 else ""
    expected = asyncio.run(plugin.get_rp_history(event, target, target, count))
    assert not event.messages

    asyncio.run(plugin.rp(event, action, "详情", argument))
    [[forward]] = event.messages
    assert len(forward.nodes) == count + 1
    assert all(node.uin == event.get_self_id() for node in forward.nodes)
    assert "\n\n".join(node.content[0] for node in forward.nodes) == expected
    assert event.stopped


def test_onebot_history_groups_large_queries_without_losing_records(plugin):
    event = FakeEvent(platform="aiocqhttp")
    for index in range(365):
        day = date(2026, 1, 1) + timedelta(days=index)
        plugin.database.insert_record_for_test(event.user_id, day.isoformat(), 50)

    asyncio.run(plugin.rp(event, "历史", "详情", "365"))
    [[forward]] = event.messages
    assert len(forward.nodes) <= 100
    text = "\n\n".join(node.content[0] for node in forward.nodes)
    assert text.count("：RP 50 /") == 365
    assert text == asyncio.run(plugin.get_rp_history(event, limit=365))


@pytest.mark.parametrize(
    "argument, notice",
    [
        ("", "没有已保存"),
        ("详情", "没有已保存"),
        ("366", "参数无效"),
        ("2026-13", "参数无效"),
        ("2026-02-29", "参数无效"),
    ],
)
def test_onebot_history_notices_stay_plain(plugin, argument, notice):
    event = FakeEvent(platform="aiocqhttp")
    asyncio.run(plugin.rp(event, "历史", argument))
    [message] = event.messages
    assert notice in message
    assert plugin.database.storage_stats()["record_count"] == 0


def test_onebot_history_forward_failure_only_shows_latest_record(plugin, monkeypatch):
    event = FakeEvent(platform="aiocqhttp")
    plugin.database.insert_record_for_test(event.user_id, "2026-08-01", 66)
    plugin.database.insert_record_for_test(event.user_id, "2026-08-02", 88)
    original_send = event.send

    async def fail_forward(message):
        if isinstance(message, list):
            raise OSError("internal-forward-error")
        await original_send(message)

    monkeypatch.setattr(event, "send", fail_forward)
    asyncio.run(plugin.rp(event, "历史", "详情"))
    [message] = event.messages
    assert "合并转发失败" in message and "/rp 历史" in message
    assert "2026-08-02：RP 88" in message
    assert "2026-08-01" not in message and "internal-forward-error" not in message


@pytest.mark.parametrize(
    "platform, group, query, count, first, last",
    [
        ("aiocqhttp", "group-a", "", 30, "2024-02-01", "2024-03-01"),
        ("aiocqhttp", "", "2024-02", 29, "2024-02-01", "2024-02-29"),
        ("test", "group-b", "2", 2, "2024-02-29", "2024-03-01"),
    ],
)
def test_history_sends_one_calendar_and_removes_temporary_image(
    plugin, monkeypatch, platform, group, query, count, first, last
):
    event = FakeEvent(group_id=group, platform=platform)
    for offset in range(31):
        day = date(2024, 1, 31) + timedelta(days=offset)
        plugin.database.insert_record_for_test(event.user_id, day.isoformat(), offset)
    plugin.database.insert_record_for_test("other", "2024-02-14", 100)
    render = Mock(wraps=plugin.renderer.render_history_image)
    monkeypatch.setattr(plugin.renderer, "render_history_image", render)

    def image_result(path):
        with Image.open(path) as image:
            assert image.format == "JPEG"
            image.verify()
        return ("image", path)

    monkeypatch.setattr(event, "image_result", image_result)
    asyncio.run(plugin.rp(event, "历史", query))
    [(kind, path)] = event.messages
    assert kind == "image" and not Path(path).exists()
    render.assert_called_once()
    name, records = render.call_args.args
    assert name == event.get_sender_name()
    assert len(records) == count
    assert (records[0]["date"], records[-1]["date"]) == (first, last)
    assert all(record["luck_value"] != 100 for record in records)
    assert plugin.database.storage_stats()["record_count"] == 32
    assert event.stopped


@pytest.mark.parametrize("stage", ["render", "send"])
def test_calendar_failure_uses_one_forward_and_cleans_up(plugin, monkeypatch, stage):
    event = FakeEvent(platform="aiocqhttp")
    plugin.database.insert_record_for_test(event.user_id, "2025-12-31", 97)
    plugin.database.insert_record_for_test(event.user_id, "2026-01-01", 100)
    if stage == "render":
        monkeypatch.setattr(
            plugin.renderer, "render_history_image", Mock(side_effect=OSError())
        )
    else:
        monkeypatch.setattr(event, "image_result", Mock(side_effect=OSError()))
    asyncio.run(plugin.rp(event, "历史"))
    [[forward]] = event.messages
    assert "2025-12-31：RP 97" in forward.nodes[1].content[0]
    assert "2026-01-01：RP 100" in forward.nodes[2].content[0]
    if stage == "send":
        assert not Path(event.image_result.call_args.args[0]).exists()


def test_statistics_uses_recent_30_records_and_all_history_counts(plugin):
    for index in range(1, 32):
        plugin.database.insert_record_for_test("user-1", f"2026-08-{index:02d}", 50)
    plugin.database.insert_record_for_test("user-1", "2026-09-01", 100)
    text = asyncio.run(plugin.get_rp_statistics(FakeEvent()))
    assert "最近 30 条" in text
    assert "全部已保存历史：32 条" in text
    assert "2026-08-01：" not in text
    assert "2026-08-03：RP 50" in text
    assert "2026-09-01：RP 100" in text
    assert "白粋：31 次" in text


def test_history_one_sided_bounds_are_inclusive(plugin):
    database = plugin.database
    for index in range(1, 4):
        database.insert_record_for_test("user-1", f"2026-08-0{index}", 10 * index)
    assert [
        record["date"]
        for record in database.get_history_records("user-1", start_date="2026-08-02")
    ] == ["2026-08-02", "2026-08-03"]
    assert [
        record["date"]
        for record in database.get_history_records("user-1", end_date="2026-08-02")
    ] == ["2026-08-01", "2026-08-02"]


def test_history_tool_supports_legacy_columns(plugin):
    with plugin.database.connect() as connection:
        connection.execute(
            """
            INSERT INTO luck_records
                (user_id, date, luck_value, fortune_text, color, advice_do, advice_dont)
            VALUES ('user-1', '2026-07-01', 66, '旧签', '旧色', '旧宜', '旧忌')
            """
        )
    text = asyncio.run(plugin.get_rp_history(FakeEvent(), "2026-07-01", "2026-07-01"))
    assert "2026-07-01：RP 66" in text
    for value in ("旧签", "旧色", "旧宜", "旧忌"):
        assert value in text


def test_empty_statistics_does_not_create_rp(plugin):
    assert "还没有 RP 记录" in asyncio.run(plugin.get_rp_statistics(FakeEvent()))
    assert plugin.database.storage_stats()["record_count"] == 0


def test_leaderboard_is_scoped_and_syncs_existing_rp_without_reroll(plugin):
    database = plugin.database
    today = database.today_string()
    for user_id, group_scope, score in (
        ("user-1", "test:group-b", 88),
        ("member", "test:group-a", 99),
        ("outsider", "test:group-c", 100),
        ("other-platform", "other:group-a", 100),
    ):
        database.insert_record_for_test(user_id, today, score)
        database.track_group_member(group_scope, user_id, user_id)
    event = FakeEvent()
    text = asyncio.run(plugin.get_rp_leaderboard(event, 2.0))
    assert "1. member：RP 99" in text
    assert "2. 昵称-user-1：RP 88" in text
    assert "outsider" not in text
    assert "other-platform" not in text
    assert database.storage_stats()["record_count"] == 4
    assert not event.stopped
    assert event.messages == []


def test_leaderboard_private_empty_and_invalid_queries_do_not_generate_rp(plugin):
    assert "仅可在群聊" in asyncio.run(
        plugin.get_rp_leaderboard(FakeEvent(group_id=""))
    )
    assert "没有上榜" in asyncio.run(plugin.get_rp_leaderboard(FakeEvent()))
    for value in (0, 201, True, 1.5, "all"):
        assert "整数" in asyncio.run(plugin.get_rp_leaderboard(FakeEvent(), value))
    assert plugin.database.storage_stats()["record_count"] == 0


class FakePointsGate:
    def __init__(self, balance=20):
        self.balance = balance
        self.events = []

    async def points_command(self, event):
        self.events.append(event)
        yield event.plain_result(f"当前积分：{self.balance:g}")


def connect_points_gate(plugin, gate):
    metadata = types.SimpleNamespace(
        name="astrbot_plugin_access_gate", activated=True, star_cls=gate
    )
    plugin.context = types.SimpleNamespace(get_all_stars=lambda: [metadata])
    return metadata


@pytest.mark.parametrize("balance", [0, 12.125, -1.25])
def test_points_command_reads_current_balance_without_drawing(plugin, balance):
    gate = FakePointsGate(balance)
    connect_points_gate(plugin, gate)
    event = FakeEvent(user_id="10001", platform="aiocqhttp")
    plugin._get_today_rp_record = AsyncMock(side_effect=AssertionError("不能抽签"))
    asyncio.run(plugin.rp(event, "积分"))
    assert event.messages == [f"当前积分：{balance:g}"]
    assert gate.events == [event]
    assert event.stopped
    plugin._get_today_rp_record.assert_not_called()
    plugin.send_rendered_rp.assert_not_called()
    assert plugin.database.storage_stats()["record_count"] == 0


def test_points_command_uses_fresh_balance_and_reloaded_gate(plugin):
    gate = FakePointsGate(20)
    metadata = connect_points_gate(plugin, gate)
    event = FakeEvent()
    asyncio.run(plugin.rp(event, "积分"))
    gate.balance = 17.88
    asyncio.run(plugin.rp(event, "积分"))
    metadata.star_cls = FakePointsGate(15.76)
    asyncio.run(plugin.rp(event, "积分"))
    assert event.messages == ["当前积分：20", "当前积分：17.88", "当前积分：15.76"]
    assert plugin.database.storage_stats()["record_count"] == 0


@pytest.mark.parametrize("state", ["missing", "inactive", "uninitialized", "class"])
def test_points_command_reports_unavailable_integration(plugin, state):
    metadata = connect_points_gate(plugin, FakePointsGate())
    if state == "missing":
        plugin.context.get_all_stars = list
    elif state == "inactive":
        metadata.activated = False
    elif state == "class":
        metadata.star_cls = FakePointsGate
    else:
        metadata.star_cls = None
    event = FakeEvent()
    asyncio.run(plugin.rp(event, "积分"))
    assert event.messages == ["积分系统尚未连接，请管理员安装并启用门禁积分插件。"]
    assert plugin.database.storage_stats()["record_count"] == 0


def test_points_command_reports_unsupported_gate_interface(plugin):
    connect_points_gate(plugin, types.SimpleNamespace())
    event = FakeEvent()
    asyncio.run(plugin.rp(event, "积分"))
    assert "更新门禁积分插件" in event.messages[0]
    assert plugin.database.storage_stats()["record_count"] == 0


def test_points_command_failure_does_not_send_partial_or_internal_details(plugin):
    async def failing(event):
        yield event.plain_result("不完整结果")
        raise OSError("internal-storage-detail")

    connect_points_gate(plugin, types.SimpleNamespace(points_command=failing))
    event = FakeEvent()
    asyncio.run(plugin.rp(event, "积分"))
    assert event.messages == ["积分查询暂时不可用，请稍后重试。"]
    assert plugin.database.storage_stats()["record_count"] == 0


def test_points_command_rejects_other_account_argument(plugin):
    gate = FakePointsGate()
    connect_points_gate(plugin, gate)
    event = FakeEvent()
    asyncio.run(plugin.rp(event, "积分", "other-user"))
    assert event.messages == ["用法：/rp 积分（查询本人当前积分余额）"]
    assert gate.events == []
    assert plugin.database.storage_stats()["record_count"] == 0


def test_missing_help_image_reports_failure_without_a_command_list(plugin, tmp_path):
    plugin.resource_dir = tmp_path / "missing-resource"
    event = FakeEvent()
    asyncio.run(plugin.help(event))
    assert event.messages == ["帮助图片暂时无法发送，请稍后重试。"]
    assert event.stopped
    assert plugin.database.storage_stats()["record_count"] == 0


@pytest.fixture
def help_image(plugin, tmp_path):
    source = ROOT / "resource/help/rp-help-taiko-v2.jpg"
    plugin.resource_dir = tmp_path / "help-resource"
    image = plugin.resource_dir / "help" / source.name
    image.parent.mkdir(parents=True)
    image.write_bytes(source.read_bytes())
    image.with_suffix(".png").write_bytes(source.with_suffix(".png").read_bytes())
    return image


@pytest.mark.parametrize("action", ["帮助", "help"])
def test_spaced_help_commands_send_one_image_without_drawing(
    plugin, help_image, action
):
    event = FakeEvent()
    plugin._get_today_rp_record = AsyncMock(side_effect=AssertionError("帮助不能抽签"))
    asyncio.run(plugin.rp(event, action))
    assert event.messages == [("image", str(help_image.absolute()))]
    assert event.stopped
    plugin._get_today_rp_record.assert_not_called()
    plugin.send_rendered_rp.assert_not_called()
    assert plugin.database.storage_stats()["record_count"] == 0


def test_help_does_not_append_text_to_the_image(plugin, help_image):
    event = FakeEvent()
    result = Mock()
    event.image_result = Mock(return_value=result)
    asyncio.run(plugin.rp(event, "帮助"))
    assert event.messages == [result]
    event.image_result.assert_called_once_with(str(help_image.absolute()))
    result.message.assert_not_called()
    plugin.send_rendered_rp.assert_not_awaited()


def test_help_uses_original_png_if_jpeg_is_missing(plugin, help_image):
    help_image.unlink()
    png = help_image.with_suffix(".png")
    event = FakeEvent()
    asyncio.run(plugin.help(event))
    assert event.messages == [("image", str(png.absolute()))]
    assert png.is_file()
    assert event.stopped


def test_help_preserves_bundled_image_for_repeated_requests(plugin, help_image):
    original = help_image.read_bytes()
    for _ in range(2):
        event = FakeEvent()
        asyncio.run(plugin.help(event))
        assert event.messages == [("image", str(help_image.absolute()))]
        assert event.stopped
        assert help_image.read_bytes() == original
    assert plugin.database.storage_stats()["record_count"] == 0


@pytest.mark.parametrize("failure_stage", ["build", "send"])
def test_help_image_failure_only_reports_error(
    plugin, help_image, monkeypatch, failure_stage
):
    event = FakeEvent()
    original = help_image.read_bytes()

    if failure_stage == "build":

        def broken_image_result(_path):
            raise OSError("internal-image-build-error")

        monkeypatch.setattr(event, "image_result", broken_image_result)
    else:
        original_send = event.send

        async def broken_image_send(message):
            if isinstance(message, tuple):
                raise OSError("internal-image-send-error")
            await original_send(message)

        monkeypatch.setattr(event, "send", broken_image_send)

    image_result = Mock(wraps=event.image_result)
    monkeypatch.setattr(event, "image_result", image_result)
    asyncio.run(plugin.help(event))
    image_result.assert_called_once_with(str(help_image.absolute()))
    assert event.messages == ["帮助图片暂时无法发送，请稍后重试。"]
    assert event.stopped
    assert help_image.read_bytes() == original
    assert plugin.database.storage_stats()["record_count"] == 0


def test_theme_page_save_preview_and_stale_edit(plugin, monkeypatch):
    main = sys.modules[type(plugin).__module__]
    config = plugin.renderer._config
    config.update(GLOBAL_THEME="kekezi_cosmos", CANVAS_WIDTH=970)
    page = main.ThemePage(config, plugin.renderer)
    context = Mock()
    page.register(context, main.PLUGIN_DATA_DIR_NAME)
    base = "/astrbot_plugin_taiko_rp/themes"
    assert [
        (c.args[0], c.args[2]) for c in context.register_web_api.call_args_list
    ] == [(base, ["GET"]), (base + "/preview", ["POST"]), (base + "/save", ["POST"])]
    web = types.ModuleType("astrbot.api.web")
    web.request = types.SimpleNamespace(json=AsyncMock())
    web.json_response = lambda value: value
    web.error_response = lambda message, status_code=400: (status_code, message)
    monkeypatch.setitem(sys.modules, "astrbot.api.web", web)
    initial = asyncio.run(page.get())
    assert not initial["enabled"] and "CANVAS_WIDTH" not in initial
    assert initial["festival_enabled"] and len(initial["festivals"]) == 8
    assert len(initial["plan"]["public_themes"]) == 20
    data = {
        "enabled": True,
        "revision": initial["revision"],
        "plan": initial["plan"],
        "when": "2027-03-10T09:30",
        "GLOBAL_THEME": "default",
    }
    data["plan"]["seasons"]["spring"] = ["kekezi_spring_garden", "kekezi_spring_train"]
    data["plan"]["public_themes"] = ["kekezi_spring_garden", "kekezi_cny_sheep"]
    web.request.json.return_value = data
    preview = asyncio.run(page.preview())
    assert preview["themes"] == data["plan"]["seasons"]["spring"]
    assert preview["public_themes"] == ["kekezi_spring_garden"]
    assert (
        "示例：/rp 春花" in preview["theme_list"]
        and "春车" not in preview["theme_list"]
    )
    assert preview["terms"]["spring"].startswith("2027-02-")
    data["when"] = "2027-02-09T00:00"
    preview = asyncio.run(page.preview())
    sheep = "kekezi_cny_sheep"
    assert preview["themes"] == [sheep] and preview["source"] == "festival"
    assert preview["public_themes"] == ["kekezi_spring_garden", sheep]
    assert "开泰　三阳开泰（默认）" in preview["theme_list"]
    assert "春花　秘密花园" in preview["theme_list"]
    assert "gallery" not in preview
    web.request.json.return_value = {**data, "gallery": True}
    gallery = asyncio.run(page.preview())
    assert base64.b64decode(gallery["gallery"], validate=True) == main.render_gallery(
        plugin.renderer, preview
    )
    web.request.json.return_value = {
        **data,
        "gallery": True,
        "plan": {**data["plan"], "public_themes": []},
    }
    assert "gallery" not in asyncio.run(page.preview())
    web.request.json.return_value = data
    data["festival_year"] = 2028
    assert asyncio.run(page.preview())["calendar"]["dates"][sheep] == []
    for value in [True, "2027", 1899, 2101]:
        data["festival_year"] = value
        assert asyncio.run(page.preview())[0] == 400
    data.pop("festival_year")
    data["festival_enabled"] = 1
    assert asyncio.run(page.preview())[0] == 400
    data["festival_enabled"] = False
    assert asyncio.run(page.preview())["themes"] == data["plan"]["seasons"]["spring"]
    data["plan"]["festivals"].remove(sheep)
    assert "THEME_SCHEDULE" not in config

    class Config(dict):
        save_config = Mock(side_effect=OSError("disk full"))

    config = Config(config)
    page = main.ThemePage(config, plugin.renderer)
    assert asyncio.run(page.save())[0] == 500
    assert "SEASON_MODE" not in config and "THEME_SCHEDULE" not in config
    assert "FESTIVAL_MODE" not in config
    config.save_config.side_effect = None
    result = asyncio.run(page.save())
    assert result["revision"] != initial["revision"] and result["enabled"]
    assert config["CANVAS_WIDTH"] == 970 and config["GLOBAL_THEME"] == "kekezi_cosmos"
    assert json.loads(config["THEME_SCHEDULE"]) == data["plan"]
    assert config["FESTIVAL_MODE"] is False and sheep not in result["plan"]["festivals"]
    assert asyncio.run(page.save())[0] == 409
    # 旧标签页不知道返回表，即使重新提交安排也不能覆盖已保存的限制。
    old_plan = dict(data["plan"])
    old_plan.pop("public_themes")
    web.request.json.return_value = {
        **data,
        "revision": result["revision"],
        "plan": old_plan,
    }
    assert (
        asyncio.run(page.save())["plan"]["public_themes"]
        == data["plan"]["public_themes"]
    )
    web.request.json.return_value = {"enabled": True, "plan": {}}
    assert asyncio.run(page.save())[0] == 400
    assert config.save_config.call_count == 3
    config["THEME_SCHEDULE"] = "{"
    recovered = asyncio.run(page.get())
    assert recovered["warning"] and recovered["current"]["source"] == "global"
    assert recovered["current"]["public_themes"] == []
