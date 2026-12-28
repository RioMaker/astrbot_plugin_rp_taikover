import random
from pathlib import Path
from unittest.mock import Mock

import pytest
from PIL import ImageChops, ImageDraw

from rp_core import ContentStore, RankCatalog, select_content_path
from rp_renderer_effects import RpImageRenderer
from rp_winter import SCENES, scene_for_score

RESOURCE = Path(__file__).resolve().parents[1] / "resource"


@pytest.fixture
def renderer():
    return RpImageRenderer(
        RESOURCE,
        RankCatalog.from_file(RESOURCE / "ranks.json"),
        {"GLOBAL_THEME": "kekezi_winter"},
    )


def sample(score):
    content = ContentStore.from_file(select_content_path(RESOURCE))
    return dict(
        content.make_fortune(score, random.Random(score)),
        user_name="小咚",
        date="2026-12-28",
    )


def test_all_winter_scenes_match_rating_boundaries():
    starts = [0, 1, 25, 50, 60, 70, 80, 90, 95, 100]
    assert len(SCENES) == len(starts)
    for start, end in zip(starts, [*starts[1:], 101]):
        scene = scene_for_score(start)
        assert scene.asset == f"S{start:02d}"
        assert scene.max_rp == end - 1
        assert all(scene_for_score(n) is scene for n in range(start, end))
        assert scene.artwork(RESOURCE, start, 960).size == (960, 540)
    for invalid in (-1, 101):
        with pytest.raises(ValueError):
            scene_for_score(invalid)


@pytest.mark.parametrize("score", [0, 1, 24, 25, 49])
def test_unrated_winter_leaves_art_clear(renderer, score, monkeypatch):
    scene = scene_for_score(score)
    assert scene.badge(960, 540) is None
    renderer._load_icon = Mock(side_effect=AssertionError("未评级不应加载图标"))
    text = ImageDraw.ImageDraw.text
    written = []

    def capture(draw, xy, value, *args, **kwargs):
        written.append((xy, value))
        return text(draw, xy, value, *args, **kwargs)

    monkeypatch.setattr(ImageDraw.ImageDraw, "text", capture)
    card = renderer._render_winter({**sample(score), "rp_id": "none-ji"})
    assert card.size == (960, 665)
    assert [xy for xy, value in written if value == f"RP {score}"] == [(480, 545)]
    assert ((480, 578), scene.name) in written
    renderer._load_icon.assert_not_called()


@pytest.mark.parametrize(
    "score, icon, center, size",
    [
        (50, "baicui", (485, 459), 55),
        (60, "tongcui", (486, 374), 66),
        (70, "yincui", (517, 278), 88),
        (80, "jinya", (354, 228), 110),
        (90, "fenya", (609, 187), 134),
        (95, "ziya", (473, 155), 161),
        (100, "ji", (373, 402), 184),
    ],
)
def test_rating_on_snowball_or_snowman_survives_long_text_and_credit(
    renderer, score, icon, center, size
):
    record = sample(score)
    renderer._load_icon = Mock(wraps=renderer._load_icon)
    card = renderer._render_winter(record)
    renderer._load_icon.assert_called_once_with(icon, (size, size))
    other = renderer._render_winter(
        {**record, "rp_id": "jinya" if icon == "ji" else "ji"}
    )
    left, top, right, bottom = ImageChops.difference(
        card.convert("RGB"), other.convert("RGB")
    ).getbbox()
    x, y = center
    assert abs((left + right) / 2 - x) < 6
    assert abs((top + bottom) / 2 - y) < 6
    assert 0 < right - left <= size and 0 < bottom - top <= size
    record["content_fields"]["color"] = "极光紫与雨后群青" * 25
    record["access_gate_credit"] = {
        "status": "awarded",
        "balance": 39.5,
        "awarded_points": 20.5,
    }
    tall = renderer._render_winter(record)
    assert tall.height > card.height
    assert (
        card.crop((left, top, right, bottom)).tobytes()
        == tall.crop((left, top, right, bottom)).tobytes()
    )


def test_missing_winter_background_uses_classic_without_changing_setting(
    renderer, tmp_path
):
    renderer.resource_dir = tmp_path
    record = sample(100)
    fallback = renderer.render_rp_image(record, tmp_path / "fallback.png")
    classic = renderer.render_rp_image(
        record, tmp_path / "classic.png", theme="default"
    )
    assert fallback.read_bytes() == classic.read_bytes()
    assert renderer.global_theme == "kekezi_winter"


def test_theme_switch_uses_the_same_daily_record_date(renderer, tmp_path, monkeypatch):
    record = {**sample(80), "date": "2022-03-04"}
    text = ImageDraw.ImageDraw.text
    written = []

    def capture(draw, xy, value, *args, **kwargs):
        written.append(value)
        return text(draw, xy, value, *args, **kwargs)

    monkeypatch.setattr(ImageDraw.ImageDraw, "text", capture)
    for theme in renderer.THEME_RENDERERS:
        renderer.render_rp_image(record, tmp_path / f"{theme}.png", theme=theme)
        assert "2022.03.04" in written
        written.clear()
