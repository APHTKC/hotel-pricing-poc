import hashlib
import logging
import re
from urllib.parse import parse_qs, urlsplit
from datetime import UTC, date, datetime
from decimal import Decimal, ROUND_HALF_UP

from playwright.async_api import TimeoutError as PlaywrightTimeoutError

from services.timezones import booking_lead_days
from app.models import Hotel, RateObservation, ScrapeStatus, TaxInclusion
from scrapers.adapters.capella import CapellaScraper, parse_money


PROPERTIES = {
    "palais_de_chine": {
        "slug": "LDC-PALAIS-TP",
        "plan_code": "82518fbc-b968-44a1-b58d-4fc9734e3a0f",
        "plan_name": "最優惠房價｜不含早餐",
        "cancellation": "入住日前至少 3 天取消或更改可免收取消費",
    },
    "solaria_nishitetsu_taipei": {
        "slug": "SOLARIA-TPXM",
        "plan_code": "a25b928f-1de1-4e85-af69-2b62e246fd25",
        "plan_name": "【年度住房優惠】不含早餐",
        "cancellation": "入住 3 天前取消可全額退款",
        "breakfast_included": False,
    },
    "fleur_de_chine": {
        "slug": "FLEUR-NT",
        "plan_code": "148573a7-09c7-4330-9af6-73d0d11156ac",
        "plan_name": "一泊一食輕旅行專案",
        "cancellation": "入住 14 天前取消可全額退款",
        "breakfast_included": True,
    },
    "united_hotel_taipei": {
        "slug": "UNITED-TP",
        "plan_code": "4351f17b-a94d-4615-b7e1-fa5b9e2c30d4",
        "plan_name": "【年度住房】官網限定-不含早",
        "cancellation": "預定住宿日前第三日以前取消，退還預收約定房價總金額百分之百",
        "breakfast_included": False,
        # The official package states that the displayed amount includes service
        # charges and tax, but does not publish their individual percentages.
        "tax_inclusion": TaxInclusion.INCLUDED,
        "tax_components_verified": False,
    },
    "k_hotel_taipei_changan": {
        "slug": "K-TPCA",
        "plan_code": "2734b789-d6b0-4eac-8963-e742908e4cea",
        "plan_name": "不含早",
        "cancellation": "入住前至少14天取消可全額退款",
        "breakfast_included": False,
        # The official package does not state whether displayed prices include
        # tax or service charges, so both the basis and components stay unknown.
        "tax_inclusion": TaxInclusion.UNKNOWN,
        "tax_components_verified": False,
    },
    "k_hotel_taipei_songjiang": {
        "slug": "K-TPSJ",
        "plan_code": "013df7da-d214-4904-aa73-eda5ac62575d",
        "plan_name": "一般訂房含早餐",
        "cancellation": "入住前至少14天取消可全額退款",
        "breakfast_included": True,
        # The official package explicitly states that prices include tax and
        # service charges, but does not publish their component percentages.
        "tax_inclusion": TaxInclusion.INCLUDED,
        "tax_components_verified": False,
    },
    "tango_hotel_taichung": {
        "slug": "TANGO-TC",
        "plan_code": "fbc0ffb6-f5fa-44df-b2ec-efe74822b2f6",
        "plan_name": "【年度住房】優惠專案",
        "cancellation": "入住14天前取消可全額退款",
        "breakfast_included": True,
        # The official package confirms that prices include service charges
        # and tax, but does not publish their individual percentages.
        "tax_inclusion": TaxInclusion.INCLUDED,
        "tax_components_verified": False,
    },
    "tango_hotel_taipei_jiantan": {
        "slug": "TANGO-TPJT",
        "plan_code": "4e9c7413-136c-40ec-ba0f-4baaab70cc2f",
        "plan_name": "【年度住房】優惠專案",
        "cancellation": "入住14天前取消可全額退款",
        "breakfast_included": True,
        # The official package confirms that prices include service charges
        # and tax, but does not publish their individual percentages.
        "tax_inclusion": TaxInclusion.INCLUDED,
        "tax_components_verified": False,
    },
    "tango_hotel_taipei_xinyi": {
        "slug": "TANGO-TPXY",
        "plan_code": "beaf45ef-4e92-48cd-8244-ecd4a8a934f4",
        "plan_name": "【年度住房】優惠專案",
        "cancellation": "入住14天前取消可全額退款",
        "breakfast_included": True,
        # The official package confirms that prices include service charges
        # and tax, but does not publish their individual percentages.
        "tax_inclusion": TaxInclusion.INCLUDED,
        "tax_components_verified": False,
    },
    "tango_hotel_taipei_nanshi": {
        "slug": "TANGO-TPNS",
        "plan_code": "e93e3c23-51d8-4086-b338-cd48064010fb",
        "plan_name": "【年度住房】優惠專案",
        "cancellation": "入住14天前取消可全額退款",
        "breakfast_included": True,
        # The official package confirms that prices include service charges
        # and tax, but does not publish their individual percentages.
        "tax_inclusion": TaxInclusion.INCLUDED,
        "tax_components_verified": False,
    },
    "tango_hotel_taipei_shilin": {
        "slug": "TANGO-TPSL",
        "plan_code": "8103c234-319d-484f-8792-53c871cc124f",
        "plan_name": "【年度住房】優惠專案",
        "cancellation": "入住14天前取消可全額退款",
        "breakfast_included": True,
        # The official package confirms that prices include service charges
        # and tax, but does not publish their individual percentages.
        "tax_inclusion": TaxInclusion.INCLUDED,
        "tax_components_verified": False,
    },
    "tango_hotel_taipei_fuhsing": {
        "slug": "TANGO-TPFH",
        "plan_code": "70bafbb8-0069-4c3d-80b2-2a177f1073d4",
        "plan_name": "【年度住房】優惠專案",
        "cancellation": "入住14天前取消可全額退款",
        "breakfast_included": True,
        # The official package confirms that prices include service charges
        # and tax, but does not publish their individual percentages.
        "tax_inclusion": TaxInclusion.INCLUDED,
        "tax_components_verified": False,
    },
    "tango_hotel_taipei_linsen": {
        "slug": "TANGO-TPLS",
        "minimum_lead_days": 30,
        "plan_code": "7ee53cc4-7955-482e-aafd-e9bfd3664a5d",
        "plan_name": "早鳥住房專案",
        "cancellation": "入住14天前取消可全額退款",
        "breakfast_included": False,
        # The official package confirms that prices include service charges
        # and tax, but does not publish their individual percentages.
        "tax_inclusion": TaxInclusion.INCLUDED,
        "tax_components_verified": False,
    },
    "tango_hotel_taipei_changan": {
        "slug": "TANGO-TPCA",
        "plan_code": "91eb7239-4c52-49ca-9527-86108843020d",
        "plan_name": "【年度住房】優惠專案",
        "cancellation": "入住14天前取消可全額退款",
        "breakfast_included": True,
        # The official package confirms that prices include service charges
        # and tax, but does not publish their individual percentages.
        "tax_inclusion": TaxInclusion.INCLUDED,
        "tax_components_verified": False,
    },
}


TANGO_SLUGS = {
    "TANGO-TC", "TANGO-TPJT", "TANGO-TPXY", "TANGO-TPNS",
    "TANGO-TPSL", "TANGO-TPFH", "TANGO-TPLS", "TANGO-TPCA",
}


def booking_base(slug: str) -> str:
    host = "tango" if slug in TANGO_SLUGS else "hotel"
    return f"https://{host}.gobooking.com.tw/zh-TW/{slug}/"


async def tango_stay_matches(page, arrival: str, adults: int) -> bool:
    values = await page.evaluate("""() => [
        'ArrivalDate', 'StayNight', 'Rooms[0].StayAdult', 'Rooms[0].StayChild'
    ].map(name => document.getElementsByName(name)[0]?.value)""")
    return values == [arrival, "1", str(adults), "0"]


def parse_room_size(text: str) -> Decimal | None:
    match = re.search(r"(\d+(?:\.\d+)?)\s*(?:平方公尺|平方米)", text)
    if match:
        return Decimal(match.group(1))
    ping = re.search(r"(\d+(?:\.\d+)?)\s*坪", text)
    if ping:
        return (Decimal(ping.group(1)) * Decimal("3.305785")).quantize(
            Decimal("0.01"), rounding=ROUND_HALF_UP
        )
    return None


# The hotel's room page verifies the Deluxe Quad Room area for this Gobooking ID.
# https://www.unitedhotel.com.tw/room/page/10
OFFICIAL_ROOM_SIZES = {
    ("united_hotel_taipei", "5cda07e8-6f26-400c-bae1-ca835c27c962", "豪華四人房"): Decimal("53"),
}


def resolve_room_size(
    hotel_id: str, room_code: str | None, room_name: str, text: str
) -> Decimal | None:
    booked_room_size = parse_room_size(text)
    if booked_room_size is not None:
        return booked_room_size
    return OFFICIAL_ROOM_SIZES.get((hotel_id, room_code, room_name))


def split_tax_inclusive_total(total: Decimal) -> tuple[Decimal, Decimal, Decimal]:
    """Split Gobooking's displayed total into base, 10% service and 5% tax.

    The booking page states that its TWD amount includes 10% service charge and
    5% tax. Tax is calculated on base plus service, so total = base * 1.155.
    """

    whole = Decimal("1")
    base = (total / Decimal("1.155")).quantize(whole, rounding=ROUND_HALF_UP)
    service = (base * Decimal("0.10")).quantize(whole, rounding=ROUND_HALF_UP)
    tax = (Decimal(total) - base - service).quantize(whole, rounding=ROUND_HALF_UP)
    return base, service, tax


async def goto_when_content_ready(page, url: str, ready_locator, timeout_ms: int):
    """Accept a late DOMContentLoaded only when expected page content is present.

    Gobooking occasionally leaves a subresource pending on GitHub's Linux runners,
    causing Playwright's navigation wait to time out after the room or price markup
    has already rendered.  A real network error still propagates, and a timeout is
    re-raised unless the caller's content-specific locator becomes attached.
    """

    try:
        response = await page.goto(
            url,
            wait_until="domcontentloaded",
            timeout=timeout_ms,
        )
    except PlaywrightTimeoutError as navigation_timeout:
        try:
            await ready_locator.wait_for(
                state="attached",
                timeout=min(timeout_ms, 10_000),
            )
        except PlaywrightTimeoutError:
            raise navigation_timeout
        response = None

    # Playwright returns a response for HTTP errors. Preserve the status for
    # the daily collector's immediate stop and cooldown before reading the DOM.
    if response is not None and response.status in (403, 429):
        raise RuntimeError(f"GoBooking HTTP {response.status}")

    # The previous room's .amount can remain attached after a navigation timeout.
    expected = urlsplit(url)
    if expected.path.endswith("/Reservations/Reserve"):
        actual = urlsplit(page.url)
        requested = parse_qs(expected.query, keep_blank_values=True)
        received = parse_qs(actual.query, keep_blank_values=True)
        if (actual.scheme != expected.scheme or actual.netloc != expected.netloc
                or actual.path != expected.path
                or any(received.get(key) != values for key, values in requested.items())):
            raise ValueError("GoBooking reservation does not match the requested room, plan or arrival")
    return response


class GobookingScraper(CapellaScraper):
    async def fetch_rates(
        self, hotel: Hotel, check_in: date, check_out: date, adults: int = 2
    ) -> list[RateObservation]:
        if hotel.id not in PROPERTIES:
            raise ValueError(f"GobookingScraper does not support hotel {hotel.id}")

        prop = PROPERTIES[hotel.id]
        package_url = (
            booking_base(prop["slug"]) +
            f"Packages/Details/{prop['plan_code']}"
        )
        queried_at = datetime.now(UTC)
        if booking_lead_days(check_in, queried_at, hotel.timezone) < prop.get("minimum_lead_days", 0):
            return []
        page = await self._page()
        try:
            rooms = page.locator(".js-package-room").first
            await goto_when_content_ready(
                page,
                package_url,
                rooms,
                self.timeout_ms,
            )
            await rooms.wait_for(timeout=self.timeout_ms)
            await self._dismiss_overlays(page)
            return await self._collect(
                page, hotel, check_in, check_out, adults, queried_at, prop
            )
        finally:
            await page.close()

    async def _dismiss_overlays(self, page) -> None:
        message = page.locator("#modal-tempdata-message.active .js-modal-close")
        if await message.count():
            await message.first.click(force=True)
        cookie = page.get_by_role("button", name="同意並進入網站")
        if await cookie.count() and await cookie.first.is_visible():
            await cookie.first.click(force=True)

    async def _collect(
        self, page, hotel, check_in, check_out, adults, queried_at, prop
    ) -> list[RateObservation]:
        observations: list[RateObservation] = []
        rooms = page.locator(".js-package-room")
        room_details: list[tuple[str | None, str, Decimal | None]] = []
        for index in range(await rooms.count()):
            room = rooms.nth(index)
            button = room.locator(".js-calendar-btn")
            if not await button.count():
                continue
            room_name = (await room.locator(".card-title").first.inner_text()).strip()
            room_code = await button.first.get_attribute("data-packageroomid")
            room_size = resolve_room_size(hotel.id, room_code, room_name, await room.inner_text())
            room_details.append((room_code, room_name, room_size))

        if room_details and not any(code for code, _, _ in room_details):
            raise ValueError("GoBooking calendar controls lack package room IDs")

        arrival = check_in.isoformat()
        for room_code, room_name, room_size in room_details:
            if not room_code:
                continue
            reserve_url = (
                booking_base(prop["slug"]) +
                "Reservations/Reserve?"
                f"packageId={prop['plan_code']}&packageRoomId={room_code}"
                f"&arrival={arrival}"
            )
            price = page.locator(".amount").first
            await goto_when_content_ready(
                page,
                reserve_url,
                price,
                self.timeout_ms,
            )
            try:
                await price.wait_for(state="visible", timeout=8_000)
            except PlaywrightTimeoutError:
                # An individual room may have no visible offer for this arrival.
                continue
            try:
                if prop["slug"] in TANGO_SLUGS and not await tango_stay_matches(page, arrival, adults):
                    raise ValueError("Mismatched GoBooking occupancy or stay")
                total = parse_money(await price.inner_text())
                if total <= 0:
                    raise ValueError("Non-positive total")
                if prop.get("tax_components_verified", True):
                    base, service, tax = split_tax_inclusive_total(total)
                else:
                    base = service = tax = None
                key = ":".join(
                    (
                        hotel.id,
                        check_in.isoformat(),
                        room_code or room_name,
                        prop["plan_code"],
                        queried_at.isoformat(),
                    )
                )
                observations.append(
                    RateObservation(
                        observation_id=hashlib.sha256(
                            key.encode()
                        ).hexdigest()[:24],
                        queried_at=queried_at,
                        check_in=check_in,
                        check_out=check_out,
                        lead_days=booking_lead_days(check_in, queried_at, hotel.timezone),
                        nights=(check_out - check_in).days,
                        adults=adults,
                        hotel_id=hotel.id,
                        hotel_name=hotel.name,
                        city=hotel.city,
                        room_type_code=room_code,
                        room_type_name=room_name,
                        room_size_sqm=room_size,
                        rate_plan_code=prop["plan_code"],
                        rate_plan_name=prop["plan_name"],
                        breakfast_included=prop.get("breakfast_included", False),
                        cancellation_policy=prop["cancellation"],
                        price_before_tax=base,
                        service_charge=service,
                        tax=tax,
                        tax_inclusion=prop.get(
                            "tax_inclusion", TaxInclusion.UNKNOWN
                        ),
                        total_price=total,
                        currency="TWD",
                        source_url=reserve_url,
                        status=ScrapeStatus.LIVE,
                        fx_rate_to_twd=Decimal("1"),
                    )
                )
            except ValueError as error:
                # Stop at the first malformed offer without discarding earlier live rooms.
                message = f"GoBooking invalid offer for {hotel.id} room {room_code} on {arrival}"
                if not observations:
                    raise ValueError(message) from error
                logging.getLogger(__name__).warning("%s; keeping earlier offers", message)
                break

        return observations
