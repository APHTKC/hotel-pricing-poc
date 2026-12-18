from datetime import datetime

from scripts.taipei_luxury import coverage, report

NOW = datetime.fromisoformat("2026-12-18T00:30:00+08:00")
KEY = "mo_taipei"


def quote(**changes):
    return dict({
        "hotel_id": KEY, "source_platform": "official", "status": "live",
        "adults": 2, "children": 0, "rooms": 1, "nights": 1, "run_id": "current",
        "queried_at": "2026-12-17T16:00:00Z", "check_in": "2026-12-19",
        "total_price": 8000, "currency": "TWD",
    }, **changes)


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
