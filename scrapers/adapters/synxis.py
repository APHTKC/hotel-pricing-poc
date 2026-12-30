import hashlib
import logging
import re
from datetime import UTC, date, datetime
from decimal import Decimal, ROUND_HALF_UP
from urllib.parse import urlencode

from services.timezones import booking_lead_days
from app.models import Hotel, RateObservation, ScrapeStatus, TaxInclusion
from scrapers.adapters.capella import CapellaScraper, breakfast_included, parse_money, parse_room_size


PROPERTIES = {
    "hotel_nikko_kaohsiung": {
        "chain": "9542",
        "hotel": "47062",
        "price_includes_tax": False,
    },
    "hotel_metropolitan_premier_taipei": {
        "chain": "10197",
        "hotel": "99659",
        "price_includes_tax": True,
    },
    "mitsui_garden_taipei_zhongxiao": {
        "chain": "26262",
        "hotel": "31000",
        "price_includes_tax": None,
    },
}

ROOM_SIZES = {
    "mitsui_garden_taipei_zhongxiao": {
        "精緻雙床套房": Decimal("60.4"),
        "小型套房": Decimal("60.4"),
        "Junior Suite, 2 beds": Decimal("60.4"),
        "豪華景隅雙床房": Decimal("35.3"),
        "Deluxe, 2 beds, Corner room": Decimal("35.3"),
        "豪華雙床房": Decimal("30.0"),
        "Deluxe, 2 beds": Decimal("30.0"),
        "豪華大床房": Decimal("28.2"),
        "Deluxe, 1 bed King": Decimal("28.2"),
        "豪華三人房": Decimal("30.0"),
        "Deluxe, 3 beds": Decimal("30.0"),
        "精緻大床房": Decimal("25.8"),
        "Superior, 1 bed King": Decimal("25.8"),
        "精緻雙床房": Decimal("25.1"),
        "Superior, 2 beds": Decimal("25.1"),
        "標準大床房": Decimal("22.7"),
        "Standard, 1 bed Queen": Decimal("22.7"),
        "露台大床房": Decimal("21.0"),
        "Standard, 1 bed Queen, with balcony": Decimal("21.0"),
        "景隅大床房": Decimal("21.9"),
        "Standard, 1 bed Queen, Corner room": Decimal("21.9"),
        "無障礙客房": Decimal("25.1"),
        "Accessible, 1 bed Queen": Decimal("25.1"),
        "好饗甜甜主題房": Decimal("30.9"),
        "Sweets Room, Deluxe, 2 beds": Decimal("30.9"),
        "好鄉九份主題房": Decimal("28.1"),
        "好嚮九份": Decimal("28.1"),
        "Retro Room, Superior, 2 beds": Decimal("28.1"),
        "好想故鄉主題房": Decimal("21.9"),
        "好嚮故鄉": Decimal("21.9"),
        "Nostalgic Room, Standard, 1 bed, Corner room": Decimal("21.9"),
    }
}


def room_size(hotel_id: str, room_name: str, size_text: str = "") -> Decimal | None:
    measured = parse_room_size(size_text)
    if measured is not None:
        return measured
    known = ROOM_SIZES.get(hotel_id, {})
    if hotel_id == "mitsui_garden_taipei_zhongxiao":
        # source_type: official_room
        # source_url: https://www.gardenhotels.co.jp/taipei-zhongxiao/tw/room/
        # A connecting package names a component room, not the package area.
        if "連通" in room_name:
            return None
        room_name = {
            "好饗甜甜 ～Sweets～": "好饗甜甜主題房",
            "露臺大床房 - Queen（禁菸）": "露台大床房",
        }.get(room_name, room_name)
    exact = known.get(room_name)
    if exact is not None:
        return exact
    for known_name in sorted(known, key=len, reverse=True):
        if known_name in room_name:
            return known[known_name]
    return None


def booking_url(hotel_id: str, check_in: date, check_out: date, adults: int = 2) -> str:
    prop = PROPERTIES[hotel_id]
    return "https://be.synxis.com/?" + urlencode({
        "adult": adults, "arrive": check_in.isoformat(), "chain": prop["chain"],
        "child": 0, "currency": "TWD", "depart": check_out.isoformat(),
        "hotel": prop["hotel"], "level": "hotel", "locale": "zh-TW",
        "productcurrency": "TWD", "rooms": 1,
    })


def tax_components(base: Decimal) -> tuple[Decimal, Decimal, Decimal]:
    service = (base * Decimal("0.10")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    tax = ((base + service) * Decimal("0.05")).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return service, tax, base + service + tax


def split_tax_inclusive_total(total: Decimal) -> tuple[Decimal, Decimal, Decimal]:
    """Split a tax-inclusive Taiwan hotel total into base, service and tax."""

    whole = Decimal("1")
    base = (total / Decimal("1.155")).quantize(whole, rounding=ROUND_HALF_UP)
    service = (base * Decimal("0.10")).quantize(whole, rounding=ROUND_HALF_UP)
    tax = (total - base - service).quantize(whole, rounding=ROUND_HALF_UP)
    return base, service, tax


class SynxisScraper(CapellaScraper):
    diagnostic_name = "SynXis"

    async def fetch_rates(self, hotel: Hotel, check_in: date, check_out: date, adults: int = 2) -> list[RateObservation]:
        if hotel.id not in PROPERTIES:
            raise ValueError(f"SynxisScraper does not support {hotel.id}")
        queried_at = datetime.now(UTC)
        source_url = booking_url(hotel.id, check_in, check_out, adults)
        page = None
        stage = "browser"
        try:
            page = await self._page()
            stage = "navigation"
            response = await page.goto(source_url, wait_until="domcontentloaded", timeout=self.timeout_ms)
            if response is not None and response.status >= 400:
                raise RuntimeError(f"SynXis returned HTTP {response.status}")
            stage = "room_cards"
            rooms = page.locator("[id^='auto-parent-card-']:visible")
            await rooms.first.wait_for(state="visible", timeout=self.timeout_ms)
            stage = "price"
            await rooms.locator("[data-rate-code]:visible [data-testid='regular-price']:visible").first.wait_for(
                state="visible", timeout=self.timeout_ms,
            )
            stage = "offer_details"
            return await self._collect(page, hotel, check_in, check_out, adults, queried_at, source_url)
        except Exception as exc:
            # Preserve the original exception and HTTP status for backoff.
            if not hasattr(exc, "collection_stage"):
                exc.collection_stage = stage
            raise
        finally:
            if page is not None:
                await page.close()

    async def _collect(self, page, hotel, check_in, check_out, adults, queried_at, source_url):
        observations = {}
        conflicts = set()
        price_error = None
        rooms = page.locator("[id^='auto-parent-card-']:visible")
        for index in range(await rooms.count()):
            room = rooms.nth(index)
            room_code = await room.locator("[data-room-code]").first.get_attribute("data-room-code")
            room_name = (await room.locator("h2").first.inner_text()).strip()
            size_locator = room.locator("[class*='roomsize_size']").first
            size_text = (
                (await size_locator.inner_text()).strip()
                if await size_locator.count()
                else ""
            )
            size = room_size(hotel.id, room_name, size_text)
            rates = room.locator("[data-rate-code]:visible:has([data-testid='regular-price']:visible)")
            for rate in await rates.all():
                rate_code = await rate.get_attribute("data-rate-code")
                plan_name = " ".join((await rate.locator("h3").first.inner_text()).split())
                try:
                    displayed_price = parse_money(await rate.locator("[data-testid='regular-price']:visible").first.inner_text())
                except ValueError as exc:
                    price_error = exc
                    continue
                except Exception as exc:
                    exc.collection_stage = "price"
                    raise
                prop = PROPERTIES[hotel.id]
                if prop["price_includes_tax"] is True:
                    total = displayed_price
                    base, service, tax = split_tax_inclusive_total(total)
                    tax_inclusion = TaxInclusion.INCLUDED
                elif prop["price_includes_tax"] is False:
                    base = displayed_price
                    service, tax, total = tax_components(base)
                    tax_inclusion = TaxInclusion.INCLUDED
                else:
                    total = displayed_price
                    base = service = tax = None
                    tax_inclusion = TaxInclusion.UNKNOWN
                # Sibling plans on the same room card may have different terms.
                text = " ".join((await rate.inner_text()).split())
                cancellation_match = re.search(r"抵達前\s*\d+\s*天可免費取消", text)
                cancellation = cancellation_match.group(0) if cancellation_match else None
                key = ":".join((hotel.id, check_in.isoformat(), room_code or room_name, rate_code or plan_name, queried_at.isoformat()))
                offer = RateObservation(
                    observation_id=hashlib.sha256(key.encode()).hexdigest()[:24], queried_at=queried_at,
                    check_in=check_in, check_out=check_out, lead_days=booking_lead_days(check_in, queried_at, hotel.timezone),
                    nights=(check_out-check_in).days, adults=adults, hotel_id=hotel.id,
                    hotel_name=hotel.name, city=hotel.city, room_type_code=room_code,
                    room_type_name=room_name, room_size_sqm=size, rate_plan_code=rate_code,
                    rate_plan_name=plan_name, breakfast_included=breakfast_included([text, plan_name]),
                    cancellation_policy=cancellation, price_before_tax=base, service_charge=service, tax=tax,
                    tax_inclusion=tax_inclusion, total_price=total, currency="TWD", source_url=source_url, status=ScrapeStatus.LIVE,
                    fx_rate_to_twd=Decimal("1"),
                )
                # Responsive layouts may repeat a plan. Never pick a conflicting copy.
                if key in observations and observations[key] != offer:
                    conflicts.add(key)
                observations[key] = offer

        for key in conflicts:
            observations.pop(key)
        if conflicts or price_error:
            if not observations:
                error = price_error or ValueError("Conflicting SynXis offers")
                error.collection_stage = "price"
                raise error
            logging.getLogger(__name__).warning(
                "SynXis %s skipped conflicting plans=%d invalid price=%s",
                hotel.id, len(conflicts), price_error is not None,
            )
        return list(observations.values())
