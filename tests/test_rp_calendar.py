from datetime import date, timedelta
from pathlib import Path
from unittest.mock import Mock

import pytest
from PIL import Image, ImageChops, ImageDraw

import rp_calendar as layout
from rp_core import RankCatalog
from rp_renderer_effects import RpImageRenderer


@pytest.fixture
def renderer():
    resource = Path(__file__).resolve().parents[1] / "resource"
    return RpImageRenderer(resource, RankCatalog.from_file(resource / "ranks.json"))


def test_solar_terms_use_the_calendar_year_and_cover_all_artwork(renderer):
    # 香港天文台公历与农历日期对照表（UTC+8）。
    # https://www.hko.gov.hk/tc/gts/time/calendar/pdf/files/2026.pdf
    # https://www.hko.gov.hk/tc/gts/time/calendar/pdf/files/2025.pdf
    terms = layout._solar_terms(2026)
    pairs = [
        (5, 20),
        (4, 18),
        (5, 20),
        (5, 20),
        (5, 21),
        (5, 21),
        (7, 23),
        (7, 23),
        (7, 23),
        (8, 23),
        (7, 22),
        (7, 22),
    ]
    assert [tuple(sorted(terms[month])) for month in range(1, 13)] == pairs
    names = [terms[m][d] for m in range(1, 13) for d in sorted(terms[m])]
    assert names == [name for row in layout.TERM_ROWS for name in row]
    assert layout._solar_terms(2025)[2][3] == terms[2][4] == "立春"
    assert layout._solar_terms(2025)[12][21] == terms[12][22] == "冬至"
    art = layout._term_art(renderer.resource_dir)
    assert set(art) == set(names)
    assert len({icon.tobytes() for icon in art.values()}) == 24
    assert all(icon.mode == "RGBA" and icon.getbbox() for icon in art.values())


def test_solar_term_labels_coexist_with_rp_and_empty_days(renderer, monkeypatch):
    labels = []
    original = ImageDraw.ImageDraw.text

    def capture(draw, position, text, *args, **kwargs):
        labels.append((position, text))
        return original(draw, position, text, *args, **kwargs)

    monkeypatch.setattr(ImageDraw.ImageDraw, "text", capture)
    records = [{"date": "2026-12-07", "luck_value": 97}]
    image = layout.draw_history_calendar(renderer, "小咚", records)
    monkeypatch.setattr(ImageDraw.ImageDraw, "text", original)
    monkeypatch.setattr(layout, "_term_art", lambda _: {})
    plain = layout.draw_history_calendar(renderer, "小咚", records)
    art = ImageChops.difference(image, plain)
    top = layout.MONTH_TITLE + layout.WEEKDAYS
    for term, row, col in (("大雪", 1, 0), ("冬至", 3, 1)):
        [(x, y)] = [pos for pos, name in labels if name == term]
        assert (x - layout.MARGIN) // layout.DAY_WIDTH == col
        assert (y - top) // layout.DAY_HEIGHT == row
        left = layout.MARGIN + col * layout.DAY_WIDTH
        upper = layout.HEADER + top + row * layout.DAY_HEIGHT
        cell = (left, upper, left + layout.DAY_WIDTH, upper + layout.DAY_HEIGHT)
        bounds = art.crop(cell).getbbox()
        assert bounds and bounds[0] >= 40 and bounds[2] <= 90 and bounds[3] <= 40
        art.paste("black", cell)
    assert art.getbbox() is None
    assert [text for _, text in labels if text.startswith("RP ")] == ["RP 97"]


def test_solar_term_header_stays_the_same_when_a_score_is_added(renderer):
    records = [{"date": "2026-03-01", "luck_value": 89}]
    before = layout.draw_history_calendar(renderer, "小咚", records)
    records.append({"date": "2026-03-05", "luck_value": 97})
    after = layout.draw_history_calendar(renderer, "小咚", records)
    # 惊蛰为第二行周四，有无记录都只用日期所在的第一行展示节气。
    x = layout.MARGIN + 3 * layout.DAY_WIDTH
    y = layout.HEADER + layout.MONTH_TITLE + layout.WEEKDAYS + layout.DAY_HEIGHT
    header = (x, y, x + layout.DAY_WIDTH, y + 42)
    body = (x + 2, y + 42, x + layout.DAY_WIDTH - 2, y + layout.DAY_HEIGHT - 2)
    assert before.crop(header).tobytes() == after.crop(header).tobytes()
    assert len(before.crop(body).getcolors(1)) == 1
    assert after.crop(body).getcolors(1) is None


def test_month_background_changes_at_each_season_and_falls_back(renderer, tmp_path):
    def background(month):
        return layout._month_background(renderer.resource_dir, month, 500).tobytes()

    seasons = [background(month) for month in (2, 5, 8, 11)]
    assert len(set(seasons)) == 4
    assert seasons == [background(month) for month in (4, 7, 10, 1)]
    assert len(layout._month_background(tmp_path, 3, 500).getcolors(1)) == 1


def test_calendar_stacks_months_and_places_real_icons_on_their_dates(
    renderer, tmp_path
):
    # 乱序、跨年、跳过无记录的 1 月。12 月 31 日是周日，闰日是周四。
    records = [
        {"date": "2024-02-29", "luck_value": 100},
        {"date": "2023-12-31", "luck_value": 97},
        {"date": "2024-02-01", "luck_value": 0},
    ]
    path = renderer.render_history_image("小咚", records, tmp_path / "calendar.png")
    month_height = (
        layout.MONTH_TITLE
        + layout.WEEKDAYS
        + 5 * layout.DAY_HEIGHT
        + layout.MONTH_BOTTOM
    )
    first_row = layout.HEADER + layout.MONTH_TITLE + layout.WEEKDAYS
    with Image.open(path) as image:
        assert image.size == (
            layout.WIDTH,
            layout.HEADER + 2 * month_height + layout.FOOTER,
        )

        def cell(month, row, col):
            x = layout.MARGIN + col * layout.DAY_WIDTH
            y = first_row + month * month_height + row * layout.DAY_HEIGHT
            return image.crop((x, y, x + layout.DAY_WIDTH, y + layout.DAY_HEIGHT))

        for month, col, icon_id in ((0, 6, "ziya"), (1, 3, "ji")):
            day = cell(month, 4, col)
            icon = renderer._load_icon(icon_id, (92, 80))
            x = (layout.DAY_WIDTH - icon.width) // 2
            y = 83 - icon.height // 2
            expected = Image.new("RGB", icon.size, day.getpixel((5, 5)))
            expected.paste(icon, (0, 0), icon)
            actual = day.crop((x, y, x + icon.width, y + icon.height))
            # 透明边角可能露出日期数字，只比较图标自身占用的像素。
            visible = Image.composite(actual, expected, icon)
            assert ImageChops.difference(visible, expected).getbbox() is None
        # 日期数字以下，缺失日留空，0 分也有实际显示。
        assert len(cell(1, 0, 4).crop((5, 36, 146, 138)).getcolors()) == 1
        assert cell(1, 0, 3).crop((5, 36, 146, 138)).getcolors(1) is None


def test_calendar_keeps_scores_and_rank_names_when_icons_are_missing(
    renderer, monkeypatch
):
    labels = []
    original = ImageDraw.ImageDraw.text

    def capture(draw, position, text, *args, **kwargs):
        labels.append(text)
        return original(draw, position, text, *args, **kwargs)

    monkeypatch.setattr(ImageDraw.ImageDraw, "text", capture)
    monkeypatch.setattr(renderer, "_load_icon", Mock(return_value=None))
    records = [
        {"date": "2026-11-01", "luck_value": 0},
        {"date": "2026-11-29", "luck_value": 95},
        {"date": "2026-11-30", "luck_value": 99},
    ]
    image = layout.draw_history_calendar(renderer, "很长的昵称" * 15, records)
    assert image.height == (
        layout.HEADER
        + layout.MONTH_TITLE
        + layout.WEEKDAYS
        + 6 * layout.DAY_HEIGHT
        + layout.MONTH_BOTTOM
        + layout.FOOTER
    )
    assert {"RP 0", "RP 95", "RP 99", "未评级", "紫雅"} <= set(labels)
    assert labels.count("紫雅") == 2
    assert renderer._load_icon.call_count == 2


def test_calendar_bounds_memory_for_sparse_records(renderer):
    records = [
        {
            "date": (date(2022, 1, 1) + timedelta(days=32 * i)).isoformat(),
            "luck_value": i,
        }
        for i in range(24)
    ]
    image = layout.draw_history_calendar(renderer, "小咚", records)
    assert image.width < layout.WIDTH
    assert image.width * image.height < 16_100_000
