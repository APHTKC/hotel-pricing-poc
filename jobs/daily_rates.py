import asyncio
import logging
import json
from pathlib import Path
from services.taipei_events import BASELINE_WEEKS, event_days
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from statistics import median
from time import perf_counter
from uuid import uuid4

from app.models import Hotel, JobResult
from app.settings import Settings, get_settings
from config.loader import load_hotels
from scrapers.adapters.gobooking import PROPERTIES as GOBOOKING_PROPERTIES
from scrapers.registry import get_scraper
from services.adapter_health import AdapterHealthStore, BackoffPolicy, status_code_from_exception
from services.pricing import field, nightly_adr_twd, one_night_arrival, standard_occupancy
from services.timezones import booking_lead_days, local_date_at, utc_now
from storage.factory import get_store
from storage.local_jsonl import iter_jsonl_records, jsonl_partition_paths

logger = logging.getLogger(__name__)
MAX_CONSECUTIVE_FAILURES = 2
SUPPLEMENTAL_LEAD_DAYS = (14, 60)
PRIORITY_MIN_ADR_TWD = 5000
PRIORITY_LOOKBACK_DAYS = 60
TAIPEI_TIMEZONE = "Asia/Taipei"
CITY_PRIORITY = ("Taipei", "Taichung", "Kaohsiung", "Hsinchu")


def parse_lead_days(value: str) -> tuple[int, ...]:
    days = tuple(int(item.strip()) for item in value.split(",") if item.strip())
    if not days or any(day < 1 for day in days):
        raise ValueError("LEAD_DAYS must contain positive comma-separated integers")
    return days


def priority_nightly_price(row: object):
    """Apply the same eligibility rules to live responses and saved observations."""
    if (field(row, "status") != "live" or field(row, "source_platform") != "official"
            or not standard_occupancy(row)):
        return None
    return nightly_adr_twd(row)


def priority_hotel_coverage(
    hotels: list[Hotel], settings: Settings, started: datetime,
    *, missing_dates: dict[str, list[date]] | None = None,
    recent_fortnight: set[str] | None = None,
    covered_leads: dict[str, set[int]] | None = None,
    covered_runs: dict[str, set[str]] | None = None,
) -> tuple[set[str], set[str]]:
    """Use the median of daily official, two-adult room-night medians."""
    eligible = {
        hotel.id for hotel in hotels
        if hotel.enabled and hotel.market_scope == "core" and hotel.collection_frequency == "daily"
    }
    pinned = {hotel.id for hotel in hotels if hotel.priority_track and hotel.id in eligible}
    if not eligible or settings.demo_mode or settings.storage_backend != "local":
        return pinned, set()
    today = local_date_at(started, TAIPEI_TIMEZONE)
    first_day = today - timedelta(days=PRIORITY_LOOKBACK_DAYS)
    first_shard = (first_day - timedelta(days=1)).isoformat()
    prices = defaultdict(lambda: defaultdict(list))
    covered_today = set()
    scheduled_leads = set(parse_lead_days(settings.lead_days))
    for shard in jsonl_partition_paths(settings.local_data_path):
        # One UTC shard can contain observations from the next Taipei day.
        # Monthly shards must still be read if they can cover the cutoff.
        shard_date = shard.stem
        if len(shard_date) == 10 and shard_date < first_shard:
            continue
        if len(shard_date) == 7 and shard_date < first_shard[:7]:
            continue
        for row in iter_jsonl_records(shard):
            hotel_id = row.get("hotel_id")
            if hotel_id not in eligible:
                continue
            try:
                queried = datetime.fromisoformat(row["queried_at"])
                day = local_date_at(queried, TAIPEI_TIMEZONE)
            except (KeyError, TypeError, ValueError):
                continue
            if not first_day <= day <= today or queried >= started:
                continue
            price = priority_nightly_price(row)
            if price is None:
                continue
            stay = one_night_arrival(row)
            if stay is None or stay <= day:
                continue
            if day == today:
                # An event-only observation must not suppress scheduled recovery.
                if (stay - today).days in scheduled_leads:
                    covered_today.add(hotel_id)
                    if covered_runs is not None:
                        # Keep missing IDs as ambiguous rather than guessing a parent.
                        covered_runs.setdefault(hotel_id, set()).add(row.get("run_id") or "")
                    if covered_leads is not None:
                        covered_leads.setdefault(hotel_id, set()).add((stay - today).days)
            else:
                prices[hotel_id][day].append(price)
                if (recent_fortnight is not None and (today - day).days <= 7
                        and (stay - day).days == 14):
                    recent_fortnight.add(hotel_id)
    if missing_dates is not None:
        # Count completed Taipei query days once, regardless of rooms or runs.
        days = [today - timedelta(days=n) for n in range(30, 0, -1)]
        for hotel_id in sorted(eligible):
            observed = prices.get(hotel_id, {})
            missing_dates[hotel_id] = [day for day in days if day not in observed]
    qualified = {
        hotel_id for hotel_id, days in prices.items()
        if median([median(values) for values in days.values()]) > PRIORITY_MIN_ADR_TWD
    }
    return pinned | qualified, covered_today


def interrupted_synxis_lead(
    leads: tuple[int, ...], covered: set[int], record: dict, started: datetime,
) -> int | None:
    """After a gateway outage, sample one untouched date from a partial Taipei run."""
    if (not covered or record.get("last_status") != "failed"
            or record.get("last_failure_http_status") not in {502, 503, 504}):
        return None
    try:
        last = datetime.fromisoformat(record["last_attempt_at"])
        until = datetime.fromisoformat(record["cooldown_until"])
    except (KeyError, TypeError, ValueError):
        return None
    if last.tzinfo is None or until.tzinfo is None or not last < until <= started:
        return None
    if local_date_at(last, TAIPEI_TIMEZONE) != local_date_at(started, TAIPEI_TIMEZONE):
        return None

    # Health shards use UTC. Conservatively exclude both shards touching today.
    attempted = {str(day) for day in covered}
    current = started.astimezone(UTC).date()
    daily = record.get("daily", {})
    if not daily.get(last.astimezone(UTC).date().isoformat(), {}).get("failures_by_lead_days"):
        return None
    for day in (current - timedelta(days=1), current):
        metrics = daily.get(day.isoformat(), {})
        if metrics.get("blocked"):
            return None
        for field_name in ("failures_by_lead_days", "empty_by_lead_days", "no_live_price_by_lead_days"):
            attempted.update(metrics.get(field_name, {}))
    return next((day for day in leads if str(day) not in attempted), None)


def recovery_leads(leads: tuple[int, ...], record: dict, started: datetime) -> tuple[int, ...]:
    """Avoid repeating a failed next-day SynXis search in the Taipei recovery run."""
    if (not leads or leads[0] != 1 or 14 not in leads or record.get("last_status") != "failed"
            or record.get("last_failure_http_status") is not None):
        return leads
    try:
        attempt = datetime.fromisoformat(record["last_attempt_at"])
    except (KeyError, TypeError, ValueError):
        return leads
    if attempt.tzinfo is None or not timedelta(0) < started - attempt <= timedelta(hours=36):
        return leads
    # Daily counters are UTC buckets. A delayed recovery may start on another
    # Taipei day, and the most recent error may differ from an earlier +1 error.
    days = record.get("daily", {})
    first = attempt.astimezone(UTC).date()
    last = started.astimezone(UTC).date()
    for offset in range((last - first).days + 1):
        day = days.get((first + timedelta(days=offset)).isoformat(), {})
        if day.get("failures_by_lead_days", {}).get("14"):
            return leads
    if "last_synxis_failure" in record:
        if record["last_synxis_failure"] != {"lead_days": 1, "stage": "room_cards"}:
            return leads
    else:
        # Compatibility with health files predating per-attempt stage capture.
        stages = days.get(first.isoformat(), {}).get("failure_stages_by_lead_days", {})
        if not stages.get("1", {}).get("room_cards"):
            return leads
    remaining = tuple(lead for lead in leads if lead not in (1, 14))
    if local_date_at(attempt, TAIPEI_TIMEZONE) != local_date_at(started, TAIPEI_TIMEZONE):
        # Tomorrow is now a different stay. Retain it at the end of the budget.
        return (14, *remaining, 1)
    return (14, *remaining)



def collection_priority(hotel: Hotel, priority_ids: set[str]) -> tuple:
    if hotel.id not in priority_ids:
        return 1, 0, False
    city_rank = CITY_PRIORITY.index(hotel.city) if hotel.city in CITY_PRIORITY else len(CITY_PRIORITY)
    return 0, city_rank, not hotel.priority_track


def extra_stay_days(hotel: Hotel, regular: tuple[int, ...], recovery: bool, today: date | None = None) -> tuple[int, ...]:
    """Bound the sampling pilot to one additional date per opted-in daily hotel."""
    day = hotel.extra_lead_day
    if (recovery or hotel.market_scope != "core" or hotel.collection_frequency != "daily"
            or day is None or day in regular or not {1, 7}.issubset(regular)):
        return ()
    # Only add the 45-day query when both adjacent dates are enabled.
    if day == 45 and not {30, 60}.issubset(regular):
        return ()
    # Long-range sampling is only for full daily sweeps, never reduced runs.
    if day >= 120 and not {14, 30, 60, 90}.issubset(regular):
        return ()
    if hotel.extra_event_id:
        if today is None or hotel.city != "Taipei":
            return ()
        calendar = Path(__file__).resolve().parents[1] / "config/taipei_events.json"
        events = json.loads(calendar.read_text(encoding="utf-8"))
        targets = {d for e in events if e["id"] == hotel.extra_event_id for d in event_days(e)}
        stay = today + timedelta(days=day)
        if stay not in targets:
            excluded = {d for event in events for d in event_days(event)}
            if stay in excluded:
                return ()
            # Keep the two pre-event weeks. Add only the first clean matching
            # weekday after the event within the analysis baseline window.
            before = any(stay + timedelta(weeks=n) in targets for n in (1, 2))
            if not before:
                if not targets or stay <= max(targets):
                    return ()
                after = min(
                    (candidate for target in targets for week in BASELINE_WEEKS
                     if week > 0 and target.weekday() == stay.weekday()
                     and (candidate := target + timedelta(weeks=week)) > max(targets)
                     and candidate not in excluded),
                    default=None,
                )
                if stay != after:
                    return ()
    return (day,)


async def run_daily_rates(
    settings: Settings | None = None,
    health_store: AdapterHealthStore | None = None,
    *,
    started_at: datetime | None = None,
) -> JobResult:
    settings = settings or get_settings()
    logging.basicConfig(level=settings.log_level)
    started = started_at or utc_now()
    if started.tzinfo is None:
        raise ValueError("started_at must be timezone-aware")
    started = started.astimezone(UTC)
    run_id = settings.rate_run_id.strip() or str(uuid4())
    scheduled_for = started
    observations = []
    failures: list[dict[str, str]] = []
    health_path = settings.adapter_health_path
    diagnostics = settings.diagnostic_snapshot_dir
    if settings.demo_mode:
        # Synthetic results must neither consume live cooldowns nor refresh live health.
        diagnostics = diagnostics / "demo"
        health_path = diagnostics / "adapter_health.json"
    health_store = health_store or AdapterHealthStore(
        health_path,
        diagnostics,
        BackoffPolicy(
            failure_threshold=settings.backoff_failure_threshold,
            base_minutes=settings.backoff_base_minutes,
            blocked_base_minutes=settings.backoff_blocked_base_minutes,
            max_minutes=settings.backoff_max_minutes,
        ),
    )

    hotels = load_hotels()
    missing_dates = {}
    recent_fortnight = set()
    covered_leads = {}
    covered_runs = {}
    partial = {}
    priority_ids, covered_today = priority_hotel_coverage(
        hotels, settings, started, missing_dates=missing_dates,
        recent_fortnight=recent_fortnight if settings.priority_only else None,
        covered_leads=covered_leads if settings.priority_only else None,
        covered_runs=covered_runs if settings.priority_only else None,
    )
    already_covered = []
    if settings.priority_only:
        hotels = [hotel for hotel in hotels if hotel.city == "Taipei" and hotel.id in priority_ids]
        for hotel in hotels:
            if hotel.adapter != "synxis" or hotel.id not in covered_today:
                continue
            key = health_store.key(hotel.adapter, hotel.id)
            day = interrupted_synxis_lead(
                parse_lead_days(settings.lead_days), covered_leads.get(hotel.id, set()),
                health_store.data["adapters"].get(key, {}), started,
            )
            if day is not None:
                partial[hotel.id] = day
                covered_today.remove(hotel.id)
        already_covered = sorted(hotel.id for hotel in hotels if hotel.id in covered_today)
        hotels = [hotel for hotel in hotels if hotel.id not in covered_today]
    priority_live_rows = {hotel.id: 0 for hotel in hotels if hotel.id in priority_ids}
    for hotel in sorted(hotels, key=lambda item: collection_priority(item, priority_ids)):
        if not hotel.enabled:
            continue
        try:
            hotel_today = local_date_at(started, hotel.timezone)
        except ValueError as exc:
            failures.append({"hotel_id": hotel.id, "lead_days": "", "error": str(exc)})
            logger.error("Invalid timezone for %s: %s", hotel.id, exc)
            continue
        if hotel.collection_frequency == "weekly" and hotel_today.weekday() != 6:
            logger.info(
                "Skipping supplemental weekly hotel %s on %s",
                hotel.id,
                hotel_today.isoformat(),
            )
            continue
        cooldown = health_store.cooldown_until(hotel.adapter, hotel.id, started)
        if cooldown:
            failures.append({"hotel_id": hotel.id, "lead_days": "", "error": f"Cooldown active until {cooldown.isoformat()}"})
            logger.info("Skipping %s during adapter cooldown until %s", hotel.id, cooldown.isoformat())
            continue
        try:
            scraper = get_scraper(hotel.adapter, settings)
        except Exception as exc:
            health_store.record_failure(hotel.adapter, hotel.id, exc, 0)
            failures.append({"hotel_id": hotel.id, "lead_days": "", "error": str(exc)})
            logger.exception("Adapter initialization failed for %s", hotel.id)
            continue
        try:
            consecutive_failures = 0
            lead_days_to_collect = parse_lead_days(settings.lead_days)
            if hotel.market_scope == "supplemental":
                lead_days_to_collect = tuple(
                    day for day in lead_days_to_collect
                    if day in SUPPLEMENTAL_LEAD_DAYS
                    and day >= GOBOOKING_PROPERTIES.get(hotel.id, {}).get("minimum_lead_days", 0)
                )
            elif hotel.recheck_lead_days:
                # Sample one day farther out so tomorrow's regular lead day
                # revisits the same check-in. Collect regular dates first.
                comparison_days = (
                    day + 1 for day in hotel.recheck_lead_days if day in lead_days_to_collect
                )
                lead_days_to_collect = tuple(dict.fromkeys((*lead_days_to_collect, *comparison_days)))
            observation_run_id = run_id
            if hotel.id in partial:
                lead_days_to_collect = (partial[hotel.id],)
                # A single recovered date extends the interrupted official batch.
                # Never link unrelated runs or change the identity of a full sweep.
                parents = covered_runs.get(hotel.id, set())
                if len(parents) == 1:
                    parent = next(iter(parents))
                    if parent.strip() and ":" not in parent and ":" not in run_id and parent != run_id:
                        observation_run_id = f"supplement:{parent}:{run_id}"
            elif settings.priority_only and hotel.adapter == "synxis" and hotel.id in recent_fortnight:
                key = health_store.key(hotel.adapter, hotel.id)
                lead_days_to_collect = recovery_leads(
                    lead_days_to_collect, health_store.data["adapters"].get(key, {}), started
                )
            extra = extra_stay_days(hotel, lead_days_to_collect, settings.priority_only, hotel_today)
            failures_before = len(failures)
            regular_covered = True
            for lead_days in (*lead_days_to_collect, *extra):
                if lead_days in extra and (not regular_covered or len(failures) != failures_before):
                    break
                check_in = hotel_today + timedelta(days=lead_days)
                request_started = perf_counter()
                try:
                    rates = await scraper.fetch_rates(hotel, check_in, check_in + timedelta(days=1))
                    duration_ms = (perf_counter() - request_started) * 1000
                    if not rates:
                        health_store.record_empty(hotel.adapter, hotel.id, duration_ms, lead_days=lead_days)
                        failures.append(
                            {
                                "hotel_id": hotel.id,
                                "lead_days": str(lead_days),
                                "error": "No public rates returned",
                            }
                        )
                        consecutive_failures = 0
                        continue
                    matching = [
                        rate for rate in rates
                        if rate.source_platform == "official"
                        and rate.hotel_id == hotel.id and rate.check_in == check_in
                        and rate.check_out == check_in + timedelta(days=1)
                        and rate.nights == 1 and standard_occupancy(rate)
                    ]
                    if not matching:
                        raise ValueError("No rates matched the requested hotel, official source, stay dates and occupancy")
                    if len(matching) != len(rates):
                        failures.append({
                            "hotel_id": hotel.id, "lead_days": str(lead_days),
                            "error": f"Excluded {len(rates) - len(matching)} mismatched hotel, source, stay or occupancy rows",
                        })
                    rates = matching
                    live_count = sum(priority_nightly_price(rate) is not None for rate in rates)
                    if extra and not live_count:
                        regular_covered = False
                    observations.extend(
                        rate.model_copy(
                            update={
                                "district": rate.district or hotel.district,
                                "lead_days": booking_lead_days(rate.check_in, rate.queried_at, hotel.timezone),
                                "run_id": observation_run_id,
                                "scheduled_for": scheduled_for,
                            }
                        )
                        for rate in rates
                    )
                    if hotel.id in priority_live_rows:
                        priority_live_rows[hotel.id] += live_count
                    if live_count or settings.demo_mode:
                        health_store.record_success(hotel.adapter, hotel.id, duration_ms)
                    else:
                        reason = "No valid live official price in matching rows"
                        health_store.record_empty(
                            hotel.adapter, hotel.id, duration_ms, reason=reason,
                            lead_days=lead_days, returned_rows=True,
                        )
                        failures.append({"hotel_id": hotel.id, "lead_days": str(lead_days), "error": reason})
                    consecutive_failures = 0
                except Exception as exc:  # One date/hotel must not stop the daily run.
                    duration_ms = (perf_counter() - request_started) * 1000
                    status_code = status_code_from_exception(exc)
                    cooldown = health_store.record_failure(
                        hotel.adapter, hotel.id, exc, duration_ms, status_code, lead_days=lead_days
                    )
                    logger.exception("Rate fetch failed for %s +%s", hotel.id, lead_days)
                    failures.append({"hotel_id": hotel.id, "lead_days": str(lead_days), "error": str(exc)})
                    consecutive_failures += 1
                    if status_code in {403, 429}:
                        logger.warning("Skipping remaining dates for %s after HTTP %s", hotel.id, status_code)
                        break
                    if cooldown is not None:
                        logger.info("Stopping %s during adapter cooldown until %s", hotel.id, cooldown)
                        break
                    if hotel.collection_frequency == "weekly" and hotel.market_scope == "supplemental":
                        logger.info("Stopping weekly supplemental collection for %s after fetch failure", hotel.id)
                        break
                    if consecutive_failures >= MAX_CONSECUTIVE_FAILURES:
                        logger.warning(
                            "Skipping remaining dates for %s after %s consecutive failures",
                            hotel.id,
                            consecutive_failures,
                        )
                        break
        finally:
            try:
                await scraper.close()
            except Exception as exc:
                # Preserve validated rows without changing availability or cooldown state.
                failures.append({
                    "hotel_id": hotel.id,
                    "lead_days": "",
                    "error": f"Scraper cleanup failed ({type(exc).__name__})",
                })

    written = get_store(settings).append(observations)
    return JobResult(
        started_at=started,
        finished_at=utc_now(),
        observations=written,
        failures=failures,
        core_missing_dates=missing_dates,
        priority_live_rows=priority_live_rows,
        priority_already_covered=already_covered,
        storage_backend=settings.storage_backend,
    )


if __name__ == "__main__":
    print(asyncio.run(run_daily_rates()).model_dump_json(indent=2))
