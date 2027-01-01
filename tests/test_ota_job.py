import asyncio
from datetime import UTC, datetime

import httpx
import pytest

from app.models import Hotel
from app.settings import Settings
from jobs import ota_rates
from scripts.run_ota_once import partner_summary


class MemoryStore:
    def __init__(self):
        self.rows = []

    def append(self, rows):
        self.rows.extend(rows)
        return len(rows)


def _hotel(hotel_id: str) -> Hotel:
    return Hotel(
        id=hotel_id,
        name=f"Hotel {hotel_id}",
        short_name=hotel_id,
        city="Taipei",
        country="TW",
        booking_url="https://example.com",
        adapter="stub",
    )


def _settings(tmp_path) -> Settings:
    return Settings(
        booking_com_api_key="secret",
        booking_com_affiliate_id="affiliate",
        ota_config_path=tmp_path / "ota.yaml",
        local_data_path=tmp_path / "rates.jsonl",
        adapter_health_path=tmp_path / "health.json",
        diagnostic_snapshot_dir=tmp_path / "diagnostics",
        lead_days="1,7,14,30,60,90",
        rate_run_id="workflow-ota-shared",
    )


def test_ota_job_checks_all_dates_without_cooling_down_on_empty_availability(
    monkeypatch, tmp_path
):
    class EmptyProvider:
        instance = None

        def __init__(self, *args):
            self.calls = 0
            self.closed = False
            EmptyProvider.instance = self

        async def fetch_rates(self, *args):
            self.calls += 1
            return []

        async def close(self):
            self.closed = True

    monkeypatch.setattr(
        ota_rates, "load_ota_property_mappings", lambda *args: (True, {"a": "1"})
    )
    monkeypatch.setattr(ota_rates, "load_hotels", lambda: [_hotel("a")])
    monkeypatch.setattr(ota_rates, "BookingComProvider", EmptyProvider)
    monkeypatch.setattr(ota_rates, "get_store", lambda settings: MemoryStore())

    result = asyncio.run(ota_rates.run_ota_rates(_settings(tmp_path)))

    assert EmptyProvider.instance.calls == 6
    assert EmptyProvider.instance.closed is True
    assert result.observations == 0
    assert [failure["error"] for failure in result.failures] == ["No OTA rates returned"] * 6
    health = __import__("json").loads((tmp_path / "health.json").read_text(encoding="utf-8"))
    record = health["adapters"]["booking_com:a"]
    assert record["empty_responses"] == 6
    assert record["failures"] == 0
    assert record["cooldown_until"] is None


@pytest.mark.parametrize("status", [401, 403, 429])
def test_ota_job_stops_provider_after_auth_failure(monkeypatch, tmp_path, status):
    class UnauthorizedProvider:
        instance = None

        def __init__(self, *args):
            self.calls = 0
            self.closed = False
            UnauthorizedProvider.instance = self

        async def fetch_rates(self, *args):
            self.calls += 1
            if status != 401:
                raise RuntimeError(f"Provider returned HTTP {status}")
            request = httpx.Request("POST", "https://demandapi.booking.com/test")
            response = httpx.Response(401, request=request)
            raise httpx.HTTPStatusError("Unauthorized", request=request, response=response)

        async def close(self):
            self.closed = True

    monkeypatch.setattr(
        ota_rates,
        "load_ota_property_mappings",
        lambda *args: (True, {"a": "1", "b": "2"}),
    )
    monkeypatch.setattr(ota_rates, "load_hotels", lambda: [_hotel("a"), _hotel("b")])
    monkeypatch.setattr(ota_rates, "BookingComProvider", UnauthorizedProvider)
    monkeypatch.setattr(ota_rates, "get_store", lambda settings: MemoryStore())

    result = asyncio.run(ota_rates.run_ota_rates(_settings(tmp_path)))

    assert result.provider_stop_http == status
    assert result.attempts == {"a": 1}
    assert f"HTTP {status}" in partner_summary(result)
    assert UnauthorizedProvider.instance.calls == 1
    assert UnauthorizedProvider.instance.closed is True
    assert result.observations == 0
    assert len(result.failures) == 1
    assert result.failures[0]["hotel_id"] == "a"


@pytest.mark.parametrize("mode", ["valid", "mixed", "invalid", "cleanup"])
def test_ota_job_uses_hotel_local_date_and_normalizes_lead_days(monkeypatch, tmp_path, mode):
    class SuccessfulProvider:
        instance = None

        def __init__(self, *args):
            self.requests = []
            SuccessfulProvider.instance = self

        async def fetch_rates(self, hotel, property_id, check_in, check_out):
            from decimal import Decimal

            from app.models import RateObservation, ScrapeStatus

            self.requests.append(check_in)
            rows = [
                RateObservation(
                    observation_id=f"{hotel.id}-{check_in}",
                    queried_at=datetime(2026, 10, 6, 22, 0, tzinfo=UTC),
                    check_in=check_in,
                    check_out=check_out,
                    lead_days=0,
                    hotel_id=hotel.id,
                    hotel_name=hotel.name,
                    room_type_code="ROOM",
                    room_type_name="Room",
                    rate_plan_code="BAR",
                    rate_plan_name="BAR",
                    total_price=Decimal("10000"),
                    currency="TWD",
                    source_platform="booking_com",
                    source_property_id=property_id,
                    source_url="https://example.com",
                    status=ScrapeStatus.LIVE,
                )
            ]
            if mode in ("valid", "cleanup"):
                return rows
            invalid = [rows[0].model_copy(update=change) for change in (
                {"hotel_id": "b"}, {"source_property_id": "2"}, {"source_platform": "official"},
                {"check_in": check_out}, {"check_out": check_in}, {"nights": 2},
                {"rooms": 2}, {"adults": 1}, {"children": 1}, {"status": "demo"},
            )]
            return invalid + rows if mode == "mixed" else invalid

        async def close(self):
            if mode == "cleanup":
                raise RuntimeError("secret")

    store = MemoryStore()
    monkeypatch.setattr(
        ota_rates, "load_ota_property_mappings", lambda *args: (True, {"a": "1"})
    )
    monkeypatch.setattr(ota_rates, "load_hotels", lambda: [_hotel("a")])
    monkeypatch.setattr(ota_rates, "BookingComProvider", SuccessfulProvider)
    monkeypatch.setattr(ota_rates, "get_store", lambda settings: store)

    result = asyncio.run(
        ota_rates.run_ota_rates(
            _settings(tmp_path).model_copy(update={"lead_days": "1,7"}),
            started_at=datetime(2026, 10, 6, 22, 0, tzinfo=UTC),
        )
    )

    assert [item.isoformat() for item in SuccessfulProvider.instance.requests] == [
        "2026-10-08",
        "2026-10-14",
    ]
    assert result.attempts == {"a": 2}
    assert result.matched_rows == ({} if mode == "invalid" else {"a": 2})
    if mode == "invalid":
        assert not store.rows and len(result.failures) == 2
        return
    if mode == "cleanup":
        assert result.observations == 2
        assert result.failures == [{
            "hotel_id": "booking_com", "lead_days": "", "error": "Provider cleanup failed (RuntimeError)",
        }]
    if mode == "mixed":
        assert [f["error"] for f in result.failures] == ["Excluded 10 mismatched OTA rows"] * 2
    assert [row.lead_days for row in store.rows] == [1, 7]
    assert {row.run_id for row in store.rows} == {"workflow-ota-shared"}


def test_ota_job_respects_new_property_cooldown_without_stopping_other_hotels(monkeypatch, tmp_path):
    from unittest.mock import AsyncMock

    provider = AsyncMock()
    provider.fetch_rates.side_effect = TimeoutError("timeout")
    monkeypatch.setattr(ota_rates, "BookingComProvider", lambda *args: provider)
    monkeypatch.setattr(ota_rates, "load_hotels", lambda: [_hotel("a"), _hotel("b")])
    monkeypatch.setattr(ota_rates, "load_ota_property_mappings", lambda *args: (True, {"a": "1", "b": "2"}))
    monkeypatch.setattr(ota_rates, "get_store", lambda settings: MemoryStore())
    settings = _settings(tmp_path).model_copy(update={"backoff_failure_threshold": 1})
    asyncio.run(ota_rates.run_ota_rates(settings))
    assert [call.args[1] for call in provider.fetch_rates.await_args_list] == ["1", "2"]
    provider.close.assert_awaited_once()


def test_demo_skips_live_ota_even_with_partner_credentials(monkeypatch, tmp_path):
    settings = _settings(tmp_path).model_copy(update={"demo_mode": True})
    monkeypatch.setattr(ota_rates, "load_ota_property_mappings", lambda *args: (True, {"h": "123"}))

    def unexpected(*args, **kwargs):
        pytest.fail("Demo must not open live OTA services or storage")

    for name in ("BookingComProvider", "AdapterHealthStore", "get_store"):
        monkeypatch.setattr(ota_rates, name, unexpected)
    result = asyncio.run(ota_rates.run_ota_rates(settings))
    assert result.observations == 0 and not result.failures
    assert not list(tmp_path.iterdir())



def test_partner_mappings_resolve_ic_and_w_without_enabling_direct_collection(monkeypatch, tmp_path):
    from pathlib import Path
    from unittest.mock import AsyncMock

    settings = _settings(tmp_path).model_copy(update={"lead_days": "7"})
    settings.ota_config_path.write_text(
        "providers:\n  booking_com:\n    enabled: true\n    properties:\n"
        "      intercontinental_taipei: '101'\n      w_taipei: '102'\n      unknown_hotel: '103'\n",
        encoding="utf-8",
    )
    catalog = Path("config/hotels.candidates.yaml")
    (tmp_path / catalog.name).write_bytes(catalog.read_bytes())
    monkeypatch.setenv("HOTELS_CONFIG_PATH", "config/hotels.daily.yaml")
    provider = AsyncMock()
    provider.fetch_rates.return_value = []
    monkeypatch.setattr(ota_rates, "BookingComProvider", lambda *args: provider)
    monkeypatch.setattr(ota_rates, "get_store", lambda settings: MemoryStore())
    result = asyncio.run(ota_rates.run_ota_rates(
        settings, started_at=datetime(2026, 12, 29, 16, 30, tzinfo=UTC),
    ))
    assert partner_summary(result).count("|1|0|查無報價|") == 2
    calls = [c.args for c in provider.fetch_rates.await_args_list]
    assert [(h.id, h.enabled, pid) for h, pid, *_ in calls] == [
        ("intercontinental_taipei", False, "101"), ("w_taipei", False, "102"),
    ]
    assert all(str(arrival) == "2027-01-06" for _, _, arrival, _ in calls)
    assert [f["hotel_id"] for f in result.failures if f["error"] == "Unknown hotel mapping"] == ["unknown_hotel"]
    assert result.observations == 0


def test_partner_ambiguous_ids_and_snapshot_slugs_never_reach_api(monkeypatch, tmp_path):
    from unittest.mock import AsyncMock

    settings = _settings(tmp_path)
    mappings = {"a": "w-taipei", "b": "123", "c": "123", "d": "0", "e": "0123"}
    monkeypatch.setattr(ota_rates, "load_hotels", lambda: [_hotel(k) for k in mappings])
    monkeypatch.setattr(ota_rates, "load_ota_property_mappings", lambda *args: (True, mappings))
    provider = AsyncMock()
    monkeypatch.setattr(ota_rates, "BookingComProvider", lambda *args: provider)
    monkeypatch.setattr(ota_rates, "get_store", lambda settings: MemoryStore())
    result = asyncio.run(ota_rates.run_ota_rates(settings))
    provider.fetch_rates.assert_not_awaited()
    assert len(result.failures) == 5
    assert {f["hotel_id"] for f in result.failures if "Ambiguous" in f["error"]} == {"b", "c"}
    assert not settings.adapter_health_path.exists()


@pytest.mark.parametrize("key, name", [
    ("intercontinental_taipei", "InterContinental Taipei"), ("w_taipei", "W Taipei"),
])
def test_single_candidate_lookup_avoids_guessing_ambiguous_ids(key, name, tmp_path, monkeypatch):
    from pathlib import Path
    from unittest.mock import AsyncMock
    from scripts import discover_booking_property as lookup

    settings = _settings(tmp_path).model_copy(update={"ota_config_path": Path("config/ota-properties.yaml")})
    monkeypatch.setattr(lookup, "get_settings", lambda: settings)
    monkeypatch.setenv("HOTELS_CONFIG_PATH", "config/hotels.daily.yaml")
    provider = AsyncMock()
    provider.discover_properties.return_value = [{"id": 1}, {"id": 2}]
    monkeypatch.setattr(lookup, "BookingComProvider", lambda *args: provider)
    result = asyncio.run(lookup.discover(key, None, "en-gb"))
    provider.discover_properties.assert_awaited_once_with(name, country="TW", language="en-gb")
    provider.close.assert_awaited_once()
    assert result["mapping_hint"] is None
    assert len(result["candidates"]) == 2


def test_property_mismatch_skips_remaining_dates_for_that_hotel(monkeypatch, tmp_path):
    from unittest.mock import AsyncMock

    provider = AsyncMock()
    provider.fetch_rates.side_effect = ota_rates.PropertyIdentityError("wrong property")
    monkeypatch.setattr(ota_rates, "BookingComProvider", lambda *args: provider)
    monkeypatch.setattr(ota_rates, "load_hotels", lambda: [_hotel("a"), _hotel("b")])
    monkeypatch.setattr(ota_rates, "load_ota_property_mappings", lambda *args: (True, {"a": "1", "b": "2"}))
    monkeypatch.setattr(ota_rates, "get_store", lambda settings: MemoryStore())
    result = asyncio.run(ota_rates.run_ota_rates(_settings(tmp_path)))
    assert [call.args[1] for call in provider.fetch_rates.await_args_list] == ["1", "2"]
    assert not result.observations and len(result.failures) == 2


def test_partner_summary_reports_all_missing_prerequisites(monkeypatch, tmp_path):
    settings = _settings(tmp_path).model_copy(update={"booking_com_api_key": ""})
    monkeypatch.setattr(ota_rates, "load_ota_property_mappings", lambda *args: (True, {}))
    monkeypatch.setattr(ota_rates, "get_store", lambda settings: MemoryStore())
    monkeypatch.setattr(ota_rates, "BookingComProvider", lambda *args: pytest.fail("unexpected API"))
    result = asyncio.run(ota_rates.run_ota_rates(settings))
    summary = partner_summary(result)
    assert "缺少合作憑證、未設定飯店對應" in summary
    assert summary.count("|0|0|未設定對應|") == 2
    assert "查無報價" not in summary


@pytest.mark.parametrize("reason, expected", [
    ("Cooldown active until private", "冷卻中"),
    ("Invalid Booking.com property ID private", "設定異常"),
])
def test_partner_summary_omits_sensitive_details_and_separates_writes(reason, expected):
    now = datetime.now(UTC)
    result = ota_rates.OTAJobResult(
        started_at=now, finished_at=now, observations=1, storage_backend="local",
        skip_reasons=[], mapped_hotels=["w_taipei", "intercontinental_taipei"],
        attempts={"w_taipei": 2}, matched_rows={"w_taipei": 3},
        failures=[{"hotel_id": "intercontinental_taipei", "lead_days": "", "error": reason}],
    )
    summary = partner_summary(result)
    assert "符合條件 3 筆，實際寫入 1 筆" in summary
    assert f"|0|0|{expected}|" in summary and "|2|3|已取得|" in summary
    assert "private" not in summary
