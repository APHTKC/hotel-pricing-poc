from datetime import date, datetime, timedelta

from scripts.taipei_luxury import coverage, report

NOW = datetime.fromisoformat("2026-12-18T00:30:00+08:00")
KEY = "mo_taipei"


def quote(**changes):
    row = dict({
        "hotel_id": KEY, "source_platform": "official", "status": "live",
        "adults": 2, "children": 0, "rooms": 1, "nights": 1, "run_id": "current",
        "queried_at": "2026-12-17T16:00:00Z", "check_in": "2026-12-19",
        "total_price": 8000, "currency": "TWD",
    }, **changes)
    row.setdefault("check_out", (date.fromisoformat(row["check_in"]) + timedelta(days=1)).isoformat())
    return row


def test_luxury_thresholds_and_run_isolation():
    rows = [quote(total_price=n) for n in (7999, 8000, 10000, 15000, 20000)]
    rows.append(quote(run_id="prior", check_in="2026-12-20"))
    item = coverage(rows, NOW, "current")[KEY]
    assert item["new"] == 5
    assert len(item["dates"]) == 2
    assert "|2|6|5|3|2|1|" in report({KEY: item}, {KEY: "MO"})


def test_luxury_taipei_cutoff_and_expired_stays():
    rows = [quote(queried_at="2026-12-16T04:30:00Z"),
            quote(queried_at="2026-12-16T04:29:59Z"), quote(check_in="2026-12-18"),
            quote(queried_at="2026-12-17T16:31:00Z"), quote(adults=1), quote(children=1)]
    item = coverage(rows, NOW, "other")[KEY]
    assert item["new"] == 0
    assert item["prices"] == [8000]


def test_luxury_ota_never_fills_official_gaps():
    item = coverage([quote(source_platform="expedia_group"), quote(status="demo")], NOW, "current")[KEY]
    assert item["new"] == 0 and item["official"] is None
    assert "|—|—|—|—|2026-12-18 00:00|" in report({KEY: item}, {KEY: "MO"})


def test_today_leads_exclude_previous_taipei_day_ota_and_duplicate_rooms():
    rows = [quote(), quote(run_id="earlier"), quote(check_in="2026-12-21"),
            quote(check_in="2026-12-25", queried_at="2026-12-17T15:59:59Z"),
            quote(check_in="2026-12-25", source_platform="booking_com")]
    item = coverage(rows, NOW, "current")[KEY]
    assert item["today_leads"] == {1, 3}
    assert len(item["dates"]) == 3
    assert "|MO|1/3|+7、+14|" in report({KEY: item}, {KEY: "MO"}, (1, 7, 14))


def test_today_leads_include_recovery_and_prior_run_without_double_counting():
    rows = [quote(run_id="morning"), quote(check_in="2026-12-25")]
    item = coverage(rows, NOW, "current")[KEY]
    assert item["new"] == 1
    assert "|MO|2/2|已齊全|" in report({KEY: item}, {KEY: "MO"}, (1, 7))


def test_inconsistent_stays_cannot_mark_a_missing_date_covered():
    for source in ("official", "booking_com"):
        rows = [quote(source_platform=source, check_out=end)
                for end in (None, "invalid", "2026-12-19", "2026-12-21")]
        item = coverage(rows, NOW, "current")[KEY]
        assert item["new"] == 0 and not item["today_leads"] and not item["prices"]
        assert item["official"] is None and item["ota"] is None
