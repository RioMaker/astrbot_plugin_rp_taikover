import random
from pathlib import Path
from unittest.mock import Mock

import pytest
from PIL import ImageChops, ImageDraw

import rp_summer
import rp_winter
from rp_core import ContentStore, RankCatalog, select_content_path
from rp_renderer_effects import RpImageRenderer

RESOURCE = Path(__file__).resolve().parents[1] / "resource"


@pytest.fixture(params=["kekezi_winter", "kekezi_summer"])
def theme(request):
    return request.param


@pytest.fixture
def renderer(theme):
    return RpImageRenderer(
        RESOURCE,
        RankCatalog.from_file(RESOURCE / "ranks.json"),
        {"GLOBAL_THEME": theme, "FESTIVAL_MODE": False},
    )


def sample(score):
    content = ContentStore.from_file(select_content_path(RESOURCE))
    return dict(
        content.make_fortune(score, random.Random(score)),
        user_name="小咚",
        date="2026-12-28",
    )


@pytest.mark.parametrize("module,prefix", [(rp_winter, "S"), (rp_summer, "H")])
def test_all_seasonal_scenes_match_rating_boundaries(module, prefix):
    starts = [0, 1, 25, 50, 60, 70, 80, 90, 95, 100]
    assert len(module.SCENES) == len(starts)
    for start, end in zip(starts, [*starts[1:], 101]):
        scene = module.scene_for_score(start)
        assert scene.asset == f"{prefix}{start:02d}"
        assert scene.max_rp == end - 1
        assert all(module.scene_for_score(n) is scene for n in range(start, end))
        assert scene.artwork(RESOURCE, start, 960).size == (960, 540)
    for invalid in (-1, 101):
        with pytest.raises(ValueError):
            module.scene_for_score(invalid)


@pytest.mark.parametrize("score", [0, 1, 24, 25, 49])
def test_unrated_leaves_art_clear(renderer, theme, score, monkeypatch):
    module = rp_winter if theme == "kekezi_winter" else rp_summer
    scene = module.scene_for_score(score)
    assert scene.badge(960, 540) is None
    renderer._load_icon = Mock(side_effect=AssertionError("未评级不应加载图标"))
    text = ImageDraw.ImageDraw.text
    written = []

    def capture(draw, xy, value, *args, **kwargs):
        written.append((xy, value))
        return text(draw, xy, value, *args, **kwargs)

    monkeypatch.setattr(ImageDraw.ImageDraw, "text", capture)
    render = renderer.THEME_RENDERERS[theme]
    card = render(renderer, {**sample(score), "rp_id": "none-ji"})
    assert card.size == (960, 665)
    assert [xy for xy, value in written if value == f"RP {score}"] == [(480, 545)]
    assert ((480, 578), scene.name) in written
    renderer._load_icon.assert_not_called()


@pytest.mark.parametrize(
    "score, icon, winter_badge, summer_badge",
    [
        (50, "baicui", (485, 459, 55), (495, 368, 71)),
        (60, "tongcui", (486, 374, 66), (591, 410, 96)),
        (70, "yincui", (517, 278, 88), (320, 407, 116)),
        (80, "jinya", (354, 228, 110), (519, 387, 130)),
        (90, "fenya", (609, 187, 134), (476, 391, 142)),
        (95, "ziya", (473, 155, 161), (551, 313, 155)),
        (100, "ji", (373, 402, 184), (365, 324, 184)),
    ],
)
def test_rating_position_survives_long_text_and_credit(
    renderer, theme, score, icon, winter_badge, summer_badge
):
    x, y, size = winter_badge if theme == "kekezi_winter" else summer_badge
    render = renderer.THEME_RENDERERS[theme]
    record = sample(score)
    renderer._load_icon = Mock(wraps=renderer._load_icon)
    card = render(renderer, record)
    renderer._load_icon.assert_called_once_with(icon, (size, size))
    other = render(renderer, {**record, "rp_id": "jinya" if icon == "ji" else "ji"})
    left, top, right, bottom = ImageChops.difference(
        card.convert("RGB"), other.convert("RGB")
    ).getbbox()
    assert abs((left + right) / 2 - x) < 6
    assert abs((top + bottom) / 2 - y) < 6
    assert 0 < right - left <= size and 0 < bottom - top <= size
    record["content_fields"]["color"] = "极光紫与雨后群青" * 25
    record["access_gate_credit"] = {
        "status": "awarded",
        "balance": 39.5,
        "awarded_points": 20.5,
    }
    tall = render(renderer, record)
    assert tall.height > card.height
    assert (
        card.crop((left, top, right, bottom)).tobytes()
        == tall.crop((left, top, right, bottom)).tobytes()
    )


def test_missing_background_uses_classic_without_changing_setting(
    renderer, theme, tmp_path
):
    renderer.resource_dir = tmp_path
    record = sample(100)
    fallback = renderer.render_rp_image(record, tmp_path / "fallback.png")
    classic = renderer.render_rp_image(
        record, tmp_path / "classic.png", theme="default"
    )
    assert fallback.read_bytes() == classic.read_bytes()
    assert renderer.global_theme == theme


def test_theme_switch_uses_the_same_daily_record_date(renderer, tmp_path, monkeypatch):
    record = {**sample(80), "date": "2022-03-04"}
    text = ImageDraw.ImageDraw.text
    written = []

    def capture(draw, xy, value, *args, **kwargs):
        written.append(value)
        return text(draw, xy, value, *args, **kwargs)

    monkeypatch.setattr(ImageDraw.ImageDraw, "text", capture)
    for theme in (None, *renderer.THEME_RENDERERS):
        renderer.render_rp_image(record, tmp_path / f"{theme}.png", theme=theme)
        assert "2022.03.04" in written
        written.clear()


@pytest.mark.parametrize(
    "theme, scenes, prefix, expected_badges",
    [
        (
            "kekezi_winter_gingerbread",
            rp_winter.GINGERBREAD,
            "B",
            [
                (491, 403, 68),
                (349, 294, 102),
                (638, 302, 123),
                (323, 209, 149),
                (580, 285, 159),
                (335, 234, 164),
                (367, 286, 190),
            ],
        ),
        (
            "kekezi_winter_whale",
            rp_winter.WHALE,
            "W",
            [
                (489, 352, 52),
                (656, 307, 97),
                (504, 390, 142),
                (654, 295, 154),
                (311, 317, 161),
                (644, 255, 168),
                (525, 375, 211),
            ],
        ),
    ],
)
def test_winter_story_cards(theme, scenes, prefix, expected_badges, monkeypatch):
    renderer = RpImageRenderer(RESOURCE, RankCatalog.from_file(RESOURCE / "ranks.json"))
    render = renderer.THEME_RENDERERS[theme]
    starts = [0, 1, 25, 50, 60, 70, 80, 90, 95, 100]
    written = []
    original = ImageDraw.ImageDraw.text

    def capture(draw, xy, value, *args, **kwargs):
        written.append(value)
        return original(draw, xy, value, *args, **kwargs)

    monkeypatch.setattr(ImageDraw.ImageDraw, "text", capture)
    for scene, start, end, badge in zip(
        scenes,
        starts,
        [*starts[1:], 101],
        [None, None, None, *expected_badges],
        strict=True,
    ):
        assert scene.asset == f"{prefix}{start:02d}"
        assert all(
            rp_winter.scene_for_score(n, scenes) is scene for n in range(start, end)
        )
        assert scene.badge(960, 540) == badge
        record = sample(start)
        advice = "因为最后一个音符掉可怒刷十局"
        record["content_fields"]["advice_dont"] = advice
        written.clear()
        card = render(renderer, record)
        assert card.size == (960, 665)
        assert scene.name in written and f"RP {start}" in written
        assert "因为最后一个音符" in written and "掉可怒刷十局" in written
        assert record["content_fields"]["advice_dont"] == advice
