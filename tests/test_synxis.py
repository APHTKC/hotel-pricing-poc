import asyncio
from datetime import UTC, date, datetime
from unittest.mock import AsyncMock, MagicMock
from decimal import Decimal

import pytest

from scrapers.adapters.synxis import (
    SynxisScraper,
    booking_url,
    room_size,
    split_tax_inclusive_total,
    tax_components,
)

def test_tax_components_match_public_synxis_total():
    assert tax_components(Decimal("4450")) == (Decimal("445"), Decimal("245"), Decimal("5140"))


def test_jr_east_booking_url_uses_official_property_ids():
    url = booking_url(
        "hotel_metropolitan_premier_taipei",
        date(2026, 10, 17),
        date(2026, 10, 18),
    )
    assert "chain=10197" in url
    assert "hotel=99659" in url


def test_mitsui_garden_booking_url_uses_official_property_ids():
    url = booking_url(
        "mitsui_garden_taipei_zhongxiao",
        date(2026, 11, 5),
        date(2026, 11, 6),
    )
    assert "chain=26262" in url
    assert "hotel=31000" in url


def test_mitsui_room_size_falls_back_to_verified_official_profile():
    assert room_size("mitsui_garden_taipei_zhongxiao", "精緻雙床套房") == Decimal("60.4")
    assert room_size("mitsui_garden_taipei_zhongxiao", "標準大床房 - Queen（禁菸）") == Decimal("22.7")
    assert room_size("mitsui_garden_taipei_zhongxiao", "豪華景隅雙床房（禁菸）") == Decimal("35.3")
    assert room_size("mitsui_garden_taipei_zhongxiao", "小型套房（禁菸）") == Decimal("60.4")
    assert room_size("mitsui_garden_taipei_zhongxiao", "Unknown room") is None
    assert room_size("mitsui_garden_taipei_zhongxiao", "Unknown room", "30.5 m²") == Decimal("30.5")


def test_tax_inclusive_synxis_total_is_not_added_twice():
    base, service, tax = split_tax_inclusive_total(Decimal("10890"))
    assert base + service + tax == Decimal("10890")


def test_mitsui_live_room_aliases_use_existing_property_evidence_only():
    hotel = "mitsui_garden_taipei_zhongxiao"
    sweets = "好饗甜甜 ～Sweets～"
    assert room_size(hotel, sweets) == Decimal("30.9")
    assert room_size(hotel, "露臺大床房 - Queen（禁菸）") == Decimal("21.0")
    assert room_size("other", sweets) is None
    assert room_size(hotel, sweets + "套裝") is None


def test_mitsui_connecting_room_does_not_inherit_one_component_area():
    hotel = "mitsui_garden_taipei_zhongxiao"
    package = "連通無菸房（此房型為2間豪華雙床房）"
    assert room_size(hotel, package) is None
    assert room_size(hotel, package, "61.5 m²") == Decimal("61.5")
    assert room_size(hotel, "豪華雙床房（禁菸）") == Decimal("30.0")


@pytest.mark.parametrize("hour, lead", [(15, 7), (16, 6)])
def test_synxis_sibling_offer_cannot_supply_breakfast_or_cancellation(hour, lead):
    from config.loader import load_hotels

    hotel = next(h for h in load_hotels() if h.id == "mitsui_garden_taipei_zhongxiao")
    page = MagicMock()
    rooms = page.locator.return_value
    rooms.count = AsyncMock(return_value=1)
    room = rooms.nth.return_value
    room.inner_text = AsyncMock(return_value="基本房價 其他方案含早餐 抵達前 3 天可免費取消")

    def node(text, code=None):
        item = MagicMock()
        item.first = item
        item.inner_text = AsyncMock(return_value=text)
        item.get_attribute = AsyncMock(return_value=code)
        item.count = AsyncMock(return_value=1)
        return item

    rate = node("基本房價", "BAR")
    rate.locator.side_effect = {"h3": node("基本房價"), "[data-testid='regular-price']:visible": node("5000")}.__getitem__
    sibling = node("含早餐 抵達前 3 天可免費取消", "BFAST")
    sibling.locator.side_effect = {"h3": node("含早餐"), "[data-testid='regular-price']:visible": node("5800")}.__getitem__
    rates = MagicMock()
    rates.all = AsyncMock(return_value=[rate, sibling, rate])
    room.locator.side_effect = {
        "[data-room-code]": node("", "TW"), "h2": node("精緻雙床房"),
        "[class*='roomsize_size']": node("25.1 m²"), "[data-rate-code]:visible:has([data-testid='regular-price']:visible)": rates,
    }.__getitem__

    def collect():
        return asyncio.run(SynxisScraper()._collect(
            page, hotel, date(2027, 1, 3), date(2027, 1, 4), 2,
            datetime(2026, 12, 27, hour, tzinfo=UTC), "https://be.synxis.com/",
        ))

    offer, other = collect()
    assert other.rate_plan_code == "BFAST" and other.total_price == Decimal("5800")
    assert other.breakfast_included is True
    assert other.cancellation_policy == "抵達前 3 天可免費取消"
    assert other.observation_id != offer.observation_id
    assert offer.lead_days == lead
    assert offer.breakfast_included is None
    assert offer.cancellation_policy is None
    rate.inner_text.return_value = "基本房價 不含早餐 抵達前 2 天可免費取消"
    offer, other = collect()
    assert offer.breakfast_included is False
    assert offer.cancellation_policy == "抵達前 2 天可免費取消"

    sibling.get_attribute.return_value = "BAR"
    with pytest.raises(ValueError, match="Conflicting"):
        collect()
    sibling.get_attribute.return_value = "BFAST"
    sibling.locator("[data-testid='regular-price']:visible").inner_text.return_value = "2 rooms"
    assert collect() == [offer]


def test_synxis_requires_metric_evidence_before_overriding_profile():
    hotel = "mitsui_garden_taipei_zhongxiao"
    name = "精緻雙床房（禁菸）"
    assert room_size(hotel, name, "2 beds • 350 sq ft / 32.5 m²") == Decimal("32.5")
    assert room_size(hotel, name, "270 sq ft") == Decimal("25.1")
    for label in ("350 sq ft", "2 beds", "30–35 ㎡", "0 平方公尺", "12 坪"):
        assert room_size(hotel, "Unknown room", label) is None

@pytest.mark.parametrize("stage", ["browser", "navigation", "room_cards", "offer_details", "price", "price_wait"])
def test_synxis_failure_stage_survives_health_reload(tmp_path, stage):
    from config.loader import load_hotels
    from services.adapter_health import AdapterHealthStore

    hotel = next(h for h in load_hotels() if h.id == "mitsui_garden_taipei_zhongxiao")
    scraper = SynxisScraper()
    page = MagicMock()
    page.close = AsyncMock()
    scraper._page = AsyncMock(return_value=page)
    page.goto = AsyncMock(return_value=MagicMock(status=403 if stage == "navigation" else 200))
    rooms = page.locator.return_value
    rooms.first.wait_for = AsyncMock()
    rooms.locator.return_value.first.wait_for = AsyncMock()
    if stage == "browser":
        scraper._page.side_effect = TimeoutError("browser")
    elif stage == "room_cards":
        rooms.first.wait_for.side_effect = TimeoutError("rooms")
    elif stage == "price_wait":
        rooms.locator.return_value.first.wait_for.side_effect = TimeoutError("no visible price")
    elif stage == "offer_details":
        scraper._collect = AsyncMock(side_effect=TimeoutError("offer"))
    elif stage == "price":
        rooms.count = AsyncMock(return_value=1)
        node = rooms.nth.return_value.locator.return_value.first
        rooms.nth.return_value.locator.return_value.all = AsyncMock(return_value=[node])
        node.get_attribute = AsyncMock(return_value="code")
        node.inner_text = AsyncMock(return_value="room")
        node.count = AsyncMock(return_value=1)
        node.locator.return_value.first.inner_text = AsyncMock(side_effect=["BAR", "2 rooms"])

    with pytest.raises((TimeoutError, RuntimeError, ValueError)) as caught:
        asyncio.run(scraper.fetch_rates(hotel, date(2027, 1, 3), date(2027, 1, 4)))
    assert page.goto.await_count == page.close.await_count == int(stage != "browser")
    path = tmp_path / "health.json"
    health = AdapterHealthStore(path, tmp_path)
    now = datetime(2027, 1, 2, tzinfo=UTC)
    cooldown = health.record_failure("synxis", hotel.id, caught.value, 100, now=now, lead_days=1)
    assert (cooldown is not None) == (stage == "navigation")
    health.save()
    record = AdapterHealthStore(path, tmp_path).data["adapters"]["synxis:" + hotel.id]
    if stage == "price_wait":
        stage = "price"
    assert record["daily"]["2027-01-02"]["failure_stages_by_lead_days"] == {"1": {stage: 1}}
    assert record["last_failure_http_status"] == (403 if stage == "navigation" else None)
