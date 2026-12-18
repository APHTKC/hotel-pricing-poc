from decimal import Decimal
from datetime import date

from scrapers.adapters.capella import (
    breakfast_included,
    cancellation_text,
    parse_money,
    parse_room_size,
    CapellaScraper,
)
from app.models import TaxInclusion


def test_capella_parsers():
    assert parse_money("$31,300") == Decimal("31300")
    assert parse_room_size("48 平方米") == Decimal("48")
    features = ["抵達前免費取消最多 15:00 1 天", "以信用卡擔保", "含早餐"]
    assert breakfast_included(features) is True
    assert breakfast_included(["裕元App會員｜無早餐優惠｜官網限定"]) is False
    assert breakfast_included(["裕元App會員｜早餐專案｜官網限定"]) is True
    assert breakfast_included(["早鳥30天不含早"]) is False
    assert breakfast_included(["官網住宿優惠價-純住宿"]) is False
    assert breakfast_included(["早鳥14天含早"]) is True
    assert cancellation_text(features) == "抵達前免費取消最多 15:00 1 天"


def test_capella_booking_url_contains_official_ids_and_dates():
    url = CapellaScraper().booking_url(date(2026, 8, 29), date(2026, 8, 30), 2)
    assert "Hotel=47696" in url
    assert "Chain=21430" in url
    assert "arrive=2026-08-29" in url
    assert "adult=2" in url


def test_capella_visible_total_is_tax_inclusive():
    assert CapellaScraper.displayed_total_tax_inclusion == TaxInclusion.INCLUDED


def test_breakfast_exclusions_mask_positive_substrings():
    for label in ("未含早餐", "不包含早餐", "No breakfast included", "Breakfast is not included", "Room-only"):
        assert breakfast_included([label]) is False


def test_breakfast_conflicting_or_incomplete_evidence_is_unknown():
    assert breakfast_included(["純住宿", "含早餐"]) is None
    assert breakfast_included(["Room only / With breakfast"]) is None
    assert breakfast_included(["Breakfast", "Included parking"]) is None
    assert breakfast_included(["早餐可加購"]) is None


def test_synxis_size_prefers_explicit_metric_area():
    assert parse_room_size("2 guests • 517 sq ft / 48 m²") == Decimal("48")
    assert parse_room_size("14坪 / 46.5 平方公尺") == Decimal("46.5")
    assert parse_room_size("48 Sq. M / 517 ft²") == Decimal("48")


def test_synxis_size_does_not_guess_metric_area():
    for label in ("517 sq ft", "2 guests", "48–55 m²", "0 sqm", "unknown"):
        assert parse_room_size(label) is None
