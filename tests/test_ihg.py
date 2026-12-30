from datetime import date

import pytest

from app.models import Hotel, TaxInclusion
from decimal import Decimal

from scrapers.adapters.ihg import (
    IHGScraper,
    rate_details_pattern,
    blocked_status_code,
    ihg_month,
    included_total_fields,
    parse_rate_card,
)


def test_ihg_month_is_zero_based():
    assert ihg_month(date(2026, 9, 10)) == "082026"


def test_regent_booking_url():
    hotel = Hotel(id="regent_taipei", name="Regent Taipei", short_name="Regent", city="Taipei", country="TW", booking_url="https://example.com", adapter="ihg")
    url = IHGScraper().booking_url(hotel, date(2026, 10, 9), date(2026, 10, 10), 2)
    assert "qSlH=TPERG" in url and "qAdlt=2" in url and "qDest=" in url
    assert "qCiD=09" in url and "qCiMy=092026" in url


def test_intercontinental_booking_urls():
    taipei = Hotel(id="intercontinental_taipei", name="InterContinental Taipei", short_name="IC Taipei", city="Taipei", country="TW", booking_url="https://example.com", adapter="ihg")
    taichung = Hotel(id="intercontinental_taichung", name="InterContinental Taichung", short_name="IC Taichung", city="Taichung", country="TW", booking_url="https://example.com", adapter="ihg")
    kaohsiung = Hotel(id="intercontinental_kaohsiung", name="InterContinental Kaohsiung", short_name="IC Kaohsiung", city="Kaohsiung", country="TW", booking_url="https://example.com", adapter="ihg")
    scraper = IHGScraper()
    taipei_url = scraper.booking_url(taipei, date(2026, 11, 12), date(2026, 11, 13), 2)
    taichung_url = scraper.booking_url(taichung, date(2026, 10, 11), date(2026, 10, 12), 2)
    kaohsiung_url = scraper.booking_url(kaohsiung, date(2026, 10, 11), date(2026, 10, 12), 2)
    assert "/hotels/tw/zh/find-hotels/select-roomrate?" in taipei_url
    assert "qSlH=TPEPI" in taipei_url and "qSHBrC=IC" in taipei_url
    assert "qCiD=12" in taipei_url and "qCiMy=102026" in taipei_url
    assert "%E8%87%BA%E5%8C%97%E6%B4%B2%E9%9A%9B%E9%85%92%E5%BA%97" in taipei_url
    assert "/hotels/tw/zh/find-hotels/select-roomrate?" in taichung_url
    assert "qSlH=RMQTT" in taichung_url and "qAkamaiCC=TW" in taichung_url
    assert "qSHBrC=IC" in taichung_url and "qCiMy=092026" in taichung_url
    assert "qAAR=6CBARC" in taichung_url and "qpMn=0" in taichung_url
    assert "%E8%87%BA%E4%B8%AD%E5%8B%A4%E7%BE%8E%E6%B4%B2%E9%9A%9B%E9%85%92%E5%BA%97" in taichung_url
    assert "/hotels/tw/zh/find-hotels/hotel/rooms?" in kaohsiung_url
    assert "qSlH=KHHKT" in kaohsiung_url and "Kaohsiung" in kaohsiung_url
    assert "qIta=99618783" in kaohsiung_url and "qSmP=1" in kaohsiung_url
    assert "qAkamaiCC=TW" in kaohsiung_url


def test_parse_current_ihg_rate_card():
    result = parse_rate_card(
        "Best Flexible With Breakfast\nFully refundable before Oct 13, 2026\n"
        "No prepayment needed - pay at the property\nDaily Breakfast Included\n"
        "10,589\nTWD\nper night\nSelect"
    )
    assert result == (
        "Best Flexible With Breakfast",
        Decimal("10589"),
        True,
        "Fully refundable before Oct 13, 2026 No prepayment needed - pay at the property Daily Breakfast Included",
    )


def test_included_total_does_not_invent_ihg_tax_or_service_split():
    fields = included_total_fields(Decimal("10589"))

    assert fields == {
        "price_before_tax": None,
        "service_charge": None,
        "tax": None,
        "tax_inclusion": TaxInclusion.INCLUDED,
        "total_price": Decimal("10589"),
    }


def test_ihg_access_denied_is_classified_as_blocked_without_waiting_for_rates():
    assert blocked_status_code(403, "") == 403
    assert blocked_status_code(200, "Access Denied") == 403
    assert blocked_status_code(200, "Select your room") is None


@pytest.mark.parametrize("price", ["NT$10,589", "10,589 TWD", "TWD 10589.00"])
def test_ihg_localized_price_ignores_unrelated_numeric_line(price):
    assert parse_rate_card(f"彈性房價\n含早餐\n2\n{price}\n每晚") == (
        "彈性房價", Decimal("10589"), True, "含早餐 2",
    )


@pytest.mark.parametrize("price", [
    "2\n新臺幣\n10589", "10,58\nTWD", "0 TWD", "$10589", "USD 300", "300 USD\n10589 TWD",
    "12000 TWD\n10589 TWD", "NT$ 10589 起", "10589", "10,589.999 TWD",
])
def test_ihg_rejects_ambiguous_or_invalid_amounts(price):
    assert parse_rate_card(f"彈性房價\n{price}\n每晚") is None


def test_ihg_localized_details_match_only_current_room_or_generic_label():
    pattern = rate_details_pattern("經典客房 (雙床)")
    assert pattern.fullmatch("查看經典客房 (雙床) 的房價詳情")
    assert pattern.fullmatch("房價詳細資訊")
    assert pattern.fullmatch("Rate details for 經典客房 (雙床)")
    assert not pattern.fullmatch("查看經典客房 (大床) 的房價詳情")
    assert not pattern.fullmatch("查看房價")


def test_ihg_currency_on_its_own_line_before_amount():
    assert parse_rate_card("純住宿\n新臺幣\n10589\n每晚") == ("純住宿", Decimal("10589"), False, "")
