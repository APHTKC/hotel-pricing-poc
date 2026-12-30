import hashlib
import json
import logging
import re
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from urllib.parse import urlencode

from services.timezones import booking_lead_days
from app.models import Hotel, RateObservation, ScrapeStatus, TaxInclusion
from scrapers.adapters.capella import CapellaScraper, breakfast_included, parse_room_size
from services.fx import published_rate_to_twd


PROPERTIES = {
    "shangrila_taipei": {
        "slug": "taipei/fareasternplazashangrila",
        "hotel": "Shangri-La Far Eastern, Taipei",
        "code": "TPE",
        "city": "Taipei",
    },
    "shangrila_tainan": {
        "slug": "tainan/fareasternplazashangrila",
        "hotel": "Shangri-La Far Eastern, Tainan",
        "code": "SLTN",
        "city": "Tainan",
    },
}


def is_public_cash_rate(member_rate: str | None) -> bool:
    """Exclude signed-in Circle discounts while retaining public cash offers."""
    return not bool((member_rate or "").strip())


def display_currency(header_text: str) -> str:
    """Read explicit currency labels without borrowing a later cancellation fee."""
    for line in header_text.upper().splitlines():
        codes = re.findall(r"(?<![A-Z])(NTD|TWD|USD|JPY|NT\s*\$|US\s*\$|JP\s*¥)(?![A-Z])", line)
        if codes:
            aliases = {"NTD": "TWD", "NT$": "TWD", "US$": "USD", "JP¥": "JPY"}
            normalized = ["".join(code.split()) for code in codes]
            currencies = {aliases.get(code, code) for code in normalized}
            if len(currencies) == 1:
                return currencies.pop()
            break
        if re.search(r"[\d$¥]", line):
            break
    raise ValueError("Shangri-La display currency could not be identified")


def resolve_display_currency(price_text: str, total_price: Decimal) -> str:
    """A numeric amount cannot identify its denomination."""
    if not total_price.is_finite() or total_price <= 0:
        raise ValueError("Invalid Shangri-La total")
    return display_currency(price_text)


class ShangriLaScraper(CapellaScraper):
    """Live candidate adapter for Shangri-La Far Eastern, Taipei.

    The official result page exposes room, plan, pre-tax price and tax-inclusive
    price as structured DOM attributes. Only rates available without membership
    are collected.
    """

    diagnostic_name = "Shangri-La"

    def booking_url(
        self, check_in: date, check_out: date, adults: int,
        hotel_id: str = "shangrila_taipei",
    ) -> str:
        if hotel_id not in PROPERTIES:
            raise ValueError(f"ShangriLaScraper does not support {hotel_id}")
        prop = PROPERTIES[hotel_id]
        query = urlencode({
            "hotel": prop["hotel"],
            "hotelCode": prop["code"],
            "timeZone": "+8",
            "city": prop["city"],
            "cityEn": prop["city"],
            "checkInDate": check_in.isoformat(),
            "checkOutDate": check_out.isoformat(),
            "rooms": json.dumps([{"adultNum": adults, "childNum": 0}], separators=(",", ":")),
            "confirmationNo": "",
            "specialCode": "",
            "specialCodeType": "",
            "country": "",
            "specialCodeToken": "",
            "flexible": "false",
            "roomClassCodeList": "",
        })
        return (
            f"https://www.shangri-la.com/en/{prop['slug']}/"
            f"reservations/select-room-rate/?{query}"
        )

    async def fetch_rates(
        self, hotel: Hotel, check_in: date, check_out: date, adults: int = 2
    ) -> list[RateObservation]:
        if hotel.id not in PROPERTIES:
            raise ValueError(f"ShangriLaScraper does not support {hotel.id}")
        source_url = self.booking_url(check_in, check_out, adults, hotel.id)
        queried_at = datetime.now(UTC)
        page = await self._page()
        try:
            await self._open_booking_page(page, source_url)
            # A hidden rate card can precede the displayed booking results.
            await page.locator(".js-room-item .room-price-item:visible").first.wait_for()
            return await self._collect_rates(
                page, hotel, check_in, check_out, adults, queried_at, source_url,
            )
        finally:
            await page.close()

    async def _collect_rates(
        self, page, hotel: Hotel, check_in: date, check_out: date, adults: int,
        queried_at: datetime, source_url: str,
    ) -> list[RateObservation]:
        observations: list[RateObservation] = []
        rejected = 0
        rooms = page.locator(".js-room-item")
        for room_index in range(await rooms.count()):
            room = rooms.nth(room_index)
            room_name = (await room.get_attribute("data-room-name-en") or "").strip()
            room_code = await room.get_attribute("data-room-code")
            size_locator = room.locator(".room-basic .facilities li").first
            room_size = parse_room_size(await size_locator.inner_text()) if await size_locator.count() else None
            rates = room.locator(".room-price-item:visible")
            for rate_index in range(await rates.count()):
                rate = rates.nth(rate_index)
                if not is_public_cash_rate(await rate.get_attribute("data-member-rate")):
                    continue
                price_node = rate.locator(".price-book-num-curr .number").first
                if not await price_node.count():
                    continue
                before_raw = await price_node.get_attribute("data-price-without-tax")
                total_raw = await price_node.get_attribute("data-price-with-tax")
                if not before_raw or not total_raw:
                    continue
                rate_text = await rate.inner_text()
                price_text = await rate.locator(".price-book-num-curr").first.inner_text()
                try:
                    before_tax = Decimal(before_raw.replace(",", ""))
                    total_price = Decimal(total_raw.replace(",", ""))
                    currency = resolve_display_currency(price_text, total_price)
                    if not before_tax.is_finite() or not 0 < before_tax <= total_price:
                        raise ValueError("Invalid pre-tax amount")
                except (ValueError, InvalidOperation):
                    rejected += 1
                    continue
                fx_rate_to_twd = published_rate_to_twd(currency)
                plan_name = (await rate.locator(".js-room-price-title-text").first.inner_text()).strip()
                cancellation_node = rate.locator(".js-info-tips-content").first
                cancellation = (
                    " ".join((await cancellation_node.inner_text()).split())
                    if await cancellation_node.count() else None
                )
                breakfast_text = " ".join(filter(None, (
                    await rate.get_attribute("data-breakfast-tag-filter"),
                    rate_text,
                )))
                rate_code = await rate.get_attribute("data-rate-code")
                bed_name = await rate.get_attribute("data-bed-name")
                rate_room_code = await rate.get_attribute("data-room-type-code")
                displayed_room_name = f"{room_name} {bed_name}".strip()
                key = ":".join((hotel.id, check_in.isoformat(), rate_room_code or room_code or room_name,
                                rate_code or plan_name, queried_at.isoformat()))
                observations.append(RateObservation(
                    observation_id=hashlib.sha256(key.encode()).hexdigest()[:24],
                    queried_at=queried_at, check_in=check_in, check_out=check_out,
                    lead_days=booking_lead_days(check_in, queried_at, hotel.timezone),
                    nights=(check_out - check_in).days, adults=adults,
                    hotel_id=hotel.id, hotel_name=hotel.name, city=hotel.city,
                    room_type_code=rate_room_code or room_code,
                    room_type_name=displayed_room_name, room_size_sqm=room_size,
                    rate_plan_code=rate_code, rate_plan_name=plan_name,
                    breakfast_included=breakfast_included([breakfast_text]),
                    cancellation_policy=cancellation, price_before_tax=before_tax,
                    tax_inclusion=TaxInclusion.INCLUDED, total_price=total_price,
                    currency=currency, source_url=source_url, status=ScrapeStatus.LIVE,
                    fx_rate_to_twd=fx_rate_to_twd,
                ))
        if rejected:
            message = f"Shangri-La rejected {rejected} invalid or ambiguous price cards"
            if not observations:
                raise ValueError(message)
            logging.getLogger(__name__).warning("%s for %s", message, hotel.id)
        return observations
