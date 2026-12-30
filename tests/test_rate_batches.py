import json
from pathlib import Path

from scripts.build_static_data import _latest_batch
from scripts.build_warehouse_analysis import _latest_stream_rows


def test_supplement_preserves_only_same_taipei_day_and_named_parent():
    base = dict(hotel_id="hotel", source_platform="official", run_id="original")
    prior = dict(base, queried_at="2026-12-29T15:59:59Z")
    morning = dict(base, queried_at="2026-12-29T16:00:00Z")
    other = dict(base, queried_at="2026-12-30T02:00:00Z", run_id="other")
    added = dict(base, queried_at="2026-12-30T07:00:00Z", run_id="supplement:original:manual")
    for select in (_latest_batch, _latest_stream_rows):
        rows = [prior, morning, other, added]
        assert select(rows) == [morning, added]
        assert select([dict(r, source_platform="booking_com") for r in rows]) == [
            dict(added, source_platform="booking_com")
        ]
        incoming = dict(base, queried_at="2026-12-30T08:00:00Z", run_id="next")
        assert select(rows + [incoming]) == [incoming]


def test_published_detail_timestamp_is_local_to_each_hotel():
    from scripts.build_static_data import _taipei_timestamp

    root = Path("public/data")
    index = json.loads((root / "latest_details/index.json").read_bytes())
    for hotel in index["hotels"]:
        payload = json.loads((root / hotel["path"]).read_bytes())
        assert payload["latest_queried_at"] == max(
            (row["queried_at"] for row in payload["rates"]), key=_taipei_timestamp
        )


def test_multiple_official_supplements_keep_only_valid_same_day_siblings():
    from services.rate_batches import linked_run_rows

    first = dict(hotel_id="a", source_platform="official", run_id="supplement:daily:1",
                 queried_at="2026-12-29T16:00:00Z")
    last = dict(first, run_id="supplement:daily:2", queried_at="2026-12-30T08:00:00Z")
    rows = [
        first, dict(first, run_id="supplement:other:1"), dict(first, run_id="supplement:daily:"),
        dict(first, queried_at="2026-12-29T15:59:59Z"), last,
    ]
    for select in (_latest_batch, _latest_stream_rows):
        assert select(rows) == [first, last]
    mixed = rows + [dict(first, hotel_id="b"), dict(first, source_platform="booking_com")]
    assert linked_run_rows(mixed, last) == [first, last]
