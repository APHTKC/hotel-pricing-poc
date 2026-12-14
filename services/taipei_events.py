"""Same-product, same-weekday comparisons for Taipei event dates."""

from collections import Counter, defaultdict
from datetime import date, timedelta
from math import asin, cos, isfinite, radians, sin, sqrt
from statistics import median

NEARBY_DISTANCE_KM = 2
BASELINE_WEEKS = (-4, -3, -2, -1, 1, 2, 3, 4)


def event_days(event):
    if "dates" in event:
        return sorted({date.fromisoformat(day) for day in event["dates"]})
    start, end = date.fromisoformat(event["start"]), date.fromisoformat(event["end"])
    if end < start:
        raise ValueError(f"Invalid event date range: {event['id']}")
    return [start + timedelta(days=offset) for offset in range((end - start).days + 1)]


def _baseline_days(day, excluded):
    return [
        candidate for weeks in BASELINE_WEEKS
        if (candidate := day + timedelta(weeks=weeks)) not in excluded
    ]


def _product(row, day):
    deadline = row["cancellation_deadline"]
    if row["cancellation_class"] == "conditional":
        deadline = (day - date.fromisoformat(deadline)).days
    return tuple(row[field] for field in (
        "hotel_id", "source_method", "source_property_id", "stable_room_type_id",
        "rate_plan_name", "occupancy", "lead_days", "breakfast_included",
        "cancellation_class", "tax_inclusion",
    )) + (deadline,)


def _summary(pairs):
    if not pairs:
        return {"pairs": 0, "event_twd": None, "baseline_twd": None, "change_pct": None}
    return {
        "pairs": len(pairs),
        "event_twd": round(median(event for event, _ in pairs), 2),
        "baseline_twd": round(median(baseline for _, baseline in pairs), 2),
        "change_pct": round(median((event / baseline - 1) * 100 for event, baseline in pairs), 2),
    }


def _distance_km(a, b):
    lat1, lon1 = (radians(a[field]) for field in ("latitude", "longitude"))
    lat2, lon2 = (radians(b[field]) for field in ("latitude", "longitude"))
    haversine = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * asin(sqrt(min(1, haversine)))


def build_taipei_events(events, rows, *, venue_areas=None, hotel_locations=()):
    venue_areas = venue_areas or {}
    locations = {
        item["hotel_id"]: item for item in hotel_locations
        if all(isinstance(item.get(key), (int, float)) and isfinite(item[key]) for key in ("latitude", "longitude"))
    }
    dates_by_id = {event["id"]: event_days(event) for event in events}
    if len(dates_by_id) != len(events):
        raise ValueError("Duplicate Taipei event ID")
    event_dates = set().union(*dates_by_id.values())
    needed = event_dates | {day for target in event_dates for day in _baseline_days(target, event_dates)}
    quotes = defaultdict(lambda: defaultdict(list))
    observations = defaultdict(Counter)
    hotels = {}
    for row in rows:
        if row["city"] != "Taipei" or row["source_platform"] != "official" or row["nights"] != 1:
            continue
        if (row["rooms"], row["adults"], row["children"]) != (1, 2, 0):
            continue
        if not row["check_in"] or not (day := date.fromisoformat(row["check_in"])) in needed:
            continue
        hotel_id = row["hotel_id"]
        hotels[hotel_id] = {"name": row["hotel_name"], "district": row["district"]}
        amount = row["nightly_adr_twd"]
        if not amount or not isfinite(amount) or amount < 0:
            continue
        if day in event_dates:
            observations[day][hotel_id] += 1
        if not row["comparison_key"] or not row["rate_plan_name"]:
            continue
        quotes[day][_product(row, day)].append(amount)
    prices = {day: {key: median(values) for key, values in products.items()} for day, products in quotes.items()}

    results = []
    for event in events:
        dates = dates_by_id[event["id"]]
        hotel_pairs = defaultdict(list)
        days = []
        for day in dates:
            by_hotel = defaultdict(list)
            baseline_dates = _baseline_days(day, event_dates)
            for key, price in prices.get(day, {}).items():
                baseline = [prices[other][key] for other in baseline_dates if key in prices.get(other, {})]
                if baseline:
                    pair = (price, median(baseline))
                    by_hotel[key[0]].append(pair)
                    hotel_pairs[key[0]].append(pair)
            days.append({
                "date": day.isoformat(),
                "hotels": {key: _summary(pairs) for key, pairs in by_hotel.items()},
            })
        overlaps = [
            other["id"] for other in events
            if other != event and set(dates).intersection(dates_by_id[other["id"]])
        ]
        areas = [venue_areas[area] for area in event.get("venue_areas", [])] if venue_areas else []
        event_observations = Counter()
        if areas:
            for day in dates:
                event_observations.update(observations.get(day, {}))
        distances = {
            hotel_id: round(min(_distance_km(locations[hotel_id], area) for area in areas), 4)
            for hotel_id in event_observations.keys() | hotel_pairs.keys() if hotel_id in locations
        } if areas else {}
        nearby_observations = {
            hotel_id: count for hotel_id, count in event_observations.items()
            if distances.get(hotel_id, float("inf")) <= NEARBY_DISTANCE_KM
        }
        results.append({
            **event, "days": days, "overlaps": overlaps,
            **({"venue_distances_km": distances, "nearby_observations": nearby_observations} if areas else {}),
            "hotels": {key: _summary(pairs) for key, pairs in hotel_pairs.items()},
        })
    return {"schema_version": "1.0", "nearby_distance_km": NEARBY_DISTANCE_KM, "events": results, "hotels": hotels}
