import json
from datetime import date, timedelta
from pathlib import Path

from services.taipei_events import build_taipei_events


def _rate(day, amount, **updates):
    return {
        "check_out": (date.fromisoformat(day) + timedelta(days=1)).isoformat(),
        "city": "Taipei", "source_platform": "official", "nights": 1, "rooms": 1,
        "adults": 2, "children": 0, "hotel_id": "taipei-hotel", "hotel_name": "Taipei Hotel",
        "district": "Xinyi", "check_in": day, "comparison_key": "complete",
        "source_method": "public_booking_page", "source_property_id": "example",
        "stable_room_type_id": "room-a", "rate_plan_name": "Room Only",
        "occupancy": "2:0:1", "lead_days": 7, "breakfast_included": False,
        "cancellation_class": "non_refundable", "cancellation_deadline": "non_refundable",
        "tax_inclusion": "included", "nightly_adr_twd": amount,
    } | updates


def test_comparison_excludes_other_events_and_matches_the_same_product():
    events = [
        {"id": "game", "dates": ["2026-11-01"]},
        {"id": "concert", "start": "2026-11-01", "end": "2026-11-08"},
        {"id": "future", "dates": ["2027-06-01"]},
    ]
    rows = [
        _rate("2026-11-01", 6000), _rate("2026-11-01", 8000),
        _rate("2026-10-25", 5000), _rate("2026-11-15", 7000),
        _rate("2026-11-08", 9000), _rate("2026-11-02", 1000),
        _rate("2026-10-25", 1000, lead_days=30),
        _rate("2026-10-25", 1000, source_platform="booking_com"),
        _rate("2026-10-25", 1000, stable_room_type_id="room-b"),
        _rate("2026-10-25", 1000, breakfast_included=True),
        _rate("2026-10-25", 1000, rate_plan_name="Member exclusive"),
        _rate("2026-10-25", 1000, comparison_key=None),
        _rate("2026-10-25", 1000, city="New Taipei"),
    ]
    result = build_taipei_events(events, rows)
    game, _, future = result["events"]
    expected = {"pairs": 1, "event_twd": 7000, "baseline_twd": 6000, "change_pct": 16.67}
    assert game["hotels"] == {"taipei-hotel": expected}
    assert game["days"] == [{"date": "2026-11-01", "hotels": {"taipei-hotel": expected}}]
    assert game["overlaps"] == ["concert"]
    assert not future["hotels"]


def test_matches_cancellation_deadlines_by_days_before_arrival():
    events = [{"id": "concert", "dates": ["2026-11-01"]}]
    rows = [
        _rate("2026-11-01", 7000, cancellation_class="conditional", cancellation_deadline="2026-10-29"),
        _rate("2026-10-25", 5000, cancellation_class="conditional", cancellation_deadline="2026-10-22"),
        _rate("2026-10-25", 2000, cancellation_class="conditional", cancellation_deadline="2026-10-21"),
    ]
    assert build_taipei_events(events, rows)["events"][0]["hotels"]["taipei-hotel"]["baseline_twd"] == 5000


def test_venue_distances_keep_unmatched_official_quotes_separate():
    events = [{"id": "show", "dates": ["2026-12-05"], "venue_areas": ["first", "second"]}]
    areas = {
        "first": {"latitude": 25.03, "longitude": 121.56},
        "second": {"latitude": 25.056, "longitude": 121.618},
    }
    locations = [
        {"hotel_id": "near", "latitude": 25.056, "longitude": 121.619},
        {"hotel_id": "far", "latitude": 25.0, "longitude": 121.52},
        {"hotel_id": "unmatched", "latitude": 25.056, "longitude": 121.62},
    ]
    rows = [
        _rate(day, price, hotel_id=hotel)
        for hotel in ("near", "far", "unknown-location")
        for day, price in (("2026-12-05", 6000), ("2026-11-28", 5000))
    ] + [
        _rate("2026-12-05", 5000, hotel_id="unmatched", comparison_key=None),
        _rate("2026-12-05", 4500, hotel_id="unmatched", source_platform="expedia_group"),
    ]

    result = build_taipei_events(events, rows, venue_areas=areas, hotel_locations=locations)
    event = result["events"][0]
    assert set(event["hotels"]) == {"near", "far", "unknown-location"}
    assert event["nearby_observations"] == {"near": 1, "unmatched": 1}
    assert event["venue_distances_km"]["near"] < 0.2
    assert event["venue_distances_km"]["far"] > result["nearby_distance_km"]
    assert "unknown-location" not in event["venue_distances_km"]
    assert "unmatched" not in event["hotels"]


def test_calendar_covers_local_overseas_and_school_periods_with_sources():
    events = json.loads(Path("config/taipei_events.json").read_text(encoding="utf-8"))
    result = build_taipei_events(events, [])
    by_id = {event["id"]: event for event in result["events"]}
    assert by_id["stray-kids-2026"]["venue"] == "dome"
    assert by_id["taiwan-series-2026"]["category"] == "sports"
    assert len([event for event in events if event["category"] == "exhibition"]) >= 10
    assert by_id["taiwan-itf-2026"]["venue_areas"] == ["tainex"]
    assert by_id["taipei-it-month-2026"]["venue_areas"] == ["twtc"]
    assert by_id["computex-2027"]["venue_areas"] == ["tainex", "twtc"]
    assert by_id["arena-hebe-tien-2026"]["venue"] == "arena"
    assert [day["date"] for day in by_id["arena-hebe-tien-2026"]["days"]] == [
        "2026-12-12", "2026-12-13", "2026-12-15", "2026-12-18", "2026-12-19", "2026-12-20",
    ]
    assert "taipei-marathon-2026" in by_id["arena-hebe-tien-2026"]["overlaps"]
    assert len(by_id["taiwan-series-2026"]["days"]) == 4
    assert len(by_id["lunar-new-year-2027"]["days"]) == 7
    assert by_id["japan-golden-week-2027"]["category"] == "international"
    assert by_id["nerima-school-spring-2027"]["category"] == "school"
    assert by_id["taipei-school-winter-2027"]["days"][-1]["date"] == "2027-02-10"
    assert all(set(event["name"]) == {"zh", "en", "ja"} and event["source_url"].startswith("https://")
               for event in result["events"])


def test_history_links_to_separate_event_page_without_mounting_its_controls():
    public = Path("public")
    history = (public / "history.html").read_text(encoding="utf-8")
    event_page = (public / "history-events.html").read_text(encoding="utf-8")
    assert 'id="eventAnalysisLink" href="./history-events.html"' in history
    assert "location.hash === '#taipeiEvents'" in history
    assert "mountTaipeiEvents" not in history
    assert 'id="eventSearch"' not in history
    assert 'href="./history.html" id="backToHistory"' in event_page
    assert 'id="eventSearch"' in event_page
    assert "history-events-page.js" in event_page


def test_event_and_baseline_both_require_a_verified_single_night():
    events = [{"id": "game", "dates": ["2026-11-01"]}]
    event = _rate("2026-11-01", 7000)
    baseline = _rate("2026-10-25", 5000)
    for invalid in ({"check_out": None}, {"check_in": "invalid"}, {"check_out": "2026-11-03"},
                    {"check_out": "2026-10-25"}, {"nights": 2}):
        for rows in ([event | invalid, baseline], [event, baseline | invalid]):
            assert not build_taipei_events(events, rows)["events"][0]["hotels"]
