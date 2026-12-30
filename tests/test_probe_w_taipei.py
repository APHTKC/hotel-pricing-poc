import asyncio
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from urllib.parse import parse_qs, urlsplit

import pytest
from playwright.async_api import TimeoutError as BrowserTimeout

from scripts import probe_w_taipei as probe


NOW = datetime(2026, 12, 30, 16, tzinfo=UTC)


@pytest.mark.parametrize("response, expected", [
    (None, "no_response"),
    (SimpleNamespace(status=403), "http_blocked"),
    (SimpleNamespace(status=429), "http_blocked"),
    (SimpleNamespace(status=503), "http_error"),
    (BrowserTimeout("private details"), "browser_error"),
])
def test_stop_before_interaction_on_failed_navigation(response, expected):
    page = SimpleNamespace(goto=AsyncMock(side_effect=[response]))
    report = asyncio.run(probe.inspect_booking(page, NOW))
    page.goto.assert_awaited_once()
    assert report["status"] == expected
    assert report["verified_quote_rows"] == 0
    assert "private details" not in str(report)


@pytest.mark.parametrize("title, body, expected", [
    ("Access Denied", "View rates", "access_blocked"),
    ("", "Cloudflare", "access_blocked"),
    ("", "Akamai", "access_blocked"),
    ("", "Sign in to continue", "login_required"),
    ("", "  ", "empty_shell"),
    ("", "Lowest Regular Rates for Fri, Jan 29\nView Details\n9,000 TWD / night\nView Rates", "destination_listing"),
    ("", "Cloudflare Lowest Regular Rates for Friday View Details View Rates", "access_blocked"),
    ("", "Find Hotels", "no_product"),
    ("", "View Rates TWD 10,000", "unverified_rate_page"),
])
def test_diagnostic_never_clicks_or_promotes_page_to_quote(title, body, expected):
    text = AsyncMock(return_value=body)
    page = SimpleNamespace(
        url=probe.BASE_URL,
        goto=AsyncMock(return_value=SimpleNamespace(status=200)),
        title=AsyncMock(return_value=title),
        locator=Mock(return_value=SimpleNamespace(inner_text=text)),
    )
    report = asyncio.run(probe.inspect_booking(page, NOW))
    assert report["status"] == expected
    assert report["verified_quote_rows"] == 0
    if title:
        text.assert_not_awaited()
    if expected != "unverified_rate_page":
        assert "body_preview" not in report


@pytest.mark.parametrize("code, hotel_id", [
    ("TPEWH", "w_taipei"), ("TPEHS", "sheraton_hsinchu"), ("KHHMC", "kaohsiung_marriott"),
])
def test_probe_uses_taipei_tomorrow_across_year_boundary(monkeypatch, code, hotel_id):
    monkeypatch.setattr(probe, "PROPERTY_CODE", code)
    page = SimpleNamespace(goto=AsyncMock(return_value=None))
    report = asyncio.run(probe.inspect_booking(page, NOW))
    query = parse_qs(urlsplit(page.goto.await_args.args[0]).query)
    assert report["hotel_id"] == hotel_id
    assert query["propertyCode"] == [code]
    assert query["fromDate"] == ["01/01/2027"]
    assert query["toDate"] == ["01/02/2027"]
    assert report["check_in"] == "2027-01-01"
    assert report["check_out"] == "2027-01-02"


def test_destination_redirect_does_not_save_other_hotels_as_property_preview():
    page = SimpleNamespace(
        url="https://www.marriott.com/en-us/destinations/china/taiwan.mi?pg=2",
        goto=AsyncMock(return_value=SimpleNamespace(status=200)),
        title=AsyncMock(return_value="Hotels in Taiwan"),
        locator=Mock(return_value=SimpleNamespace(inner_text=AsyncMock(return_value="View Rates TWD 9,000"))),
    )
    report = asyncio.run(probe.inspect_booking(page, NOW))
    page.goto.assert_awaited_once()
    assert report["status"] == "destination_listing"
    assert "body_preview" not in report
    assert report["verified_quote_rows"] == 0
