import copy
import random
from pathlib import Path

import pytest
from PIL import Image
from rp_core import ContentStore, RankCatalog, select_content_path
from rp_renderer_effects import RpImageRenderer

ROOT = Path(__file__).resolve().parents[1]


def data(score=50):
    resource = ROOT / "resource"
    ranks = RankCatalog.from_file(resource / "ranks.json")
    content = ContentStore.from_file(select_content_path(resource))
    record = content.make_fortune(score, random.Random(score))
    record.update(
        user_name="测试用户",
        date="2026-10-29",
        rp_id=ranks.result_icon_for_score(score, random.Random(score)),
    )
    return RpImageRenderer(resource, ranks), record


def receipt(status="awarded", awarded=20, balance=20):
    return {
        "status": status,
        "awarded_points": awarded,
        "daily_points": 20,
        "balance": balance,
        "date": "2026-10-29",
    }


@pytest.mark.parametrize(
    "status,points,balance,expected",
    [
        ("awarded", 20, 20, ("签到积分 +20", "当前积分 20")),
        ("awarded", 19.02, -1.234567, ("签到积分 +19.02", "当前积分 -1.234567")),
        ("claimed", 0, 12.12, ("今日积分已领取", "当前积分 12.12")),
        ("error", 0, None, ("积分登记暂未确认", "请再次 /rp 重试")),
    ],
)
def test_receipt_text_only_uses_reported_ledger_result(
    status, points, balance, expected
):
    _, record = data()
    record["access_gate_credit"] = receipt(status, points, balance)
    assert RpImageRenderer.credit_notice_lines(record) == expected


@pytest.mark.parametrize(
    "value",
    [
        None,
        {},
        {"status": "awarded"},
        receipt(balance=float("nan")),
        receipt(awarded=-1),
        receipt(balance=True),
        {**receipt(), "date": "2026-10-28"},
        {**receipt(), "status": "invented"},
        {**receipt(), "status": []},
    ],
)
def test_absent_or_invalid_receipt_never_claims_credit(value):
    assert (
        RpImageRenderer.credit_notice_lines(
            {"date": "2026-10-29", "access_gate_credit": value}
        )
        is None
    )


@pytest.mark.parametrize(
    "score,status",
    [(0, "awarded"), (50, "awarded"), (100, "awarded"), (50, "claimed"), (0, "error")],
)
def test_inline_credit_preserves_record_and_reserves_content_space(
    tmp_path, score, status
):
    renderer, record = data(score)
    plain = renderer.render_rp_image(record, tmp_path / "plain.png")
    record["access_gate_credit"] = receipt(status, 19 + score * 0.02, 39.02)
    before = copy.deepcopy(record)
    rendered = renderer.render_rp_image(record, tmp_path / "credit.png")
    assert record == before
    with Image.open(plain) as original, Image.open(rendered) as credited:
        assert credited.width == original.width == 960
        if status == "error":
            assert credited.size == original.size
        else:
            assert credited.height > original.height
            assert credited.height - original.height < 100


def test_long_fortune_and_large_negative_balance_fit_inline_credit(tmp_path):
    renderer, record = data(100)
    record["user_name"] = "很长的昵称" * 15
    record["content_fields"] = {
        **record["content_fields"],
        "color": "极光与雨后的幸运色" * 30,
    }
    record["access_gate_credit"] = receipt(balance=-999999999.123456)
    output = renderer.render_rp_image(record, tmp_path / "long.png")
    with Image.open(output) as image:
        assert image.width == 960
        assert image.height > 800
