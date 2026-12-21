import json
from datetime import UTC, datetime, timedelta

from services.adapter_health import AdapterHealthStore, BackoffPolicy, safe_reason


def store(tmp_path, **policy):
    return AdapterHealthStore(
        tmp_path / "health.json",
        tmp_path / "diagnostics",
        BackoffPolicy(**policy),
    )


def test_success_metrics_are_persisted(tmp_path):
    health = store(tmp_path)
    now = datetime(2026, 9, 24, tzinfo=UTC)
    health.record_success("synxis", "hotel-a", 125.5, now)

    reloaded = store(tmp_path)
    record = reloaded.data["adapters"]["synxis:hotel-a"]
    assert record["attempts"] == 1
    assert record["success_rate"] == 1
    assert record["average_response_ms"] == 125.5
    assert record["daily"]["2026-09-24"]["successes"] == 1


def test_generic_failures_trigger_exponential_backoff(tmp_path):
    health = store(tmp_path, failure_threshold=2, base_minutes=10)
    now = datetime(2026, 9, 24, tzinfo=UTC)
    assert health.record_failure("stub", "hotel-a", "empty", 10, now=now) is None
    cooldown = health.record_failure("stub", "hotel-a", "empty", 20, now=now)
    assert cooldown == now + timedelta(minutes=10)
    assert health.cooldown_until("stub", "hotel-a", now) == cooldown
    assert health.cooldown_until("stub", "hotel-a", cooldown) is None


def test_empty_availability_is_tracked_without_failure_or_cooldown(tmp_path):
    health = store(tmp_path, failure_threshold=2, base_minutes=10)
    now = datetime(2026, 9, 24, tzinfo=UTC)

    health.record_failure("stub", "hotel-a", "temporary parser error", 10, now=now)
    health.record_empty("stub", "hotel-a", 20, now=now + timedelta(minutes=1))
    health.record_empty("stub", "hotel-a", 30, now=now + timedelta(minutes=2))

    record = health.data["adapters"]["stub:hotel-a"]
    assert record["attempts"] == 3
    assert record["failures"] == 1
    assert record["empty_responses"] == 2
    assert record["consecutive_failures"] == 0
    assert record["last_status"] == "empty"
    assert record["cooldown_until"] is None
    assert record["daily"]["2026-09-24"]["empty"] == 2

    health.record_success("stub", "hotel-a", 40, now + timedelta(minutes=3))
    assert record["success_rate"] == 0.5
    assert record["daily"]["2026-09-24"]["success_rate"] == 0.5


def test_403_creates_cooldown_and_redacted_diagnostic(tmp_path):
    health = store(tmp_path, blocked_base_minutes=30)
    now = datetime(2026, 9, 24, tzinfo=UTC)
    cooldown = health.record_failure(
        "booking_com", "hotel-a", "HTTP 403 https://x.test/?token=secret", 50,
        status_code=403, now=now,
    )
    assert cooldown == now + timedelta(minutes=30)
    line = (tmp_path / "diagnostics" / "2026-09-24.jsonl").read_text(encoding="utf-8")
    snapshot = json.loads(line)
    assert snapshot["status_code"] == 403
    assert "secret" not in snapshot["reason"]
    assert "[redacted]" in snapshot["reason"]


def test_safe_reason_redacts_authorization():
    assert "abc123" not in safe_reason("Authorization: Bearer abc123")


def test_health_only_run_retains_http_status_without_error_text(tmp_path):
    health = store(tmp_path)
    health.record_failure("stub", "a", RuntimeError("HTTP 503 token=private"), 10)
    health = store(tmp_path)
    record = health.data["adapters"]["stub:a"]
    assert record["last_failure_http_status"] == 503
    assert "private" not in json.dumps(health.data)
    health.record_failure("stub", "a", TimeoutError(), 10)
    assert record["last_failure_http_status"] is None
    health.record_failure("stub", "a", "blocked", 10, status_code=403)
    assert record["last_failure_http_status"] == 403
    health.record_empty("stub", "a", 10)
    assert "last_failure_http_status" not in record
    health.record_failure("stub", "a", "limited", 10, status_code=429)
    health.record_success("stub", "a", 10)
    assert "last_failure_http_status" not in store(tmp_path).data["adapters"]["stub:a"]


def test_daily_failures_keep_lead_counts_after_success_without_guessing_missing_leads(tmp_path):
    health = store(tmp_path, failure_threshold=10)
    now = datetime(2026, 12, 21, 1, tzinfo=UTC)
    for lead in (90, 120, 90, None):
        health.record_failure("stub", "a", TimeoutError(), 10, now=now, lead_days=lead)
    health.record_success("stub", "a", 10, now)
    record = store(tmp_path).data["adapters"]["stub:a"]
    assert record["last_status"] == "success"
    day = record["daily"]["2026-12-21"]
    assert day["failures"] == 4
    assert day["failures_by_lead_days"] == {"90": 2, "120": 1}


def test_empty_and_unpriced_results_are_distinct_after_recovery(tmp_path):
    health = store(tmp_path)
    now = datetime(2026, 12, 21, 1, tzinfo=UTC)
    health.record_empty("stub", "a", 10, now, lead_days=7)
    health.record_empty("stub", "a", 10, now, reason="No live price", lead_days=7, returned_rows=True)
    health.record_success("stub", "a", 10, now)
    day = store(tmp_path).data["adapters"]["stub:a"]["daily"]["2026-12-21"]
    assert day["empty_by_lead_days"] == {"7": 1}
    assert day["no_live_price_by_lead_days"] == {"7": 1}
    assert day["empty"] == 2
    assert day["failures"] == 0
    assert day["success_rate"] == 1
