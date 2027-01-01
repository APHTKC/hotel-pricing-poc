import logging
from collections import Counter
from datetime import UTC, datetime, timedelta
from time import perf_counter
from uuid import uuid4


from app.models import JobResult
from app.settings import Settings, get_settings
from config.loader import load_hotels
from jobs.daily_rates import parse_lead_days
from scrapers.ota.booking_com import BookingComProvider, PropertyIdentityError
from scrapers.ota.config import load_ota_property_mappings, resolve_ota_hotels
from services.adapter_health import AdapterHealthStore, BackoffPolicy, status_code_from_exception
from services.timezones import local_date_at, utc_now
from storage.factory import get_store

logger = logging.getLogger(__name__)


class OTAJobResult(JobResult):
    skip_reasons: list[str]
    mapped_hotels: list[str]
    attempts: dict[str, int]
    matched_rows: dict[str, int]
    provider_stop_http: int | None = None


async def run_ota_rates(
    settings: Settings | None = None,
    health_store: AdapterHealthStore | None = None,
    *,
    started_at: datetime | None = None,
) -> OTAJobResult:
    settings = settings or get_settings()
    logging.basicConfig(level=settings.log_level)
    started = started_at or utc_now()
    if started.tzinfo is None:
        raise ValueError("started_at must be timezone-aware")
    started = started.astimezone(UTC)
    if settings.demo_mode:
        logger.info("Skipping live OTA collection in demo mode")
        return OTAJobResult(
            started_at=started, finished_at=utc_now(), observations=0,
            failures=[], storage_backend=settings.storage_backend,
            skip_reasons=["demo"], mapped_hotels=[], attempts={}, matched_rows={},
        )
    run_id = settings.rate_run_id.strip() or str(uuid4())
    scheduled_for = started
    observations = []
    failures: list[dict[str, str]] = []
    health_store = health_store or AdapterHealthStore(
        settings.adapter_health_path,
        settings.diagnostic_snapshot_dir,
        BackoffPolicy(settings.backoff_failure_threshold, settings.backoff_base_minutes, settings.backoff_blocked_base_minutes, settings.backoff_max_minutes),
    )
    enabled, mappings = load_ota_property_mappings(
        settings.ota_config_path, "booking_com"
    )

    attempts = Counter()
    matched_rows = Counter()
    stop_http = None
    reasons = []
    if not enabled:
        reasons.append("disabled")
    if not settings.booking_com_api_key or not settings.booking_com_affiliate_id:
        reasons.append("credentials_missing")
    if not mappings:
        reasons.append("no_mappings")
    if reasons:
        logger.info("Booking.com OTA collection skipped: %s", ", ".join(reasons))
    else:
        hotels = resolve_ota_hotels(settings.ota_config_path, load_hotels(), set(mappings))
        property_counts = Counter(mappings.values())
        provider = BookingComProvider(
            settings.booking_com_api_key,
            settings.booking_com_affiliate_id,
            settings.ota_booker_country,
        )
        try:
            for hotel_id, property_id in mappings.items():
                hotel = hotels.get(hotel_id)
                if hotel is None:
                    failures.append(
                        {"hotel_id": hotel_id, "lead_days": "", "error": "Unknown hotel mapping"}
                    )
                    continue
                # Browser snapshot slugs cannot be used as Demand API identifiers.
                if not (property_id.isascii() and property_id.isdecimal() and not property_id.startswith("0")):
                    failures.append({"hotel_id": hotel_id, "lead_days": "", "error": "Invalid Booking.com property ID"})
                    continue
                if property_counts[property_id] != 1:
                    failures.append({"hotel_id": hotel_id, "lead_days": "", "error": "Ambiguous Booking.com property ID"})
                    continue
                try:
                    hotel_today = local_date_at(started, hotel.timezone)
                except ValueError as exc:
                    failures.append({"hotel_id": hotel_id, "lead_days": "", "error": str(exc)})
                    logger.error("Invalid timezone for %s: %s", hotel_id, exc)
                    continue
                cooldown = health_store.cooldown_until("booking_com", hotel_id, started)
                if cooldown:
                    failures.append({"hotel_id": hotel_id, "lead_days": "", "error": f"Cooldown active until {cooldown.isoformat()}"})
                    continue
                consecutive_failures = 0
                for lead_days in parse_lead_days(settings.lead_days):
                    check_in = hotel_today + timedelta(days=lead_days)
                    request_started = perf_counter()
                    try:
                        attempts[hotel_id] += 1
                        rows = await provider.fetch_rates(
                            hotel, property_id, check_in, check_in + timedelta(days=1)
                        )
                        duration_ms = (perf_counter() - request_started) * 1000
                        if not rows:
                            consecutive_failures = 0
                            health_store.record_empty(
                                "booking_com", hotel_id, duration_ms,
                                reason="No OTA rates returned",
                            )
                            failures.append(
                                {
                                    "hotel_id": hotel_id,
                                    "lead_days": str(lead_days),
                                    "error": "No OTA rates returned",
                                }
                            )
                            continue
                        matching = [
                            row for row in rows
                            if row.hotel_id == hotel_id and row.source_platform == "booking_com"
                            and row.source_property_id == property_id
                            and row.check_in == check_in and row.check_out == check_in + timedelta(days=1)
                            and (row.nights, row.rooms, row.adults, row.children) == (1, 1, 2, 0)
                            and row.status == "live"
                        ]
                        if not matching:
                            raise ValueError("No live OTA rows matched the requested property, stay and occupancy")
                        if len(matching) != len(rows):
                            failures.append({
                                "hotel_id": hotel_id, "lead_days": str(lead_days),
                                "error": f"Excluded {len(rows) - len(matching)} mismatched OTA rows",
                            })
                        consecutive_failures = 0
                        matched_rows[hotel_id] += len(matching)
                        observations.extend(
                            row.model_copy(
                                update={
                                    "run_id": run_id,
                                    "scheduled_for": scheduled_for,
                                    "lead_days": (row.check_in - hotel_today).days,
                                }
                            )
                            for row in matching
                        )
                        health_store.record_success("booking_com", hotel_id, duration_ms)
                    except Exception as exc:
                        duration_ms = (perf_counter() - request_started) * 1000
                        status_code = status_code_from_exception(exc)
                        cooldown = health_store.record_failure("booking_com", hotel_id, exc, duration_ms, status_code)
                        logger.exception("Booking.com fetch failed for %s +%s", hotel_id, lead_days)
                        failures.append(
                            {"hotel_id": hotel_id, "lead_days": str(lead_days), "error": str(exc)}
                        )
                        consecutive_failures += 1
                        if status_code in {401, 403, 429}:
                            logger.error("Booking.com provider stopped after HTTP %s", status_code)
                            stop_http = status_code
                            break
                        if isinstance(exc, PropertyIdentityError):
                            break
                        if status_code in {400, 404, 422} or cooldown is not None:
                            logger.info(
                                "Booking.com skipped remaining dates for %s (HTTP %s, cooldown until %s)",
                                hotel_id, status_code, cooldown,
                            )
                            break
                        if consecutive_failures >= 2:
                            logger.info(
                                "Booking.com skipped remaining dates for %s after two failures",
                                hotel_id,
                            )
                            break
                if stop_http:
                    break
        finally:
            try:
                await provider.close()
            except Exception as exc:
                # Preserve validated rows without changing availability or cooldown state.
                failures.append({
                    "hotel_id": "booking_com",
                    "lead_days": "",
                    "error": f"Provider cleanup failed ({type(exc).__name__})",
                })

    written = get_store(settings).append(observations)
    return OTAJobResult(
        started_at=started,
        finished_at=utc_now(),
        observations=written,
        skip_reasons=reasons,
        mapped_hotels=list(mappings),
        attempts=dict(attempts),
        matched_rows=dict(matched_rows),
        provider_stop_http=stop_http,
        failures=failures,
        storage_backend=settings.storage_backend,
    )
