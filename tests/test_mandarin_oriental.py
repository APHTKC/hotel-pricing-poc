from datetime import date

from scrapers.adapters.mandarin_oriental import (
    MandarinOrientalScraper,
    is_comparable_public_plan,
)


def test_mo_booking_url_contains_official_ids_and_dates():
    url = MandarinOrientalScraper().booking_url(
        date(2026, 10, 9), date(2026, 10, 10), 2
    )
    assert "Hotel=59555" in url
    assert "Chain=507" in url
    assert "arrive=2026-10-09" in url
    assert "depart=2026-10-10" in url
    assert "currency=TWD" in url


def test_mo_excludes_non_public_member_plans():
    assert is_comparable_public_plan("Best Available Rate") is True
    assert is_comparable_public_plan("Plan Ahead") is True
    assert is_comparable_public_plan("Fans of M.O. Member Rate") is False


def test_mo_requires_explicit_breakfast_terms_in_live_offers():
    import asyncio
    from datetime import UTC, datetime
    from unittest.mock import AsyncMock, MagicMock

    from app.models import Hotel

    hotel = Hotel(id="mo_taipei", name="MO", short_name="MO", city="Taipei",
                  country="TW", booking_url="https://example.com", adapter="test")
    page = MagicMock()
    node = page.locator.return_value
    node.locator.return_value = node
    node.first = node
    node.get_by_role.return_value.count = AsyncMock(return_value=0)
    node.evaluate_all = AsyncMock(side_effect=[["room"], ["a", "b", "c", "d"]])
    node.count = AsyncMock(side_effect=[0, 0, 0, 0, 1, 1])
    node.is_visible = AsyncMock(return_value=True)
    node.get_attribute = AsyncMock(side_effect=["a", "b", "c", "d"])
    node.inner_text = AsyncMock(side_effect=[
        "Deluxe", "Best Available Rate", "TWD 12000", "Plan Ahead", "TWD 10000",
        "Best Available Rate", "Breakfast included", "TWD 13000",
        "Plan Ahead", "Room only", "TWD 11000",
    ])
    scraper = MandarinOrientalScraper()
    scraper._read_cancellation_policy = AsyncMock(return_value=None)
    offers = asyncio.run(scraper._collect_rooms(
        page, hotel, date(2026, 12, 18), date(2026, 12, 19), 2,
        datetime(2026, 12, 17, tzinfo=UTC), hotel.booking_url,
    ))
    assert [offer.breakfast_included for offer in offers] == [None, None, True, False]
