import pytest

from services.pricing import nightly_adr_twd, nightly_price_per_sqm_twd, one_night_arrival, stay_nights


@pytest.mark.parametrize("departure", ["2026-12-21", "2026-12-20"])
def test_nonpositive_stay_cannot_fall_back_to_legacy_nights(departure):
    row = {"check_in": "2026-12-21", "check_out": departure, "nights": 1,
           "total_twd": 12000, "price_per_sqm": 240}
    assert stay_nights(row) is None
    assert nightly_adr_twd(row) is None
    assert nightly_price_per_sqm_twd(row) is None


def test_valid_interval_precedes_legacy_count_and_undated_totals_keep_fallback():
    row = {"total_twd": 12000, "nights": 3}
    assert nightly_adr_twd(row) == 4000
    assert nightly_adr_twd(dict(row, check_in="2026-12-31", check_out="2027-01-02")) == 6000


@pytest.mark.parametrize("nights", [True, 1.5, float("inf"), float("nan")])
def test_invalid_legacy_night_counts_do_not_produce_prices(nights):
    row = {"nights": nights, "total_twd": 8000, "price_per_sqm": 200}
    assert nightly_adr_twd(row) is None
    assert nightly_price_per_sqm_twd(row) is None
    assert one_night_arrival(dict(row, check_in="2026-12-20", check_out="2026-12-21")) is None


def test_malformed_date_pair_is_not_an_undated_legacy_total():
    row = {"total_twd": 8000, "nights": "2"}
    assert nightly_adr_twd(row) == 4000
    assert nightly_adr_twd(dict(row, check_in="2026-02-30", check_out="2026-03-02")) is None


@pytest.mark.parametrize("amount, rate", [
    (-100, -32), (100, 0), ("NaN", 32), (100, "Infinity"), ("1e999999", 32),
])
def test_invalid_foreign_amounts_and_rates_cannot_create_positive_adr(amount, rate):
    row = dict(total_price=amount, currency="USD", fx_rate_to_twd=rate, room_size_sqm=40)
    assert nightly_adr_twd(row) is None
    assert nightly_price_per_sqm_twd(row) is None


def test_foreign_stay_converts_before_nightly_and_area_normalization():
    row = dict(total_price="200", currency="USD", fx_rate_to_twd="32.4", nights=2, room_size_sqm=40)
    assert nightly_adr_twd(row) == 3240
    assert nightly_price_per_sqm_twd(row) == 81


@pytest.mark.parametrize("invalid", [
    dict(total_price=-100, currency="USD", fx_rate_to_twd=-32),
    dict(total_twd=0), dict(total_twd="NaN"),
    dict(total_twd=8000, room_size_sqm="invalid"),
])
def test_legacy_unit_cannot_mask_rejected_total_or_invalid_area(invalid):
    assert nightly_price_per_sqm_twd(dict(invalid, price_per_sqm=200)) is None


def test_missing_area_preserves_valid_legacy_stay_unit():
    row = dict(price_per_sqm=200, nights=2, room_size_sqm=None)
    assert nightly_price_per_sqm_twd(row) == 100
    assert nightly_price_per_sqm_twd(dict(row, total_twd=8000)) == 100
