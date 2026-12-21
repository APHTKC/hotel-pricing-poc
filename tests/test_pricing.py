import pytest

from services.pricing import nightly_adr_twd, nightly_price_per_sqm_twd, stay_nights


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
