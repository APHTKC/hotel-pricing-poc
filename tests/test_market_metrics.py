from services.market_metrics import calculate_market_summary


def test_market_adr_is_median_of_each_hotel_median():
    rows = [
        {"hotel_id": "many", "total_twd": 100, "price_per_sqm": 2},
        {"hotel_id": "many", "total_twd": 200, "price_per_sqm": 4},
        {"hotel_id": "many", "total_twd": 300, "price_per_sqm": 6},
        {"hotel_id": "few", "total_twd": 1000, "price_per_sqm": 20},
        {"hotel_id": "third", "total_twd": 5000, "price_per_sqm": 100},
    ]

    result = calculate_market_summary(rows)

    # Hotel medians are 200, 1000, and 5000; the market median is 1000.
    assert result["median_adr_twd"] == 1000
    assert result["median_per_sqm_twd"] == 20
    assert result["observations"] == 5
    assert result["hotels"] == 3


def test_market_summary_accepts_missing_optional_analysis_values():
    result = calculate_market_summary([{"hotel_id": "hotel", "total_twd": 12000}])

    assert result["median_adr_twd"] == 12000
    assert result["median_per_sqm_twd"] is None
    assert result["median_cpi_adjusted_twd"] is None


def test_market_summary_excludes_ota_and_keeps_legacy_official_rows():
    result = calculate_market_summary([
        {"hotel_id": "legacy", "total_twd": 10000},
        {"hotel_id": "official", "total_twd": 12000, "source_platform": "official"},
        {"hotel_id": "ota", "total_twd": 50000, "source_platform": "booking_com"},
    ])

    assert result["observations"] == 2
    assert result["hotels"] == 2
    assert result["median_adr_twd"] == 11000


def test_market_summary_uses_nightly_adr_for_multinight_stays():
    result = calculate_market_summary([
        {
            "hotel_id": "hotel-a", "check_in": "2026-10-01",
            "check_out": "2026-10-03", "nights": 2,
            "total_twd": 24000, "room_size_sqm": 50,
        },
        {
            "hotel_id": "hotel-b", "check_in": "2026-10-01",
            "check_out": "2026-10-02", "nights": 1,
            "total_twd": 10000, "room_size_sqm": 50,
        },
    ])

    assert result["median_adr_twd"] == 11000
    assert result["median_per_sqm_twd"] == 220


def test_nonfinite_area_or_legacy_unit_does_not_distort_market_median():
    for field in ("room_size_sqm", "price_per_sqm"):
        for invalid in ("NaN", "Infinity", "-Infinity", "sNaN"):
            rows = [
                {"hotel_id": "a", "total_twd": 12000, field: invalid},
                {"hotel_id": "b", "total_twd": 16000, "room_size_sqm": 40},
            ]
            result = calculate_market_summary(rows)
            assert result["median_adr_twd"] == 14000
            assert result["median_per_sqm_twd"] == 400


def test_explicit_unknown_sources_never_become_official_in_exports_or_kpis():
    from scripts.build_static_data import _dashboard_row, _verified_market_rows

    legacy = {"hotel_id": "legacy", "total_twd": 9000}
    rows = [legacy] + [dict(legacy, source_platform=value, total_twd=30000)
                       for value in (None, "", "  ", False, "unknown")]
    published = [_dashboard_row(row) for row in rows]
    assert [row["source_platform"] for row in published] == ["official"] + ["unknown"] * 5
    for batch in (rows, published):
        assert _verified_market_rows(batch) == batch[:1]
        assert calculate_market_summary(batch)["observations"] == 1


def test_invalid_cpi_values_do_not_distort_official_market_or_json():
    import json

    valid = dict(hotel_id="a", total_twd=8000, cpi_index=125, cpi_base_index=100)
    for fields in (
        {"cpi_index": "Infinity"}, {"cpi_base_index": True},
        {"cpi_base_index": 1e308}, {"cpi_index": 10**400},
        {"cpi_index": None, "cpi_adjusted_twd": "Infinity"},
    ):
        invalid = dict(valid, hotel_id="b", **fields)
        result = calculate_market_summary([valid, invalid])
        assert result["median_cpi_adjusted_twd"] == 6400
        assert result["median_adr_twd"] == 8000
        assert calculate_market_summary([invalid])["median_cpi_adjusted_twd"] is None
        json.dumps(result, allow_nan=False)
