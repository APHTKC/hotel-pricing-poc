import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock
from datetime import date
from decimal import Decimal

import pytest

from services.adapter_health import status_code_from_exception
from app.models import TaxInclusion
from scrapers.adapters.hoshinoya import (
    HoshinoyaScraper,
    booking_url,
    meal_included,
    plan_code,
    room_size,
)


def test_hoshinoya_booking_url():
    url = booking_url(date(2026, 10, 15), date(2026, 10, 16), 2)
    assert "/CH/hotels/0000000503/search?" in url
    assert "checkIn=2026%2F10%2F15" in url
    assert "stay=1" in url and "a=2" in url


def test_hoshinoya_room_and_plan_helpers():
    assert room_size("1〜2位 75㎡ 雙人床") == Decimal("75")
    assert plan_code("/rooms/6/plans/0000000016?stay=1") == "0000000016"
    assert meal_included("基本住宿專案(不含餐)") is False
    assert meal_included("基本住宿專案(含早晚餐)") is True


def test_hoshinoya_visible_total_remains_unknown_without_tax_label():
    assert HoshinoyaScraper.displayed_total_tax_inclusion == TaxInclusion.UNKNOWN


@pytest.mark.parametrize("status", [403, 429])
def test_blocked_room_detail_stops_before_next_room(status):
    scraper = HoshinoyaScraper()
    page = MagicMock()
    scraper._page = AsyncMock(return_value=page)
    page.close = AsyncMock()
    page.goto = AsyncMock(side_effect=[
        SimpleNamespace(status=200), SimpleNamespace(status=status)
    ])
    rooms = page.locator.return_value
    rooms.first.wait_for = AsyncMock()
    rooms.count = AsyncMock(return_value=2)
    room = rooms.nth.return_value
    room.get_attribute = AsyncMock(side_effect=["roomWithPlan1", "roomWithPlan2"])
    room.inner_text = AsyncMock(return_value="75㎡")
    link = room.locator.return_value.first
    link.get_attribute = AsyncMock(side_effect=["/room/1", "/room/2"])
    link.inner_text = AsyncMock(return_value="Twin")

    with pytest.raises(RuntimeError) as caught:
        asyncio.run(scraper.fetch_rates(
            SimpleNamespace(id="hoshinoya_guguan"), date(2027, 1, 1), date(2027, 1, 2)
        ))

    assert status_code_from_exception(caught.value) == status
    assert page.goto.await_count == 2
    assert page.goto.await_args.args[0].endswith("/room/1")
    page.locator.assert_called_once_with("section.room-with-plan")
    page.close.assert_awaited_once()
