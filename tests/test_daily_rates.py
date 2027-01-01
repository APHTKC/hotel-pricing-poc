import asyncio
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
import yaml

from app.models import Hotel
from app.settings import Settings
from config.loader import load_hotels
from jobs import daily_rates


class EmptyScraper:
    def __init__(self):
        self.calls = 0
        self.closed = False

    async def fetch_rates(self, hotel, check_in, check_out, adults=2):
        self.calls += 1
        return []

    async def close(self):
        self.closed = True


class MemoryStore:
    def __init__(self):
        self.rows = []

    def append(self, observations):
        self.rows.extend(observations)
        return len(observations)


def test_daily_config_keeps_international_and_japanese_chains_in_core_scope():
    payload = yaml.safe_load(Path("config/hotels.daily.yaml").read_text(encoding="utf-8"))
    hotels = {row["id"]: row for row in payload["hotels"]}

    for hotel_id in {
        "mitsui_garden_taipei_zhongxiao",
        "solaria_nishitetsu_taipei",
        "hotel_metropolitan_premier_taipei",
        "okura_prestige_taipei",
        "royal_nikko_taipei",
        "hotel_nikko_kaohsiung",
        "hoshinoya_guguan",
    }:
        assert hotels[hotel_id].get("market_scope", "core") == "core"
        assert hotels[hotel_id].get("collection_frequency", "daily") == "daily"

    supplemental = {
        hotel_id
        for hotel_id, row in hotels.items()
        if row.get("market_scope") == "supplemental"
    }
    assert supplemental == {
        "united_hotel_taipei",
        "k_hotel_taipei_changan",
        "tango_hotel_taichung",
        "tango_hotel_taipei_jiantan",
        "tango_hotel_taipei_xinyi",
        "tango_hotel_taipei_shilin",
        "tango_hotel_taipei_linsen",
        "tango_hotel_taipei_changan",
        "tango_hotel_taipei_fuhsing",
        "tango_hotel_taipei_nanshi",
    }


def test_priority_recovers_only_uncovered_taipei_core_hotels(monkeypatch, tmp_path):
    def hotel(hotel_id, **updates):
        fields = {
            "id": hotel_id, "name": hotel_id, "short_name": hotel_id,
            "city": "Taipei", "country": "TW", "booking_url": "https://example.com", "adapter": "test",
        }
        return Hotel(**(fields | updates))

    hotels = [
        hotel("low"), hotel("high_outside", city="Taichung"), hotel("covered"),
        hotel("priority"), hotel("supplemental", market_scope="supplemental", collection_frequency="weekly"),
        hotel("pinned", priority_track=True), hotel("ota_only"),
    ]
    path = tmp_path / "history.jsonl"
    base = {
        "queried_at": "2026-12-09T07:00:00Z", "status": "live", "source_platform": "official",
        "check_in": "2026-12-12", "check_out": "2026-12-13",
        "rooms": 1, "adults": 2, "children": 0, "nights": 1, "currency": "TWD",
    }
    rows = [
        base | {"hotel_id": item.id, "total_twd": 5000 if item.id == "low" else 6000}
        for item in hotels if item.id not in {"pinned", "ota_only"}
    ]
    # Unknown sources cannot qualify a hotel or suppress a real recovery.
    for source in (None, "", "unknown"):
        rows.append(base | {"hotel_id": "ota_only", "total_twd": 9000, "source_platform": source})
        rows.append(base | {"hotel_id": "pinned", "total_twd": 9000, "source_platform": source,
                            "queried_at": "2026-12-10T22:30:00Z"})
    rows.extend([
        base | {"hotel_id": "covered", "check_in": "2026-12-12", "check_out": "2026-12-13",
                "total_twd": 6000, "queried_at": "2026-12-10T22:30:00Z"},
        base | {"hotel_id": "ota_only", "total_twd": 9000, "source_platform": "booking_com"},
        base | {"hotel_id": "priority", "total_twd": 9000, "queried_at": "2026-12-10T22:30:00Z",
                "source_platform": "booking_com"},
    ])
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    settings = Settings(
        local_data_path=path, lead_days="1", priority_only=True,
        adapter_health_path=tmp_path / "health.json", diagnostic_snapshot_dir=tmp_path / "diag",
    )
    started = datetime(2026, 12, 11, 7, 43, tzinfo=UTC)
    attempts = []

    class Recorder(EmptyScraper):
        async def fetch_rates(self, hotel, check_in, check_out, adults=2):
            attempts.append(hotel.id)
            return []

    monkeypatch.setattr(daily_rates, "load_hotels", lambda: hotels)
    monkeypatch.setattr(daily_rates, "get_scraper", lambda *args: Recorder())
    monkeypatch.setattr(daily_rates, "get_store", lambda settings: MemoryStore())
    qualified, covered = daily_rates.priority_hotel_coverage(hotels, settings, started)
    assert qualified == {"high_outside", "covered", "priority", "pinned"}
    assert covered == {"covered"}
    ordered = sorted(hotels, key=lambda item: daily_rates.collection_priority(item, qualified))
    assert [item.id for item in ordered[:4]] == ["pinned", "covered", "priority", "high_outside"]

    result = asyncio.run(daily_rates.run_daily_rates(settings, started_at=started))
    assert attempts == ["pinned", "priority"]
    assert result.priority_already_covered == ["covered"]
    gaps = result.core_missing_dates
    assert "supplemental" not in gaps
    assert len(gaps["covered"]) == 29
    assert "2026-12-09" not in [d.isoformat() for d in gaps["covered"]]
    assert gaps["covered"][-1].isoformat() == "2026-12-10"
    assert len(gaps["ota_only"]) == len(gaps["pinned"]) == 30
    assert gaps["pinned"][0].isoformat() == "2026-11-11"
    assert result.priority_live_rows == {"priority": 0, "pinned": 0}


def test_daily_job_checks_all_dates_without_cooling_down_on_empty_availability(monkeypatch, tmp_path):
    hotel = Hotel(
        id="empty_hotel",
        name="Empty Hotel",
        short_name="Empty",
        city="Taipei",
        country="TW",
        booking_url="https://example.com",
        adapter="empty",
    )
    scraper = EmptyScraper()
    store = MemoryStore()
    monkeypatch.setattr(daily_rates, "load_hotels", lambda: [hotel])
    monkeypatch.setattr(daily_rates, "get_scraper", lambda adapter, settings: scraper)
    monkeypatch.setattr(daily_rates, "get_store", lambda settings: store)

    result = asyncio.run(
        daily_rates.run_daily_rates(
            Settings(
                demo_mode=False,
                lead_days="1,7,14,30,60,90",
                adapter_health_path=tmp_path / "health.json",
                diagnostic_snapshot_dir=tmp_path / "diagnostics",
            )
        )
    )

    assert scraper.calls == 6
    assert scraper.closed is True
    assert result.observations == 0
    assert len(result.failures) == 6
    assert {failure["lead_days"] for failure in result.failures} == {"1", "7", "14", "30", "60", "90"}
    assert all(failure["error"] == "No public rates returned" for failure in result.failures)
    health = __import__("json").loads((tmp_path / "health.json").read_text(encoding="utf-8"))
    record = health["adapters"]["empty:empty_hotel"]
    assert record["empty_responses"] == 6
    assert {lead for day in record["daily"].values() for lead in day["empty_by_lead_days"]} == {
        "1", "7", "14", "30", "60", "90"
    }
    assert record["failures"] == 0
    assert record["cooldown_until"] is None


def test_capella_revisits_two_check_in_dates_on_consecutive_days(monkeypatch, tmp_path):
    class RecordingScraper(EmptyScraper):
        def __init__(self):
            super().__init__()
            self.dates = []

        async def fetch_rates(self, hotel, check_in, check_out, adults=2):
            self.dates.append(check_in)
            return await super().fetch_rates(hotel, check_in, check_out, adults)

    capella = next(hotel for hotel in load_hotels(Path("config/hotels.daily.yaml")) if hotel.id == "capella_taipei")
    assert capella.market_scope == "core"
    assert capella.collection_frequency == "daily"
    scraper = RecordingScraper()
    monkeypatch.setattr(daily_rates, "load_hotels", lambda: [capella])
    monkeypatch.setattr(daily_rates, "get_scraper", lambda *args: scraper)
    monkeypatch.setattr(daily_rates, "get_store", lambda settings: MemoryStore())
    settings = Settings(
        demo_mode=False,
        lead_days="1,7,14,30,60,90",
        adapter_health_path=tmp_path / "health.json",
        diagnostic_snapshot_dir=tmp_path / "diagnostics",
    )

    previous = asyncio.run(daily_rates.run_daily_rates(
        settings, started_at=datetime(2026, 12, 7, 22, 17, tzinfo=UTC)
    ))
    previous_dates = scraper.dates.copy()
    scraper.dates.clear()
    asyncio.run(daily_rates.run_daily_rates(
        settings, started_at=datetime(2026, 12, 8, 22, 17, tzinfo=UTC)
    ))

    assert [failure["lead_days"] for failure in previous.failures] == ["1", "7", "14", "30", "60", "90", "2", "8"]
    assert sorted(day.isoformat() for day in set(previous_dates) & set(scraper.dates)) == [
        "2026-12-10", "2026-12-16"
    ]

    scraper.dates.clear()
    limited = asyncio.run(daily_rates.run_daily_rates(
        settings.model_copy(update={"lead_days": "7,8"}),
        started_at=datetime(2026, 12, 8, 22, 17, tzinfo=UTC),
    ))
    assert [failure["lead_days"] for failure in limited.failures] == ["7", "8"]


@pytest.mark.parametrize("cleanup_error", [False, True])
@pytest.mark.parametrize("hour, expected", [(15, [1, 7]), (16, [0, 6])])
def test_daily_job_assigns_one_run_id_and_schedule_to_all_rows(monkeypatch, tmp_path, hour, expected, cleanup_error):
    queried = datetime(2026, 10, 7, hour, tzinfo=UTC)
    class SuccessfulScraper:
        def __init__(self, first):
            self.first = first

        async def fetch_rates(self, hotel, check_in, check_out, adults=2):
            from decimal import Decimal

            from app.models import RateObservation, ScrapeStatus

            return [
                RateObservation(
                    observation_id=f"{hotel.id}-{check_in}",
                    queried_at=queried,
                    check_in=check_in,
                    check_out=check_out,
                    lead_days=(check_in - queried.date()).days,
                    hotel_id=hotel.id,
                    hotel_name=hotel.name,
                    room_type_code="ROOM",
                    room_type_name="Room",
                    rate_plan_code="BAR",
                    rate_plan_name="BAR",
                    total_price=Decimal("10000"),
                    currency="TWD",
                    source_url="https://example.com",
                    status=ScrapeStatus.LIVE,
                )
            ]

        async def close(self):
            if cleanup_error and self.first:
                raise RuntimeError("secret")

    hotel = Hotel(
        id="hotel",
        name="Hotel",
        short_name="Hotel",
        city="Taipei",
        country="TW",
        booking_url="https://example.com",
        adapter="test",
    )
    store = MemoryStore()
    hotels = [hotel, hotel.model_copy(update={"id": "second"})]
    scrapers = iter([SuccessfulScraper(True), SuccessfulScraper(False)])
    monkeypatch.setattr(daily_rates, "load_hotels", lambda: hotels)
    monkeypatch.setattr(daily_rates, "get_scraper", lambda *args: next(scrapers))
    monkeypatch.setattr(daily_rates, "get_store", lambda settings: store)

    result = asyncio.run(daily_rates.run_daily_rates(
        Settings(
            demo_mode=False,
            lead_days="1,7",
            rate_run_id="workflow-123",
            adapter_health_path=tmp_path / "health.json",
            diagnostic_snapshot_dir=tmp_path / "diagnostics",
        ),
        started_at=datetime(2026, 10, 7, 15, 0, tzinfo=UTC),
    ))

    assert result.observations == 4
    assert [row.hotel_id for row in store.rows] == ["hotel", "hotel", "second", "second"]
    assert result.failures == ([{
        "hotel_id": "hotel", "lead_days": "", "error": "Scraper cleanup failed (RuntimeError)",
    }] if cleanup_error else [])
    health = json.loads((tmp_path / "health.json").read_bytes())["adapters"]
    assert all(r["last_status"] == "success" and not r["cooldown_until"] for r in health.values())
    assert {row.run_id for row in store.rows} == {"workflow-123"}
    assert all(row.scheduled_for is not None for row in store.rows)
    assert [row.check_in.isoformat() for row in store.rows] == ["2026-10-08", "2026-10-14"] * 2
    assert [row.lead_days for row in store.rows] == expected * 2


def test_daily_job_skips_supplemental_weekly_hotels_outside_sunday(monkeypatch, tmp_path):
    hotel = Hotel(
        id="supplemental_hotel",
        name="Supplemental Hotel",
        short_name="Supplemental",
        city="Taipei",
        country="TW",
        booking_url="https://example.com",
        adapter="test",
        market_scope="supplemental",
        collection_frequency="weekly",
    )
    store = MemoryStore()
    monkeypatch.setattr(daily_rates, "load_hotels", lambda: [hotel])
    monkeypatch.setattr(
        daily_rates,
        "get_scraper",
        lambda *args: (_ for _ in ()).throw(AssertionError("weekly hotel should be skipped")),
    )
    monkeypatch.setattr(daily_rates, "get_store", lambda settings: store)

    result = asyncio.run(
        daily_rates.run_daily_rates(
            Settings(
                demo_mode=False,
                lead_days="1",
                adapter_health_path=tmp_path / "health.json",
                diagnostic_snapshot_dir=tmp_path / "diagnostics",
            ),
            # 2026-11-16 06:17 in Asia/Taipei is a Monday.
            started_at=datetime(2026, 11, 15, 22, 17, tzinfo=UTC),
        )
    )

    assert result.observations == 0
    assert result.failures == []
    assert store.rows == []


@pytest.mark.parametrize("hotel_id, leads", [
    ("supplemental_hotel", {"14", "60"}),
    ("tango_hotel_taipei_linsen", {"60"}),
])
def test_weekly_supplemental_hotels_collect_only_representative_lead_days(monkeypatch, tmp_path, hotel_id, leads):
    hotel = Hotel(
        id=hotel_id,
        name="Supplemental Hotel",
        short_name="Supplemental",
        city="Taipei",
        country="TW",
        booking_url="https://example.com",
        adapter="test",
        market_scope="supplemental",
        collection_frequency="weekly",
    )
    scraper = EmptyScraper()
    store = MemoryStore()
    monkeypatch.setattr(daily_rates, "load_hotels", lambda: [hotel])
    monkeypatch.setattr(daily_rates, "get_scraper", lambda *args: scraper)
    monkeypatch.setattr(daily_rates, "get_store", lambda settings: store)

    result = asyncio.run(
        daily_rates.run_daily_rates(
            Settings(
                demo_mode=False,
                lead_days="1,7,14,30,60,90",
                adapter_health_path=tmp_path / "health.json",
                diagnostic_snapshot_dir=tmp_path / "diagnostics",
            ),
            # 2026-11-15 06:17 in Asia/Taipei is a Sunday.
            started_at=datetime(2026, 11, 14, 22, 17, tzinfo=UTC),
        )
    )

    assert scraper.calls == len(leads)
    assert scraper.closed is True
    assert {failure["lead_days"] for failure in result.failures} == leads


def test_invalid_prices_cannot_count_as_official_coverage():
    from services.pricing import nightly_adr_twd

    for invalid in ("NaN", "Infinity", "-Infinity", "sNaN"):
        assert nightly_adr_twd({"total_twd": invalid, "nights": 1}) is None


def test_daily_stops_remaining_dates_when_first_failure_starts_cooldown(monkeypatch, tmp_path):
    class FailingScraper(EmptyScraper):
        async def fetch_rates(self, *args, **kwargs):
            self.calls += 1
            raise TimeoutError("timeout")

    scraper = FailingScraper()
    hotel = Hotel(id="test", name="Test", short_name="Test", city="Taipei",
                  country="TW", booking_url="https://example.com", adapter="test")
    monkeypatch.setattr(daily_rates, "load_hotels", lambda: [hotel])
    monkeypatch.setattr(daily_rates, "get_scraper", lambda *args: scraper)
    monkeypatch.setattr(daily_rates, "get_store", lambda *args: MemoryStore())
    settings = Settings(local_data_path=tmp_path / "history.jsonl", lead_days="1,7,14",
                        backoff_failure_threshold=1, adapter_health_path=tmp_path / "health.json",
                        diagnostic_snapshot_dir=tmp_path / "diag")
    asyncio.run(daily_rates.run_daily_rates(settings))
    assert scraper.calls == 1
    assert scraper.closed


def test_priority_live_and_saved_rates_share_eligibility():
    from types import SimpleNamespace

    valid = dict(status="live", source_platform="official", adults=2, children=0,
                 rooms=1, total_twd=12000, nights=2)
    for convert in (dict, SimpleNamespace):
        assert daily_rates.priority_nightly_price(convert(**valid)) == 6000
        for change in (dict(source_platform=""), dict(source_platform="booking_com"),
                       dict(status="demo"), dict(adults=1), dict(children=1),
                       dict(rooms=2), dict(total_twd=0), dict(total_twd="NaN")):
            assert daily_rates.priority_nightly_price(convert(**(valid | change))) is None


def test_okura_three_day_pilot_is_bounded_and_skips_recovery():
    hotels = load_hotels(Path("config/hotels.daily.yaml"))
    regular = (1, 7, 14, 30, 60, 90)
    okura = next(h for h in hotels if h.id == "okura_prestige_taipei")
    extra = daily_rates.extra_stay_days
    assert extra(okura, regular, False) == (3,)
    assert extra(okura, regular, True) == ()
    assert extra(okura, regular + (3,), False) == ()
    assert extra(okura, (1,), False) == ()
    assert extra(okura.model_copy(update={"market_scope": "supplemental"}), regular, False) == ()
    assert extra(okura.model_copy(update={"extra_lead_day": None}), regular, False) == ()


@pytest.mark.parametrize("mixed", [False, True])
def test_extra_date_requires_valid_matching_offers_on_every_regular_date(monkeypatch, tmp_path, mixed):
    from app.models import RateObservation

    hotel = next(h for h in load_hotels(Path("config/hotels.daily.yaml")) if h.adapter == "okura")
    started = datetime(2026, 12, 16, 1, tzinfo=UTC)
    monkeypatch.setattr(daily_rates, "load_hotels", lambda: [hotel])
    monkeypatch.setattr(daily_rates, "get_store", lambda settings: store)
    settings = Settings(demo_mode=False, lead_days="1,7", local_data_path=tmp_path / "prices.jsonl",
                        adapter_health_path=tmp_path / "health.json", diagnostic_snapshot_dir=tmp_path / "diag")

    class Recorder(EmptyScraper):
        async def fetch_rates(self, hotel, check_in, check_out, adults=2):
            lead = (check_in - started.date()).days
            calls.append(lead)
            offer = RateObservation(
                observation_id=str(lead), queried_at=started, check_in=check_in, check_out=check_out,
                lead_days=lead, hotel_id=hotel.id, hotel_name=hotel.name, room_type_code="R",
                room_type_name="Room", rate_plan_code="BAR", rate_plan_name="BAR",
                total_price=8000, currency="TWD", source_url="https://example.com", status="live",
            )
            if lead != 1 or not override:
                return [offer]
            altered = offer.model_copy(update=override)
            return [altered, offer] if mixed else [altered]

    monkeypatch.setattr(daily_rates, "get_scraper", lambda *args: Recorder())
    for override in ({}, {"source_platform": "booking_com"}, {"source_platform": "unknown"},
                     {"check_in": started.date()},
                     {"hotel_id": "other"}, {"status": "unavailable"}, {"total_price": 0},
                     {"adults": 1}, {"children": 1}, {"rooms": 2}, {"nights": 2}):
        mismatch = override.keys() & {"source_platform", "check_in", "hotel_id", "adults", "children", "rooms", "nights"}
        if mixed and not mismatch:
            continue
        calls = []
        store = MemoryStore()
        result = asyncio.run(daily_rates.run_daily_rates(settings, started_at=started))
        assert all(row.source_platform == "official" for row in store.rows)
        if mixed:
            assert [row.lead_days for row in store.rows] == [1, 7]
            assert store.rows[0].adults == 2 and store.rows[0].rooms == 1
            assert "Excluded 1" in result.failures[0]["error"]
        elif mismatch:
            assert [row.lead_days for row in store.rows] == [7]
            assert "requested hotel" in result.failures[0]["error"]
        elif override:
            assert [row.lead_days for row in store.rows] == [1, 7]
            assert "No valid live official price" in result.failures[0]["error"]
        assert calls == ([1, 7] if override else [1, 7, 3])


def test_nangang_exhibition_pilot_matches_lead_and_excludes_other_holidays():
    from datetime import date, timedelta

    hotel = next(h for h in load_hotels() if h.id == "grand_hilai_taipei")

    def extra(stay, recovery=False):
        today = date.fromisoformat(stay) - timedelta(days=21)
        return daily_rates.extra_stay_days(hotel, (1, 7, 14, 30, 60, 90), recovery, today)

    assert extra("2027-01-21") == extra("2027-01-24") == (21,)
    assert extra("2027-01-14") == (21,)
    assert extra("2027-01-21", True) == ()
    assert extra("2027-01-20") == extra("2027-01-25") == ()
    assert extra("2027-01-02") == ()


def test_mandarin_45_day_pilot_requires_both_neighboring_dates():
    hotels = load_hotels(Path("config/hotels.daily.yaml"))
    pilots = [hotel for hotel in hotels if hotel.extra_lead_day == 45]
    assert [hotel.id for hotel in pilots] == ["mo_taipei"]
    hotel = pilots[0]
    regular = (1, 7, 14, 30, 60, 90)
    extra = daily_rates.extra_stay_days
    assert extra(hotel, regular, False) == (45,)
    assert extra(hotel, regular, True) == ()
    assert extra(hotel, regular + (45,), False) == ()
    assert extra(hotel, (1, 7, 30), False) == ()
    assert extra(hotel, (1, 7, 60), False) == ()


def test_off_schedule_or_invalid_stays_do_not_suppress_taipei_recovery(tmp_path):
    hotel = next(h for h in load_hotels(Path("config/hotels.daily.yaml")) if h.id == "mo_taipei")
    path = tmp_path / "prices.jsonl"
    settings = Settings(local_data_path=path, lead_days="1,7", priority_only=True, demo_mode=False)
    now = datetime(2026, 12, 11, 7, 43, tzinfo=UTC)
    base = dict(hotel_id=hotel.id, queried_at="2026-12-10T22:30:00Z", status="live",
                source_platform="official", rooms=1, adults=2, children=0, nights=1, total_twd=9000)
    for arrival, departure, expected in [
        ("2026-12-11", "2026-12-12", set()),
        ("2026-12-14", "2026-12-15", set()),
        ("2026-12-12", "2026-12-14", set()),
        (None, None, set()),
        ("2026-12-18", "2026-12-19", {hotel.id}),
    ]:
        path.write_text(json.dumps(dict(base, check_in=arrival, check_out=departure)), encoding="utf8")
        assert daily_rates.priority_hotel_coverage([hotel], settings, now)[1] == expected


@pytest.mark.parametrize("hotel_id, lead", [
    ("the_gaia_taipei", 120),
    ("palais_de_chine", 180),
])
def test_long_range_pilot_requires_full_daily_sweep(hotel_id, lead):
    hotels = load_hotels(Path("config/hotels.daily.yaml"))
    pilots = [h for h in hotels if h.extra_lead_day == lead]
    assert [h.id for h in pilots] == [hotel_id]
    hotel = pilots[0]
    regular = (1, 7, 14, 30, 60, 90)
    extra = daily_rates.extra_stay_days
    assert extra(hotel, regular, False) == (lead,)
    assert extra(hotel, regular, True) == ()
    assert extra(hotel, regular + (lead,), False) == ()
    for omitted in regular:
        assert extra(hotel, tuple(d for d in regular if d != omitted), False) == ()


def test_nangang_post_show_pilot_skips_holidays_and_limits_each_weekday():
    from datetime import date, timedelta

    hotel = next(h for h in load_hotels() if h.id == "grand_hilai_taipei")
    regular = (1, 7, 14, 30, 60, 90)
    start = date(2027, 1, 25)
    stays = [start + timedelta(days=n) for n in range(35)]
    selected = [stay for stay in stays if daily_rates.extra_stay_days(
        hotel, regular, False, stay - timedelta(days=21)
    )]
    assert selected == [date(2027, 2, day) for day in range(11, 15)]
    assert not daily_rates.extra_stay_days(hotel, regular, True, date(2027, 1, 21))


def test_historical_priority_requires_future_stay_on_taipei_query_day(tmp_path):
    hotel = next(h for h in load_hotels() if h.enabled and not h.priority_track
                 and h.collection_frequency == "daily" and h.market_scope == "core")
    path = tmp_path / "history.jsonl"
    settings = Settings(local_data_path=path, demo_mode=False, storage_backend="local")
    now = datetime(2026, 12, 14, 1, tzinfo=UTC)
    row = dict(hotel_id=hotel.id, queried_at="2026-12-10T16:01:00Z", status="live",
               source_platform="official", rooms=1, adults=2, children=0, nights=1, total_twd=9000)
    for arrival, departure, valid in [
        (None, None, False),
        ("2026-12-11", "2026-12-12", False),
        ("2026-12-12", "2026-12-14", False),
        ("2026-12-12", "2026-12-13", True),
    ]:
        path.write_text(json.dumps(dict(row, check_in=arrival, check_out=departure)), encoding="utf8")
        gaps = {}
        qualified, _ = daily_rates.priority_hotel_coverage([hotel], settings, now, missing_dates=gaps)
        assert (hotel.id in qualified) == valid
        assert (now.date().replace(day=11) not in gaps[hotel.id]) == valid


def test_weekly_fetch_error_stops_remaining_dates_and_preserves_diagnostics(monkeypatch, tmp_path):
    class BrokenScraper(EmptyScraper):
        async def fetch_rates(self, *args, **kwargs):
            self.calls += 1
            raise TimeoutError("weekly source unavailable")

    hotel = next(h for h in load_hotels() if h.id == "united_hotel_taipei")
    scraper = BrokenScraper()
    monkeypatch.setattr(daily_rates, "load_hotels", lambda: [hotel])
    monkeypatch.setattr(daily_rates, "get_scraper", lambda *args: scraper)
    monkeypatch.setattr(daily_rates, "get_store", lambda settings: MemoryStore())
    settings = Settings(demo_mode=False, lead_days="14,60", backoff_failure_threshold=2,
                        adapter_health_path=tmp_path / "health.json",
                        diagnostic_snapshot_dir=tmp_path / "diagnostics")
    result = asyncio.run(daily_rates.run_daily_rates(
        settings, started_at=datetime(2026, 12, 20, 1, tzinfo=UTC)))
    assert scraper.calls == 1 and scraper.closed
    assert [failure["lead_days"] for failure in result.failures] == ["14"]
    state = json.loads(settings.adapter_health_path.read_bytes())["adapters"]
    assert state[f"{hotel.adapter}:{hotel.id}"]["failures"] == 1
    assert sum(len(p.read_bytes().splitlines()) for p in settings.diagnostic_snapshot_dir.glob("*.jsonl")) == 1


def test_demo_run_isolated_from_live_health_and_cooldowns(monkeypatch, tmp_path):
    hotel = next(h for h in load_hotels() if h.id == "mo_taipei")
    monkeypatch.setattr(daily_rates, "load_hotels", lambda: [hotel])
    monkeypatch.setattr(daily_rates, "get_store", lambda settings: MemoryStore())
    settings = Settings(demo_mode=True, lead_days="1", adapter_health_path=tmp_path / "health.json",
                        diagnostic_snapshot_dir=tmp_path / "diagnostics")
    key = f"{hotel.adapter}:{hotel.id}"
    original = json.dumps({"adapters": {key: {"cooldown_until": "2026-12-26T00:00:00Z"}}}).encode()
    settings.adapter_health_path.write_bytes(original)
    result = asyncio.run(daily_rates.run_daily_rates(
        settings, started_at=datetime(2026, 12, 20, 1, tzinfo=UTC)))
    assert result.observations > 0
    assert settings.adapter_health_path.read_bytes() == original
    demo = settings.diagnostic_snapshot_dir / "demo" / "adapter_health.json"
    assert json.loads(demo.read_bytes())["adapters"][key]["successes"] == 1


def test_local_demo_reads_and_writes_outside_live_partitions(monkeypatch, tmp_path):
    hotel = next(h for h in load_hotels() if h.id == "mo_taipei")
    monkeypatch.setattr(daily_rates, "load_hotels", lambda: [hotel])
    settings = Settings(demo_mode=True, storage_backend="local", lead_days="1",
                        local_data_path=tmp_path / "rates", diagnostic_snapshot_dir=tmp_path / "diag")
    live = settings.model_copy(update={"demo_mode": False})
    result = asyncio.run(daily_rates.run_daily_rates(settings))
    rows = daily_rates.get_store(settings).read_all()
    assert result.observations == len(rows) > 0
    assert all(row.status == "demo" for row in rows)
    assert not live.local_data_path.exists()
    assert daily_rates.get_store(live).read_all() == []


def test_priority_recovery_retains_taipei_hotels_without_recent_prices(tmp_path):
    settings = Settings(local_data_path=tmp_path, demo_mode=False, storage_backend="local", priority_only=True)
    priority, covered = daily_rates.priority_hotel_coverage(load_hotels(), settings, datetime.now(UTC))
    assert {"grand_mayfull_taipei", "hotel_metropolitan_premier_taipei",
            "mitsui_garden_taipei_zhongxiao"} <= priority - covered


@pytest.mark.parametrize("case", ["recover", "cooling", "ota", "old", "normal", "http", "other_stage", "failed14"])
def test_synxis_recovery_uses_recent_direct_fortnight_only(monkeypatch, tmp_path, case):
    hotel = next(h for h in load_hotels(Path("config/hotels.daily.yaml"))
                 if h.id == "mitsui_garden_taipei_zhongxiao")
    now = datetime(2026, 12, 29, 7, 43, tzinfo=UTC)
    path = tmp_path / "rates.jsonl"
    row = dict(hotel_id=hotel.id, queried_at="2026-12-27T14:49:00Z", status="live",
               source_platform="booking_com" if case == "ota" else "official",
               check_in="2027-01-10", check_out="2027-01-11", nights=1, total_twd=6000,
               rooms=1, adults=2, children=0, currency="TWD")
    path.write_text(json.dumps(row) + "\n", encoding="utf-8")
    settings = Settings(local_data_path=path, lead_days="1,7,14,30", demo_mode=False,
                        priority_only=case != "normal", storage_backend="local",
                        adapter_health_path=tmp_path / "health.json", diagnostic_snapshot_dir=tmp_path / "diag")
    health = daily_rates.AdapterHealthStore(settings.adapter_health_path, settings.diagnostic_snapshot_dir)
    error = RuntimeError("timeout")
    error.collection_stage = "navigation" if case == "other_stage" else "room_cards"
    attempt = datetime(2026, 12, 27 if case == "old" else 28, 18, 19, tzinfo=UTC)
    health.record_failure(hotel.adapter, hotel.id, error, 10, 403 if case == "http" else None,
                          now=attempt, lead_days=1)
    if case == "failed14":
        health.record_failure(hotel.adapter, hotel.id, error, 10, now=attempt, lead_days=14)
    if case == "cooling":
        health.data["adapters"][health.key(hotel.adapter, hotel.id)]["cooldown_until"] = "2026-12-29T08:00:00Z"
    attempts = []

    class Recorder(EmptyScraper):
        async def fetch_rates(self, hotel, check_in, check_out, adults=2):
            attempts.append((check_in - now.date()).days)
            return []

    monkeypatch.setattr(daily_rates, "load_hotels", lambda: [hotel])
    monkeypatch.setattr(daily_rates, "get_scraper", lambda *args: Recorder())
    monkeypatch.setattr(daily_rates, "get_store", lambda settings: MemoryStore())
    asyncio.run(daily_rates.run_daily_rates(settings, health_store=health, started_at=now))
    if case == "recover":
        assert attempts == [14, 7, 30]
    elif case in {"cooling", "http"}:
        assert attempts == []
    else:
        assert attempts == [1, 7, 14, 30]


@pytest.mark.parametrize("hours, expected", [
    (0, (1, 7, 14, 30)),
    (13, (14, 7, 30)),
    (22, (14, 7, 30, 1)),
    (36, (14, 7, 30, 1)),
    (37, (1, 7, 14, 30)),
])
def test_delayed_recovery_preserves_new_taipei_stay(hours, expected):
    from datetime import timedelta

    attempt = datetime(2026, 12, 28, 18, 19, tzinfo=UTC)
    record = {"last_status": "failed", "last_attempt_at": attempt.isoformat(),
              "daily": {"2026-12-28": {"failure_stages_by_lead_days": {"1": {"room_cards": 1}}}}}
    leads = (1, 7, 14, 30)
    assert daily_rates.recovery_leads(leads, record, attempt + timedelta(hours=hours)) == expected


def test_recovery_does_not_reuse_earlier_card_failure_after_navigation_error(tmp_path):
    store = daily_rates.AdapterHealthStore(tmp_path / "health.json", tmp_path / "diag")
    for lead, stage in [(1, "room_cards"), (7, "navigation")]:
        error = RuntimeError("private browser details")
        error.collection_stage = stage
        store.record_failure("synxis", "hotel", error, 20,
                             now=datetime(2026, 12, 28, 18, lead, tzinfo=UTC), lead_days=lead)
    record = store.data["adapters"]["synxis:hotel"]
    assert record["last_synxis_failure"] == {"lead_days": 7, "stage": "navigation"}
    leads = (1, 7, 14)
    assert daily_rates.recovery_leads(leads, record, datetime(2026, 12, 29, 9, tzinfo=UTC)) == leads
    store.record_empty("synxis", "hotel", 20)
    assert "last_synxis_failure" not in record


@pytest.mark.parametrize("case, expected", [
    ("expired", [30]), ("cooling", []), ("blocked", []), ("missing_health", []),
    ("empty30", [60]), ("all_attempted", []), ("previous_day", []),
    ("linked", [30]), ("ambiguous", [30]),
])
def test_partial_synxis_recovery_only_samples_one_untouched_date(monkeypatch, tmp_path, case, expected):
    hotel = next(h for h in load_hotels(Path("config/hotels.daily.yaml"))
                 if h.id == "mitsui_garden_taipei_zhongxiao")
    path = tmp_path / "rates.jsonl"
    path.write_text(json.dumps(dict(
        hotel_id=hotel.id, queried_at="2026-12-29T23:00:00Z", status="live",
        source_platform="official", check_in="2026-12-31", check_out="2027-01-01",
        nights=1, total_twd=12113, rooms=1, adults=2, children=0, currency="TWD",
    )) + "\n", encoding="utf-8")
    if case in {"linked", "ambiguous"}:
        original = dict(json.loads(path.read_text(encoding="utf-8")), run_id="morning")
        records = [original]
        if case == "ambiguous":
            records.append(dict(original, run_id="other"))
        path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    settings = Settings(rate_run_id="recovery", local_data_path=path, lead_days="1,7,14,30,60", demo_mode=False,
                        priority_only=True, storage_backend="local",
                        adapter_health_path=tmp_path / "health.json", diagnostic_snapshot_dir=tmp_path / "diag")
    health = daily_rates.AdapterHealthStore(settings.adapter_health_path, settings.diagnostic_snapshot_dir)
    now = datetime(2026, 12, 30, 9, tzinfo=UTC)
    last = datetime(2026, 12, 29 if case == "previous_day" else 30, 2, tzinfo=UTC)
    for lead in (7, 14):
        health.record_failure(hotel.adapter, hotel.id, "gateway", 10, 502, now=last, lead_days=lead)
    record = health.data["adapters"][health.key(hotel.adapter, hotel.id)]
    record["cooldown_until"] = "2026-12-30T10:00:00Z" if case == "cooling" else "2026-12-30T08:00:00Z"
    if case == "blocked":
        record["last_failure_http_status"] = 403
    if case == "missing_health":
        record["daily"] = {}
    if case in {"empty30", "all_attempted"}:
        record["daily"]["2026-12-29"] = {"empty_by_lead_days": {"30": 1}}
    if case == "all_attempted":
        record["daily"]["2026-12-30"]["no_live_price_by_lead_days"] = {"60": 1}
    attempts = []

    class Recorder(EmptyScraper):
        async def fetch_rates(self, hotel, check_in, check_out, adults=2):
            attempts.append((check_in - now.date()).days)
            from app.models import RateObservation

            return [RateObservation(
                observation_id="new", queried_at=now, check_in=check_in, check_out=check_out,
                lead_days=attempts[-1], hotel_id=hotel.id, hotel_name=hotel.name,
                room_type_code="R", room_type_name="Room", rate_plan_code="BAR",
                rate_plan_name="BAR", total_price=8000, currency="TWD",
                source_url="https://example.com", status="live",
            )]

    monkeypatch.setattr(daily_rates, "load_hotels", lambda: [hotel])
    monkeypatch.setattr(daily_rates, "get_scraper", lambda *args: Recorder())
    store = MemoryStore()
    monkeypatch.setattr(daily_rates, "get_store", lambda settings: store)
    result = asyncio.run(daily_rates.run_daily_rates(settings, health_store=health, started_at=now))
    assert attempts == expected
    if expected:
        recovered = store.rows[0].model_dump(mode="json")
        if case == "linked":
            from scripts.build_static_data import _latest_batch
            from scripts.build_warehouse_analysis import _latest_stream_rows

            assert recovered["run_id"] == "supplement:morning:recovery"
            for select in (_latest_batch, _latest_stream_rows):
                assert select([original, recovered]) == [original, recovered]
        else:
            assert recovered["run_id"] == "recovery"
    assert result.priority_already_covered == ([] if expected else [hotel.id])
