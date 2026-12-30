import asyncio
from datetime import UTC, date, datetime
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from scrapers.adapters.shangrila import (
    ShangriLaScraper,
    display_currency,
    is_public_cash_rate,
    resolve_display_currency,
)


def test_shangrila_booking_url_contains_hotel_and_dates():
    url = ShangriLaScraper().booking_url(date(2026, 10, 7), date(2026, 10, 8), 2)
    assert "hotelCode=TPE" in url
    assert "checkInDate=2026-10-07" in url
    assert "checkOutDate=2026-10-08" in url
    assert "%22adultNum%22%3A2" in url


def test_tainan_shangrila_booking_url_uses_official_property_code():
    url = ShangriLaScraper().booking_url(
        date(2026, 10, 21), date(2026, 10, 22), 2, "shangrila_tainan"
    )
    assert "/en/tainan/fareasternplazashangrila/" in url
    assert "hotelCode=SLTN" in url
    assert "city=Tainan" in url


def test_shangrila_keeps_only_public_rates():
    assert is_public_cash_rate("") is True
    assert is_public_cash_rate(None) is True
    assert is_public_cash_rate("Member Rate") is False


def test_shangrila_detects_visitor_currency():
    assert display_currency("English\nNTD\nSelect a Hotel") == "TWD"
    assert display_currency("English\nUSD\nSelect a Hotel") == "USD"
    assert display_currency("USD 303\nCancellation fee NTD 10,000") == "USD"
    assert display_currency("NT$ 12,960") == "TWD"
    assert display_currency("US$ 303") == "USD"
    assert display_currency("JP¥ 45,000") == "JPY"


@pytest.mark.parametrize("label", ["303", "12,960", "$303", "¥45,000", "HK$ 303", "CAD 500",
                                   "303\nCancellation fee NTD 10,000", "USD 300 / TWD 9,000"])
def test_shangrila_rejects_ambiguous_currency_at_any_price(label):
    for amount in ("303", "3000", "12960"):
        with pytest.raises(ValueError):
            resolve_display_currency(label, Decimal(amount))


@pytest.mark.parametrize("amount", ["0", "-1", "NaN", "Infinity"])
def test_shangrila_invalid_totals_are_never_live(amount):
    with pytest.raises(ValueError):
        resolve_display_currency("TWD", Decimal(amount))


def test_shangrila_waits_for_first_visible_rate_in_a_room(monkeypatch):
    scraper = ShangriLaScraper()
    visible_rates = Mock(first=Mock(wait_for=AsyncMock()))
    page = Mock(goto=AsyncMock(), close=AsyncMock(), locator=Mock(return_value=visible_rates))
    collect = AsyncMock(return_value=[])
    monkeypatch.setattr(scraper, "_page", AsyncMock(return_value=page))
    monkeypatch.setattr(scraper, "_collect_rates", collect)

    hotel = SimpleNamespace(id="shangrila_taipei")
    assert asyncio.run(scraper.fetch_rates(hotel, date(2026, 12, 10), date(2026, 12, 11))) == []

    page.locator.assert_called_once_with(".js-room-item .room-price-item:visible")
    visible_rates.first.wait_for.assert_awaited_once()
    collect.assert_awaited_once()
    page.close.assert_awaited_once()


@pytest.mark.parametrize("second_label", ["NT$ 11,550", "11,550"])
def test_shangrila_preserves_labelled_offers_without_inventing_fee_split(second_label):
    def node(text):
        return Mock(first=Mock(count=AsyncMock(return_value=1), inner_text=AsyncMock(return_value=text)))

    def card(label):
        price = node(label)
        price.first.get_attribute = AsyncMock(side_effect=["10000", "11550"])
        rate = Mock(inner_text=AsyncMock(return_value="Room only"))
        rate.get_attribute = AsyncMock(side_effect=lambda key: {"data-rate-code": "BAR", "data-bed-name": "King"}.get(key))
        rate.locator.side_effect = lambda selector: price if selector.startswith(".price-book") else node("Room only")
        return rate

    rates = Mock(count=AsyncMock(return_value=2), nth=Mock(side_effect=[card("11,550"), card(second_label)]))
    room = Mock(get_attribute=AsyncMock(side_effect=["Deluxe", "DX"]))
    room.locator.side_effect = {".room-basic .facilities li": node("45 sqm"), ".room-price-item:visible": rates}.__getitem__
    page = Mock(locator=Mock(return_value=Mock(count=AsyncMock(return_value=1), nth=Mock(return_value=room))))
    hotel = SimpleNamespace(id="shangrila_taipei", name="Shangri-La", city="Taipei", timezone="Asia/Taipei")
    task = ShangriLaScraper()._collect_rates(
        page, hotel, date(2027, 1, 1), date(2027, 1, 2), 2, datetime(2026, 12, 30, tzinfo=UTC),
        "https://www.shangri-la.com/",
    )
    if second_label == "11,550":
        with pytest.raises(ValueError, match="rejected 2"):
            asyncio.run(task)
        return
    row, = asyncio.run(task)
    assert row.currency == "TWD" and row.total_price == Decimal("11550")
    assert row.tax_inclusion == "included" and row.price_before_tax == Decimal("10000")
    assert row.service_charge is None and row.tax is None
