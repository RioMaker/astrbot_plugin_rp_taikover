import json
import random
from datetime import date, timedelta
from pathlib import Path

import pytest
from PIL import Image, ImageChops, ImageDraw, ImageStat

from local_test.layout_lab import VARIANT_SIZES, VARIANTS, LayoutLab
from local_test.preview import build_parser
from rp_core import ContentStore, RankCatalog, count_scores_by_rank, select_content_path
from rp_cosmos import load_sky, scene_for_score, stellar_light
from rp_renderer_effects import RpImageRenderer

ROOT = Path(__file__).resolve().parents[1]


def renderer_and_data():
    resource = ROOT / "resource"
    ranks = RankCatalog.from_file(resource / "ranks.json")
    content = ContentStore.from_file(select_content_path(resource))
    return RpImageRenderer(resource, ranks, {"FESTIVAL_MODE": False}), ranks, content


def test_help_jpeg_is_compact_and_matches_png():
    jpeg = ROOT / "resource/help/rp-help-taiko-kekezi.jpg"
    png = jpeg.with_suffix(".png")
    assert jpeg.stat().st_size < 512 * 1024
    with Image.open(jpeg) as delivery, Image.open(png) as original:
        assert delivery.format == "JPEG"
        assert delivery.size == original.size
        # 分块比较亮度，允许 JPEG 压缩误差，同时能发现只更新了原图的局部文字。
        diff = ImageChops.difference(delivery.convert("L"), original.convert("L"))
        assert diff.reduce(16).getextrema()[1] < 20


def test_special_backgrounds_and_normal_image_render(tmp_path):
    renderer, ranks, content = renderer_and_data()
    paths = {}
    for score in (0, 50, 100):
        record = content.make_fortune(score, random.Random(score))
        record.update(
            {"user_name": "测试用户", "rp_id": ranks.result_icon_for_score(score, random.Random(score))}
        )
        paths[score] = renderer.render_rp_image(record, tmp_path / f"rp_{score}.png")

    with Image.open(paths[0]).convert("RGB") as image_zero:
        assert image_zero.width == 960
        assert 520 <= image_zero.height <= 900
        samples = [image_zero.getpixel((x, 20)) for x in range(20, 940, 40)]
        assert all(max(red, green, blue) - min(red, green, blue) <= 12 for red, green, blue in samples)
        assert len(set(samples)) > 10
        edge_samples = [
            image_zero.getpixel((x, y))
            for y in range(20, image_zero.height, 80)
            for x in (5, image_zero.width - 6)
        ]
        assert all(
            max(red, green, blue) - min(red, green, blue) <= 12
            for red, green, blue in edge_samples
        )
        assert len(set(edge_samples)) >= max(10, len(edge_samples) // 2)
    with Image.open(paths[100]).convert("RGB") as image_hundred:
        samples = [image_hundred.getpixel((x, 20)) for x in range(20, 940, 40)]
        assert len(set(samples)) > 10
        assert any(max(pixel) - min(pixel) > 35 for pixel in samples)
        horizontal_bands = [
            [
                image_hundred.getpixel((x, y))
                for x in range(5, image_hundred.width, 80)
            ]
            for y in range(20, image_hundred.height, 80)
        ]
        assert all(len(set(band)) > 6 for band in horizontal_bands)
        assert all(
            any(max(pixel) - min(pixel) > 35 for pixel in band)
            for band in horizontal_bands
        )
    with Image.open(paths[50]) as image_normal:
        assert image_normal.width == 960
        assert 520 <= image_normal.height <= 900



def test_low_score_never_loads_gray_rank_icon(tmp_path):
    renderer, _, content = renderer_and_data()

    def fail_if_called(*_args, **_kwargs):
        raise AssertionError("RP<50 不应加载评价 Logo")

    renderer._load_icon = fail_if_called
    record = content.make_fortune(25, random.Random(25))
    record.update({"user_name": "低分测试", "rp_id": "none-ji"})
    output = renderer.render_rp_image(record, tmp_path / "rp_25.png")
    with Image.open(output) as image:
        assert image.width == 960
        assert image.height >= 520


def test_global_theme_options_match_renderer_and_preview():
    schema = json.loads((ROOT / "_conf_schema.json").read_text(encoding="utf-8"))
    setting = schema["GLOBAL_THEME"]
    assert setting["type"] == "string"
    assert setting["default"] == RpImageRenderer.DEFAULT_THEME == "default"
    assert setting["options"] == list(RpImageRenderer.THEME_RENDERERS)
    assert (
        len(setting["labels"]) == len(setting["subtitles"]) == len(setting["options"])
    )
    assert schema["USE_KEKEZI_BACKGROUND"]["invisible"] is True
    parser = build_parser()
    assert parser.parse_args([]).theme == "default"
    assert parser.parse_args(["--kekezi"]).theme == "kekezi_cosmos"
    for theme in setting["options"]:
        assert parser.parse_args(["--theme", theme]).theme == theme


def test_global_theme_switches_between_renders_without_changing_record(tmp_path):
    _, ranks, content = renderer_and_data()
    config = {"FESTIVAL_MODE": False}
    renderer = RpImageRenderer(ROOT / "resource", ranks, config)
    record = content.make_fortune(88, random.Random(88))
    record.update(user_name="小咚", rp_id="jinya")
    original_record = json.dumps(record)

    def render(name):
        return renderer.render_rp_image(record, tmp_path / name).read_bytes()

    default = render("default.png")
    config["USE_KEKEZI_BACKGROUND"] = True
    assert renderer.global_theme == "kekezi_cosmos"
    config["GLOBAL_THEME"] = "kekezi_cosmos"
    assert render("cosmos.png") != default
    config["GLOBAL_THEME"] = "default"
    assert render("back.png") == default
    assert json.dumps(record) == original_record
    for invalid in ("unknown", "", None, True, ["kekezi_cosmos"]):
        config["GLOBAL_THEME"] = invalid
        assert renderer.global_theme == "default"
    assert render("fallback.png") == default


def test_cosmic_scene_boundaries_and_light_progression():
    stages = [
        (0, 0, "zero"),
        (1, 24, "abyss"),
        (25, 49, "ember"),
        (50, 79, "sun"),
        (80, 99, "neutron"),
        (100, 100, "bang"),
    ]
    # 使用相同的灰阶样本独立验证逐分变化，避免把分数文字的变化误判为背景变化。
    sample = Image.linear_gradient("L").convert("RGB")
    for first, last, asset in stages:
        assert load_sky(ROOT / "resource", first, 480) is not None
        previous = -1
        for score in range(first, last + 1):
            assert scene_for_score(score).asset == asset
            light = stellar_light(sample, score)
            if score in (0, 100):
                assert light is sample
            brightness = ImageStat.Stat(light.convert("L")).mean[0]
            assert brightness > previous
            previous = brightness
    dead = load_sky(ROOT / "resource", 0, 480)
    burst = load_sky(ROOT / "resource", 100, 480)
    assert ImageStat.Stat(dead.convert("L")).mean[0] < 30
    assert ImageStat.Stat(burst.convert("L")).mean[0] > 100


@pytest.mark.parametrize(
    "score, cx, cy, radius",
    [
        (50, 517, 385, 106),
        (88, 531, 389, 101),
        (100, 410, 379, 105),
    ],
)
def test_kekezi_rank_stays_inside_orb_when_card_grows(tmp_path, score, cx, cy, radius):
    _, ranks, content = renderer_and_data()
    renderer = RpImageRenderer(
        ROOT / "resource", ranks, {"GLOBAL_THEME": "kekezi_cosmos", "FESTIVAL_MODE": False}
    )
    record = content.make_fortune(score, random.Random(score))
    record.update(user_name="小咚", rp_id="jinya")
    gold = renderer.render_rp_image(record, tmp_path / "gold.png")
    record["rp_id"] = "ziya"
    purple = renderer.render_rp_image(record, tmp_path / "purple.png")
    record["content_fields"]["color"] = "极光紫与雨后群青" * 25
    record["access_gate_credit"] = {
        "status": "awarded",
        "balance": 39.5,
        "awarded_points": 20.5,
    }
    extended = renderer.render_rp_image(record, tmp_path / "extended.png")
    with (
        Image.open(gold) as first,
        Image.open(purple) as second,
        Image.open(extended) as third,
    ):
        # 三张独立原画中实际星体的中心，按 960 px 宽的预览图测量。
        left, top, right, bottom = ImageChops.difference(first, second).getbbox()
        assert abs((left + right) / 2 - cx) < 5
        assert abs((top + bottom) / 2 - cy) < 5
        assert cx - radius < left < cx < right < cx + radius
        assert cy - radius < top < cy < bottom < cy + radius
        assert third.height > second.height
        orb = (cx - radius, cy - radius, cx + radius, cy + radius)
        assert (
            ImageChops.difference(second.crop(orb), third.crop(orb)).getbbox() is None
        )


def test_kekezi_low_score_and_missing_background(tmp_path):
    original, ranks, content = renderer_and_data()
    renderer = RpImageRenderer(
        ROOT / "resource", ranks, {"GLOBAL_THEME": "kekezi_cosmos", "FESTIVAL_MODE": False}
    )
    record = content.make_fortune(25, random.Random(25))
    record.update(user_name="小咚", rp_id="none-ji")

    def fail_if_called(*_args):
        raise AssertionError("低分光球只显示 RP 数值")

    renderer._load_icon = fail_if_called
    low = renderer.render_rp_image(record, tmp_path / "low.png")
    renderer.resource_dir = tmp_path
    fallback = renderer.render_rp_image(record, tmp_path / "fallback.png")
    plain = original.render_rp_image(record, tmp_path / "plain.png")
    assert low.read_bytes() != plain.read_bytes()
    assert fallback.read_bytes() == plain.read_bytes()


def test_long_lucky_color_wraps_within_canvas(tmp_path):
    renderer, ranks, content = renderer_and_data()
    long_color = "雨后群青与极光紫交织的渐变色" * 3
    record = content.make_fortune(50, random.Random(50))
    record.update(
        {
            "user_name": "测试用户",
            "rp_id": ranks.result_icon_for_score(50, random.Random(50)),
            "color": long_color,
        }
    )
    record["content_fields"] = dict(record["content_fields"])
    record["content_fields"]["color"] = long_color

    canvas = Image.new("RGB", (renderer.canvas_width, renderer.canvas_height))
    draw = ImageDraw.Draw(canvas)
    font = renderer.font(renderer.desc_font_size)
    max_width = int(renderer.canvas_width * renderer.analysis_width_ratio)
    description = renderer._wrap_daily_description(
        draw,
        record["user_name"],
        record["fortune_text"],
        record["color"],
        font,
        max_width,
    )

    assert description.replace("\n", "") == (
        f"Hi~ “{record['user_name']}”"
        f"今日签：{record['fortune_text']}"
        f"幸运色：{long_color}"
    )
    assert all(
        draw.textbbox((0, 0), line, font=font)[2] <= max_width
        for line in description.splitlines()
    )
    assert len(description.splitlines()) > 3

    output = renderer.render_rp_image(record, tmp_path / "rp_long_color.png")
    with Image.open(output) as image:
        assert image.width == 960
        assert image.height > 650


def test_leaderboard_renders_long_image_with_crowns_and_round_avatars(tmp_path):
    renderer, _, _ = renderer_and_data()
    entries = []
    for index, score in enumerate((100, 97, 92, 88, 75), start=1):
        avatar = Image.new("RGBA", (96, 96), (30 * index, 80, 160, 255))
        entries.append(
            {
                "user_id": f"1000{index}",
                "user_name": f"测试成员 {index}",
                "luck_value": score,
                "avatar": avatar,
            }
        )

    for crown_id in ("hongguan", "jinguan", "yinguan"):
        assert renderer.find_image_file(crown_id) is not None
    output = renderer.render_leaderboard_image(
        "本地测试群",
        entries,
        tmp_path / "leaderboard.png",
    )
    with Image.open(output) as image:
        assert image.size == (960, 176 + len(entries) * 112 + 60)
        assert image.height > image.width / 2


def test_statistics_image_contains_all_cards(tmp_path):
    renderer, ranks, _ = renderer_and_data()
    scores = [0, 12, 49, 50, 65, 75, 85, 92, 97, 100] * 3
    today = date.today()
    records = [
        {"date": (today - timedelta(days=29 - index)).isoformat(), "luck_value": score}
        for index, score in enumerate(scores)
    ]
    counts = count_scores_by_rank(scores, ranks)
    output = renderer.render_statistics_image("测试用户", records, counts, tmp_path / "stats.png")
    with Image.open(output) as image:
        assert image.size == (1200, 1040)
    assert sum(counts.values()) == 30
    assert set(counts) == {rank.id for rank in ranks.ranks}


def test_layout_lab_generates_every_coded_variant(tmp_path):
    _, ranks, content = renderer_and_data()
    lab = LayoutLab(ROOT / "resource", ranks)
    record = content.make_fortune(88, random.Random(88))
    record.update(
        {
            "user_name": "布局试验用户",
            "rp_id": ranks.result_icon_for_score(88, random.Random(88)),
        }
    )
    for code in VARIANTS:
        output = lab.render_variant(code, record, tmp_path / f"{code}.png")
        with Image.open(output) as image:
            assert image.size == (VARIANT_SIZES[code][0], lab.HEIGHT)
