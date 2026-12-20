import json
from datetime import UTC, date, datetime
from decimal import Decimal

from app.models import RateObservation, ScrapeStatus
from services.deduplication import deduplicate_observations, observation_natural_key
from storage.local_jsonl import LocalJsonlStore


def observation(*, observation_id: str, queried_at: datetime, price: str = "10000"):
    return RateObservation(
        observation_id=observation_id,
        run_id=f"run-{observation_id}",
        scheduled_for=queried_at,
        queried_at=queried_at,
        check_in=date(2026, 10, 1),
        check_out=date(2026, 10, 2),
        lead_days=7,
        hotel_id="hotel",
        hotel_name="Hotel",
        room_type_code="ROOM",
        room_type_name="Room",
        rate_plan_code="BAR",
        rate_plan_name="Best Available Rate",
        total_price=Decimal(price),
        currency="TWD",
        source_url="https://example.com",
        status=ScrapeStatus.LIVE,
    )


def test_natural_key_uses_queried_calendar_date_not_exact_time():
    morning = observation(
        observation_id="morning", queried_at=datetime(2026, 9, 24, 1, tzinfo=UTC)
    )
    evening = observation(
        observation_id="evening", queried_at=datetime(2026, 9, 24, 20, tzinfo=UTC)
    )

    assert observation_natural_key(morning) == observation_natural_key(evening)
    assert deduplicate_observations([morning, evening]) == [evening]


def test_natural_key_keeps_source_stay_occupancy_and_currency_distinct():
    base = observation(
        observation_id="base", queried_at=datetime(2026, 9, 24, 1, tzinfo=UTC)
    ).model_dump(mode="json")
    variants = [
        {**base, "observation_id": "source", "source_platform": "booking_com"},
        {**base, "observation_id": "checkout", "check_out": "2026-10-03"},
        {**base, "observation_id": "rooms", "rooms": 2},
        {**base, "observation_id": "adults", "adults": 1},
        {**base, "observation_id": "children", "children": 1},
        {**base, "observation_id": "currency", "currency": "USD"},
    ]

    keys = {observation_natural_key(row) for row in [base, *variants]}

    assert len(keys) == 7
    assert len(deduplicate_observations([base, *variants])) == 7


def test_natural_key_applies_model_defaults_to_legacy_rows():
    current = observation(
        observation_id="current", queried_at=datetime(2026, 9, 24, 1, tzinfo=UTC)
    ).model_dump(mode="json")
    legacy = {
        key: value
        for key, value in current.items()
        if key not in {"source_platform", "rooms", "adults", "children"}
    }

    assert observation_natural_key(legacy) == observation_natural_key(current)


def test_natural_key_normalizes_platform_and_taiwan_currency_alias():
    base = observation(
        observation_id="base", queried_at=datetime(2026, 9, 24, 1, tzinfo=UTC)
    ).model_dump(mode="json")
    alias = {**base, "source_platform": " OFFICIAL ", "currency": "ntd"}

    assert observation_natural_key(alias) == observation_natural_key(base)


def test_local_jsonl_store_deduplicates_existing_and_current_batch(tmp_path):
    path = tmp_path / "rates.jsonl"
    store = LocalJsonlStore(path)
    first = observation(
        observation_id="first", queried_at=datetime(2026, 9, 24, 1, tzinfo=UTC)
    )
    duplicate = observation(
        observation_id="duplicate", queried_at=datetime(2026, 9, 24, 20, tzinfo=UTC)
    )

    assert store.append([first, duplicate]) == 1
    assert store.append([duplicate]) == 0
    saved = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert [row["observation_id"] for row in saved] == ["first"]
    assert saved[0]["run_id"] == "run-first"
    assert saved[0]["scheduled_for"].startswith("2026-09-24T01:00:00")


def test_local_jsonl_store_partitions_production_history_by_query_day(tmp_path):
    store = LocalJsonlStore(tmp_path / "rates")
    september = observation(
        observation_id="september", queried_at=datetime(2026, 9, 30, 23, tzinfo=UTC)
    )
    october = observation(
        observation_id="october", queried_at=datetime(2026, 10, 1, 1, tzinfo=UTC)
    )

    assert store.append([september, october]) == 2
    assert sorted(
        path.relative_to(tmp_path / "rates").as_posix()
        for path in (tmp_path / "rates").glob("????-??/????-??-??.jsonl")
    ) == [
        "2026-09/2026-09-30.jsonl",
        "2026-10/2026-10-01.jsonl",
    ]
    assert {row.observation_id for row in store.read_all()} == {"september", "october"}


def test_latest_compares_instants_across_offsets_and_fractional_seconds():
    early = {"queried_at": "2026-12-20T09:00:00+08:00"}
    middle = {"queried_at": "2026-12-20T01:30:00Z"}
    latest = {"queried_at": "2026-12-20T01:30:00.100Z"}
    broken = {"queried_at": "2026-12-20Tunknown"}
    rows = [early, middle, latest, broken]
    assert deduplicate_observations(rows) == [latest]
    assert deduplicate_observations(reversed(rows)) == [latest]
    assert deduplicate_observations(rows, keep="first") == [early]


def test_equivalent_timestamp_encodings_keep_last_input_on_tie():
    utc = {"queried_at": datetime(2026, 12, 20, 1, tzinfo=UTC)}
    local = {"queried_at": "2026-12-20T09:00:00+08:00"}
    assert deduplicate_observations([local, utc]) == [utc]
    assert deduplicate_observations([utc, local]) == [local]
