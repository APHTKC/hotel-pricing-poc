import asyncio
import json
import os
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode, urlsplit

from playwright.async_api import Error as PlaywrightError, async_playwright

from services.timezones import local_date_at, utc_now


PROPERTY_CODE = os.getenv("MARRIOTT_PROPERTY_CODE", "TPEWH")
HOTEL_NAME = os.getenv("MARRIOTT_HOTEL_NAME", "W Taipei")
ARTIFACT_SLUG = os.getenv("MARRIOTT_ARTIFACT_SLUG", "w")
BASE_URL = "https://www.marriott.com/en-us/reservation/availability.mi"


def booking_url(check_in: date, check_out: date) -> str:
    query = urlencode(
        {
            "propertyCode": PROPERTY_CODE,
            "isSearch": "false",
            "fromDate": check_in.strftime("%m/%d/%Y"),
            "toDate": check_out.strftime("%m/%d/%Y"),
            "numberOfRooms": 1,
            "numberOfGuests": 2,
            "useRewardsPoints": "false",
        }
    )
    return f"{BASE_URL}?{query}"


HOTEL_IDS = {
    "TPEWH": "w_taipei",
    "KHHMC": "kaohsiung_marriott",
    "TPEHS": "sheraton_hsinchu",
}


def page_status(title: str, body: str) -> str:
    text = f"{title}\n{body}".casefold()
    if re.search(r"access denied|request rejected|akamai|cloudflare|captcha|verify you are human|just a moment|存取遭拒|驗證碼", text):
        return "access_blocked"
    if re.search(r"sign in to continue|login required|please log in|請先登入", text):
        return "login_required"
    if not body.strip():
        return "empty_shell"
    # A destination directory shows unrelated nightly minimums with View Rates links.
    if re.search(r"lowest\s+regular\s+rates\s+for", body, re.I) and re.search(r"view\s+details", body, re.I):
        return "destination_listing"
    if not re.search(r"view rates|rate details|查看房價|房價詳情", body, re.I):
        return "no_product"
    return "unverified_rate_page"


async def inspect_booking(page, queried_at: datetime) -> dict:
    """One public navigation. Never submit a form or turn page text into a quote."""
    arrival = local_date_at(queried_at, "Asia/Taipei") + timedelta(days=1)
    departure = arrival + timedelta(days=1)
    target = booking_url(arrival, departure)
    report = {
        "hotel_id": HOTEL_IDS[PROPERTY_CODE],
        "hotel_name": HOTEL_NAME,
        "property_code": PROPERTY_CODE,
        "source_type": "official",
        "requested_url": target,
        "queried_at": queried_at.isoformat(),
        "check_in": arrival.isoformat(),
        "check_out": departure.isoformat(),
        "adults": 2,
        "rooms": 1,
        "http_status": None,
        "verified_quote_rows": 0,
        "retry_policy": "wait_for_changed_booking_flow",
    }
    try:
        response = await page.goto(target, wait_until="domcontentloaded", timeout=15_000)
        if response is None:
            return dict(report, status="no_response")
        report["http_status"] = response.status
        if response.status >= 400:
            return dict(report, status="http_blocked" if response.status in (401, 403, 429) else "http_error")
        title = await page.title()
        status = page_status(title, "")
        if status == "empty_shell":
            body = await page.locator("body").inner_text(timeout=2_000)
            status = page_status(title, body)
            if status == "unverified_rate_page" and "/destinations/" in urlsplit(page.url).path:
                status = "destination_listing"
            if status == "unverified_rate_page":
                report["body_preview"] = " ".join(body.split())[:8000]
        return dict(report, status=status)
    except PlaywrightError as exc:
        return dict(report, status="browser_error", error_type=type(exc).__name__)


async def main() -> None:
    artifact_dir = Path("artifacts")
    artifact_dir.mkdir(exist_ok=True)
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch()
        try:
            page = await browser.new_page(locale="en-US", timezone_id="Asia/Taipei")
            report = await inspect_booking(page, utc_now())
        finally:
            await browser.close()
    payload = json.dumps(report, ensure_ascii=False, indent=2)
    (artifact_dir / f"{ARTIFACT_SLUG}-probe.json").write_text(payload + "\n", encoding="utf-8")
    print(report["hotel_id"], report["status"], report["http_status"])


if __name__ == "__main__":
    asyncio.run(main())
