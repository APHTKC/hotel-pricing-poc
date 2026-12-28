import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from scrapers.adapters.mandarin_oriental import MandarinOrientalScraper
from scrapers.adapters.okura import OkuraScraper
from scrapers.adapters.shangrila import ShangriLaScraper
from scrapers.adapters.gracery import GraceryScraper
from scrapers.adapters.siteminder import SiteMinderScraper
from scrapers.adapters.tripla import TriplaScraper
from scrapers.adapters.grand_hilai import GrandHiLaiScraper
from scrapers.adapters.grand_mayfull import GrandMayfullScraper
from scrapers.adapters.ec_hotel_v4 import ECHotelV4Scraper
from scrapers.adapters.grand_view import GrandViewScraper
from services.adapter_health import status_code_from_exception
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


@pytest.mark.parametrize("status", [403, 429])
@pytest.mark.parametrize("cls, hotel_id", [
    (CapellaScraper, "capella_taipei"),
    (MandarinOrientalScraper, "mo_taipei"),
    (OkuraScraper, "okura_prestige_taipei"),
    (ShangriLaScraper, "shangrila_taipei"),
    (GrandHiLaiScraper, "grand_hilai_taipei"),
    (GrandMayfullScraper, "grand_mayfull_taipei"),
    (ECHotelV4Scraper, "hotel_royal_hsinchu"),
    (GrandViewScraper, "grand_view_resort_beitou"),
    (TriplaScraper, "windsor_taichung"),
    (SiteMinderScraper, "eslite_hotel"),
    (GraceryScraper, "hotel_gracery_taipei"),
])
def test_blocked_navigation_stops_before_rate_lookup(cls, hotel_id, status):
    scraper = cls()
    page = MagicMock()
    page.goto = AsyncMock(return_value=SimpleNamespace(status=status))
    page.close = AsyncMock()
    scraper._page = AsyncMock(return_value=page)
    with pytest.raises(RuntimeError) as caught:
        asyncio.run(scraper.fetch_rates(
            SimpleNamespace(id=hotel_id), date(2027, 1, 1), date(2027, 1, 2)
        ))
    assert status_code_from_exception(caught.value) == status
    page.goto.assert_awaited_once()
    page.get_by_placeholder.assert_not_called()
    page.get_by_role.assert_not_called()
    page.title.assert_not_called()
    page.locator.assert_not_called()
    page.close.assert_awaited_once()


@pytest.mark.parametrize("label, expected", [
    ("朝食付きに変更可能", None), ("朝食付きではありません", None),
    ("朝食付きプラン", True), ("朝食込み", True), ("朝食なし", False),
    ("素泊まり", False), ("朝食は含まれておりません", False),
    ("朝食付き／朝食なし", None), ("朝食は追加料金で利用可能", None),
    ("含早鳥折扣", None), ("不含早鳥優惠", None),
    ("This rate does not come with breakfast", False),
])
def test_official_breakfast_labels_across_languages(label, expected):
    assert breakfast_included([label]) is expected


def test_price_labels_never_concatenate_quantities_or_competing_amounts():
    assert parse_money("TWD 8,000 / 1 night") == Decimal("8000")
    assert parse_money("NT$ 8,000.50 / 1 晚") == Decimal("8000.50")
    for label in ("$9,000 $8,000", "8,000 + 10%", "2 rooms 8,000", "8,00", "10%"):
        with pytest.raises(ValueError):
            parse_money(label)


def test_booking_counts_are_not_prices():
    for label in ("Only 2 rooms left", "1 night", "3 adults", "剩 2 間", "2晚", "大人2名", "1泊"):
        with pytest.raises(ValueError):
            parse_money(label)
    assert parse_money("8,000 / night") == Decimal("8000")
    assert parse_money("每晚 8,000 元") == Decimal("8000")
