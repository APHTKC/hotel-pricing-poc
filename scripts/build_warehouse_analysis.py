"""Build a reproducible DuckDB quality profile from the Parquet rate mirror."""

from __future__ import annotations

import json
import re
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

import duckdb

from services.rate_parity import (
    comparison_key_missing_fields,
    normalize_cancellation_class,
    normalize_cancellation_deadline,
    normalize_cancellation_schedule,
)


PARQUET_GLOB = Path("data/warehouse/rates/*.parquet")
MANIFEST_SOURCE = Path("data/warehouse/manifest.json")
TARGET = Path("data/warehouse/analysis.json")
PUBLIC_TARGET = Path("public/data/warehouse_quality.json")
STRICT_METADATA_REVIEWS_SOURCE = Path("config/strict_metadata_reviews.json")


def _strict_metadata_review_key(item: dict) -> tuple[str, str, tuple[str, ...]]:
    return (
        item["hotel_id"],
        item["source_platform"],
        tuple(sorted(item["missing_fields"])),
    )


def _load_strict_metadata_reviews(path: Path) -> list[dict]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    reviews = payload.get("reviews")
    if payload.get("schema_version") != "1.0" or not isinstance(reviews, list):
        raise ValueError("Invalid strict metadata review registry schema")
    allowed_statuses = {
        "blocked_source_shell",
        "blocked_source_unavailable",
        "blocked_no_explicit_label",
    }
    seen: set[tuple[str, str, tuple[str, ...]]] = set()
    for review in reviews:
        required = {
            "hotel_id",
            "source_platform",
            "missing_fields",
            "status",
            "reviewed_at",
            "evidence_urls",
            "note",
        }
        if not isinstance(review, dict) or not required.issubset(review):
            raise ValueError("Incomplete strict metadata review entry")
        if (
            not review["hotel_id"]
            or not review["source_platform"]
            or not isinstance(review["missing_fields"], list)
            or not review["missing_fields"]
            or any(
                not isinstance(field, str) or not field
                for field in review["missing_fields"]
            )
            or len(set(review["missing_fields"])) != len(review["missing_fields"])
            or review["status"] not in allowed_statuses
            or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", review["reviewed_at"])
            or not isinstance(review["evidence_urls"], list)
            or not review["evidence_urls"]
            or any(
                not str(url).startswith("https://")
                for url in review["evidence_urls"]
            )
            or not str(review["note"]).strip()
        ):
            raise ValueError("Invalid strict metadata review entry")
        key = _strict_metadata_review_key(review)
        if key in seen:
            raise ValueError("Duplicate strict metadata review entry")
        seen.add(key)
    return reviews


def _sql_path(path: Path) -> str:
    return path.resolve().as_posix().replace("'", "''")


def _ratio(numerator: int, denominator: int) -> float:
    return round(numerator / denominator, 6) if denominator else 0.0


def _parse_timestamp(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _latest_stream_rows(rows: list[dict], window_minutes: int = 30) -> list[dict]:
    """Return each hotel/source stream's newest bounded observation batch."""

    streams: dict[tuple[str, str], list[dict]] = {}
    for row in rows:
        streams.setdefault((row["hotel_id"], row["source_platform"]), []).append(row)
    latest_rows = []
    for stream_rows in streams.values():
        latest_row = max(
            stream_rows, key=lambda row: _parse_timestamp(row["queried_at"])
        )
        latest_run_id = latest_row.get("run_id")
        if latest_run_id:
            latest_rows.extend(
                row for row in stream_rows if row.get("run_id") == latest_run_id
            )
            continue
        newest = _parse_timestamp(latest_row["queried_at"])
        cutoff = newest - timedelta(minutes=window_minutes)
        latest_rows.extend(
            row
            for row in stream_rows
            if _parse_timestamp(row["queried_at"]) >= cutoff
        )
    return latest_rows


def classify_cancellation_blocker(policy: str | None) -> str:
    """Classify why a non-empty cancellation policy cannot be normalized."""

    text = str(policy or "").strip()
    if "�" in text:
        return "encoding_corruption"
    if text.casefold() == (
        "cancellation policy is available on the official booking page"
    ).casefold():
        return "generic_placeholder"
    if text == "將收取取消費用":
        return "generic_fee_notice"
    return "unparsed_policy"


def public_quality_payload(payload: dict) -> dict:
    """Return the compact, non-sensitive quality summary used by the site."""

    return {
        "schema_version": "1.6",
        "rows": payload["rows"],
        "hotels": payload["hotels"],
        "queried_at": payload["queried_at"],
        "quality": payload["quality"],
        "sources": payload["sources"],
        "top_tax_gaps": [
            {
                "hotel_id": item["hotel_id"],
                "rows": item["rows"],
                "known_tax_rows": item["known_tax_rows"],
                "unknown_tax_rows": item["unknown_tax_rows"],
            }
            for item in payload["hotels_by_unknown_tax"][:10]
            if item["unknown_tax_rows"] > 0
        ],
        "unresolved_cancellation_rows": sum(
            item["rows"] for item in payload["unknown_cancellation_policies"]
        ),
        "unresolved_cancellation_groups": len(
            payload["unknown_cancellation_policies"]
        ),
        "cancellation_blockers": payload["cancellation_blockers"],
        "top_strict_metadata_gaps": payload["strict_metadata_gap_hotels"][:25],
        "actionable_strict_metadata_gaps": payload[
            "actionable_strict_metadata_gap_hotels"
        ][:25],
        "latest_strict_metadata_gap_hotels": payload[
            "latest_strict_metadata_gap_hotels"
        ][:25],
        "actionable_latest_strict_metadata_gaps": payload[
            "actionable_latest_strict_metadata_gap_hotels"
        ][:25],
        "strict_metadata_review_coverage": {
            "registry_entries": payload["strict_metadata_review_registry_entries"],
            "matched_entries": payload["strict_metadata_matched_review_entries"],
            "stale_entries": len(payload["strict_metadata_stale_review_entries"]),
        },
        "reviewed_strict_metadata_gaps": payload["reviewed_strict_metadata_gaps"],
    }


def build_warehouse_analysis(
    parquet_glob: Path = PARQUET_GLOB,
    manifest_source: Path = MANIFEST_SOURCE,
    target: Path = TARGET,
    reviews_source: Path = STRICT_METADATA_REVIEWS_SOURCE,
) -> dict:
    manifest = json.loads(manifest_source.read_text(encoding="utf-8"))
    connection = duckdb.connect()
    try:
        connection.execute(
            f"CREATE TEMP VIEW rates AS SELECT * FROM read_parquet("
            f"'{_sql_path(parquet_glob)}', union_by_name=true)"
        )
        summary_row = connection.execute(
            """
            SELECT
                count(*) AS rows,
                count(DISTINCT hotel_id) AS hotels,
                min(cast(queried_at AS VARCHAR)) AS queried_at_min,
                max(cast(queried_at AS VARCHAR)) AS queried_at_max,
                count_if(
                    try_cast(trim(cast(room_size_sqm AS VARCHAR), '"') AS DOUBLE) > 0
                ) AS known_room_size_rows,
                count_if(coalesce(tax_inclusion, 'unknown') <> 'unknown') AS known_tax_rows,
                count_if(
                    cancellation_policy IS NOT NULL
                    AND trim(cancellation_policy) <> ''
                ) AS known_cancellation_policy_rows,
                count_if(nightly_adr_twd IS NOT NULL) AS nightly_adr_rows
            FROM rates
            """
        ).fetchone()
        columns = [item[0] for item in connection.description]
        summary = dict(zip(columns, summary_row))

        source_rows = connection.execute(
            """
            SELECT
                coalesce(source_platform, 'unknown') AS source_platform,
                count(*) AS rows,
                count(DISTINCT hotel_id) AS hotels,
                count_if(
                    try_cast(trim(cast(room_size_sqm AS VARCHAR), '"') AS DOUBLE) > 0
                ) AS known_room_size_rows,
                count_if(coalesce(tax_inclusion, 'unknown') <> 'unknown') AS known_tax_rows,
                count_if(
                    cancellation_policy IS NOT NULL
                    AND trim(cancellation_policy) <> ''
                ) AS known_cancellation_policy_rows
            FROM rates
            GROUP BY 1
            ORDER BY 1
            """
        ).fetchall()
        source_columns = [item[0] for item in connection.description]

        cancellation_rows = connection.execute(
            """
            SELECT
                hotel_id,
                coalesce(source_platform, 'unknown') AS source_platform,
                cast(queried_at AS VARCHAR) AS queried_at,
                run_id,
                cancellation_policy,
                cast(check_in AS VARCHAR) AS check_in,
                cast(check_out AS VARCHAR) AS check_out,
                rooms,
                adults,
                children,
                breakfast_included,
                try_cast(
                    trim(cast(room_size_sqm AS VARCHAR), '"') AS DOUBLE
                ) AS room_size_sqm,
                tax_inclusion,
                total_price,
                price_before_tax,
                service_charge,
                tax
            FROM rates
            """
        ).fetchall()
        cancellation_columns = [item[0] for item in connection.description]

        hotel_rows = connection.execute(
            """
            SELECT
                hotel_id,
                count(*) AS rows,
                count_if(
                    try_cast(trim(cast(room_size_sqm AS VARCHAR), '"') AS DOUBLE) > 0
                ) AS known_room_size_rows,
                count_if(coalesce(tax_inclusion, 'unknown') <> 'unknown') AS known_tax_rows,
                count_if(
                    try_cast(trim(cast(room_size_sqm AS VARCHAR), '"') AS DOUBLE)
                    IS NULL
                    OR try_cast(trim(cast(room_size_sqm AS VARCHAR), '"') AS DOUBLE) <= 0
                ) AS unknown_room_size_rows
            FROM rates
            GROUP BY hotel_id
            ORDER BY unknown_room_size_rows DESC, hotel_id
            """
        ).fetchall()
        hotel_columns = [item[0] for item in connection.description]
    finally:
        connection.close()

    if summary["rows"] != manifest["rows"]:
        raise ValueError(
            f"Warehouse analysis row mismatch: manifest={manifest['rows']}, "
            f"parquet={summary['rows']}"
        )

    row_count = int(summary["rows"])
    room_size = int(summary["known_room_size_rows"])
    known_tax = int(summary["known_tax_rows"])
    known_cancel = int(summary["known_cancellation_policy_rows"])
    nightly_adr = int(summary["nightly_adr_rows"])
    cancellation_class_counts: Counter[str] = Counter()
    cancellation_deadline_counts: Counter[str] = Counter()
    cancellation_schedule_counts: Counter[str] = Counter()
    strict_metadata_ready_counts: Counter[str] = Counter()
    strict_metadata_missing_fields: Counter[str] = Counter()
    strict_metadata_missing_fields_by_source: dict[str, Counter[str]] = {}
    strict_metadata_gap_rows: Counter[tuple[str, str]] = Counter()
    strict_metadata_gap_fields: dict[tuple[str, str], Counter[str]] = {}
    structured_cancellation_schedules: Counter[tuple[str, str, str, str]] = Counter()
    unknown_cancellation_policies: Counter[tuple[str, str, str]] = Counter()
    cancellation_blockers: Counter[tuple[str, str, str]] = Counter()
    cancellation_records = [
        dict(zip(cancellation_columns, raw_row)) for raw_row in cancellation_rows
    ]
    for row in cancellation_records:
        hotel_id = row["hotel_id"]
        source_platform = row["source_platform"]
        policy = row["cancellation_policy"]
        check_in = row["check_in"]
        if normalize_cancellation_class(policy) != "unknown":
            cancellation_class_counts[source_platform] += 1
        elif policy and str(policy).strip():
            unknown_cancellation_policies[
                (hotel_id, source_platform, str(policy).strip())
            ] += 1
            cancellation_blockers[
                (
                    classify_cancellation_blocker(policy),
                    hotel_id,
                    source_platform,
                )
            ] += 1
        if normalize_cancellation_deadline(
            {"cancellation_policy": policy, "check_in": check_in}
        ) != "unknown":
            cancellation_deadline_counts[source_platform] += 1
        schedule = normalize_cancellation_schedule(policy)
        if schedule:
            cancellation_schedule_counts[source_platform] += 1
            structured_cancellation_schedules[
                (
                    hotel_id,
                    source_platform,
                    str(policy).strip(),
                    json.dumps(schedule, ensure_ascii=False, sort_keys=True),
                )
            ] += 1
        missing_fields = comparison_key_missing_fields(row)
        if not missing_fields:
            strict_metadata_ready_counts[source_platform] += 1
        else:
            strict_metadata_missing_fields.update(missing_fields)
            strict_metadata_missing_fields_by_source.setdefault(
                source_platform, Counter()
            ).update(missing_fields)
            gap_key = (hotel_id, source_platform)
            strict_metadata_gap_rows[gap_key] += 1
            strict_metadata_gap_fields.setdefault(gap_key, Counter()).update(
                missing_fields
            )
    known_cancellation_class = sum(cancellation_class_counts.values())
    known_cancellation_deadline = sum(cancellation_deadline_counts.values())
    known_cancellation_schedule = sum(cancellation_schedule_counts.values())
    latest_records = _latest_stream_rows(cancellation_records)
    latest_strict_metadata_ready_rows = 0
    latest_strict_metadata_gap_rows: Counter[tuple[str, str]] = Counter()
    latest_strict_metadata_gap_fields: dict[tuple[str, str], Counter[str]] = {}
    latest_strict_metadata_gap_queried_at: dict[tuple[str, str], str] = {}
    for row in latest_records:
        missing_fields = comparison_key_missing_fields(row)
        if not missing_fields:
            latest_strict_metadata_ready_rows += 1
            continue
        gap_key = (row["hotel_id"], row["source_platform"])
        latest_strict_metadata_gap_rows[gap_key] += 1
        latest_strict_metadata_gap_fields.setdefault(gap_key, Counter()).update(
            missing_fields
        )
        latest_strict_metadata_gap_queried_at[gap_key] = max(
            row["queried_at"], latest_strict_metadata_gap_queried_at.get(gap_key, "")
        )

    sources = [dict(zip(source_columns, row)) for row in source_rows]
    for source in sources:
        source_platform = source["source_platform"]
        source["known_cancellation_class_rows"] = cancellation_class_counts[
            source_platform
        ]
        source["known_cancellation_deadline_rows"] = cancellation_deadline_counts[
            source_platform
        ]
        source["known_cancellation_schedule_rows"] = cancellation_schedule_counts[
            source_platform
        ]
        source["strict_metadata_ready_rows"] = strict_metadata_ready_counts[
            source_platform
        ]
        source["strict_metadata_ready_ratio"] = _ratio(
            source["strict_metadata_ready_rows"], source["rows"]
        )
        source["strict_metadata_missing_fields"] = dict(
            sorted(
                strict_metadata_missing_fields_by_source.get(
                    source_platform, Counter()
                ).items(),
                key=lambda item: (-item[1], item[0]),
            )
        )

    hotels_by_unknown_room_size = [
        dict(zip(hotel_columns, row)) for row in hotel_rows
    ]
    hotels_by_unknown_tax = []
    for hotel in hotels_by_unknown_room_size:
        item = dict(hotel)
        item["unknown_tax_rows"] = item["rows"] - item["known_tax_rows"]
        hotels_by_unknown_tax.append(item)
    hotels_by_unknown_tax.sort(
        key=lambda item: (-item["unknown_tax_rows"], item["hotel_id"])
    )

    strict_metadata_gap_hotels = [
        {
            "hotel_id": hotel_id,
            "source_platform": source_platform,
            "rows": rows,
            "missing_fields": dict(
                sorted(
                    strict_metadata_gap_fields[(hotel_id, source_platform)].items(),
                    key=lambda item: (-item[1], item[0]),
                )
            ),
        }
        for (hotel_id, source_platform), rows in sorted(
            strict_metadata_gap_rows.items(),
            key=lambda item: (-item[1], *item[0]),
        )
    ]
    latest_strict_metadata_gap_hotels = [
        {
            "hotel_id": hotel_id,
            "source_platform": source_platform,
            "rows": rows,
            "latest_queried_at": latest_strict_metadata_gap_queried_at[
                (hotel_id, source_platform)
            ],
            "missing_fields": dict(
                sorted(
                    latest_strict_metadata_gap_fields[
                        (hotel_id, source_platform)
                    ].items(),
                    key=lambda item: (-item[1], item[0]),
                )
            ),
        }
        for (hotel_id, source_platform), rows in sorted(
            latest_strict_metadata_gap_rows.items(),
            key=lambda item: (-item[1], *item[0]),
        )
    ]
    reviews = _load_strict_metadata_reviews(reviews_source)
    reviews_by_key = {_strict_metadata_review_key(item): item for item in reviews}
    matched_review_keys: set[tuple[str, str, tuple[str, ...]]] = set()
    actionable_strict_metadata_gap_hotels = []
    reviewed_strict_metadata_gaps = []
    for gap in strict_metadata_gap_hotels:
        key = _strict_metadata_review_key(gap)
        review = reviews_by_key.get(key)
        if review is None:
            actionable_strict_metadata_gap_hotels.append(gap)
            continue
        matched_review_keys.add(key)
        reviewed_strict_metadata_gaps.append(
            {
                **gap,
                "review_status": review["status"],
                "reviewed_at": review["reviewed_at"],
                "review_evidence_urls": review["evidence_urls"],
                "review_note": review["note"],
            }
        )
    actionable_latest_strict_metadata_gap_hotels = []
    for gap in latest_strict_metadata_gap_hotels:
        key = _strict_metadata_review_key(gap)
        review = reviews_by_key.get(key)
        if review is None:
            actionable_latest_strict_metadata_gap_hotels.append(gap)
            continue
        if key not in matched_review_keys:
            matched_review_keys.add(key)
            reviewed_strict_metadata_gaps.append(
                {
                    **gap,
                    "review_status": review["status"],
                    "reviewed_at": review["reviewed_at"],
                    "review_evidence_urls": review["evidence_urls"],
                    "review_note": review["note"],
                }
            )
    stale_reviews = [
        review
        for review in reviews
        if _strict_metadata_review_key(review) not in matched_review_keys
    ]

    payload = {
        "schema_version": "1.10",
        "input": str(parquet_glob).replace("\\", "/"),
        "manifest_sha256": [
            {"month": item["month"], "sha256": item["sha256"]}
            for item in manifest["partitions"]
        ],
        "rows": row_count,
        "natural_keys": int(manifest["natural_keys"]),
        "hotels": int(summary["hotels"]),
        "queried_at": {
            "min": summary["queried_at_min"],
            "max": summary["queried_at_max"],
        },
        "quality": {
            "known_room_size_rows": room_size,
            "known_room_size_ratio": _ratio(room_size, row_count),
            "known_tax_rows": known_tax,
            "known_tax_ratio": _ratio(known_tax, row_count),
            "known_cancellation_policy_rows": known_cancel,
            "known_cancellation_policy_ratio": _ratio(known_cancel, row_count),
            "known_cancellation_class_rows": known_cancellation_class,
            "known_cancellation_class_ratio": _ratio(
                known_cancellation_class, row_count
            ),
            "known_cancellation_deadline_rows": known_cancellation_deadline,
            "known_cancellation_deadline_ratio": _ratio(
                known_cancellation_deadline, row_count
            ),
            "known_cancellation_schedule_rows": known_cancellation_schedule,
            "known_cancellation_schedule_ratio": _ratio(
                known_cancellation_schedule, row_count
            ),
            "strict_metadata_ready_rows": sum(strict_metadata_ready_counts.values()),
            "strict_metadata_ready_ratio": _ratio(
                sum(strict_metadata_ready_counts.values()), row_count
            ),
            "latest_rows": len(latest_records),
            "latest_strict_metadata_ready_rows": latest_strict_metadata_ready_rows,
            "latest_strict_metadata_ready_ratio": _ratio(
                latest_strict_metadata_ready_rows, len(latest_records)
            ),
            "strict_metadata_missing_fields": dict(
                sorted(
                    strict_metadata_missing_fields.items(),
                    key=lambda item: (-item[1], item[0]),
                )
            ),
            "nightly_adr_rows": nightly_adr,
            "nightly_adr_ratio": _ratio(nightly_adr, row_count),
        },
        "sources": sources,
        "hotels_by_unknown_room_size": hotels_by_unknown_room_size,
        "hotels_by_unknown_tax": hotels_by_unknown_tax,
        "unknown_cancellation_policies": [
            {
                "hotel_id": hotel_id,
                "source_platform": source_platform,
                "cancellation_policy": policy,
                "rows": rows,
            }
            for (hotel_id, source_platform, policy), rows in sorted(
                unknown_cancellation_policies.items(),
                key=lambda item: (-item[1], *item[0]),
            )
        ],
        "cancellation_blockers": [
            {
                "reason": reason,
                "hotel_id": hotel_id,
                "source_platform": source_platform,
                "rows": rows,
            }
            for (reason, hotel_id, source_platform), rows in sorted(
                cancellation_blockers.items(),
                key=lambda item: (-item[1], *item[0]),
            )
        ],
        "strict_metadata_gap_hotels": strict_metadata_gap_hotels,
        "actionable_strict_metadata_gap_hotels": (
            actionable_strict_metadata_gap_hotels
        ),
        "latest_strict_metadata_gap_hotels": latest_strict_metadata_gap_hotels,
        "actionable_latest_strict_metadata_gap_hotels": (
            actionable_latest_strict_metadata_gap_hotels
        ),
        "reviewed_strict_metadata_gaps": reviewed_strict_metadata_gaps,
        "strict_metadata_review_registry_entries": len(reviews),
        "strict_metadata_matched_review_entries": len(matched_review_keys),
        "strict_metadata_stale_review_entries": stale_reviews,
        "structured_cancellation_schedules": [
            {
                "hotel_id": hotel_id,
                "source_platform": source_platform,
                "cancellation_policy": policy,
                "schedule": json.loads(schedule_json),
                "rows": rows,
            }
            for (
                hotel_id,
                source_platform,
                policy,
                schedule_json,
            ), rows in sorted(
                structured_cancellation_schedules.items(),
                key=lambda item: (-item[1], *item[0]),
            )
        ],
    }
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return payload


def review_diagnostics(payload: dict) -> list[dict]:
    """Compare review signatures without treating absent gaps as proof of resolution."""
    latest = {
        _strict_metadata_review_key(row)[:2]: sorted(row["missing_fields"])
        for row in payload["latest_strict_metadata_gap_hotels"]
    }
    actionable = {
        _strict_metadata_review_key(row)
        for row in payload["actionable_latest_strict_metadata_gap_hotels"]
    }
    diagnostics = []
    for category, key in (
        ("stale", "strict_metadata_stale_review_entries"),
        ("actionable_latest", "actionable_latest_strict_metadata_gap_hotels"),
    ):
        for row in payload[key]:
            hotel, source, fields = _strict_metadata_review_key(row)
            current = latest.get((hotel, source))
            diagnostics.append({
                "category": category,
                "hotel_id": hotel,
                "source_platform": source,
                "missing_fields": list(fields),
                "latest_gap_fields": current,
                "latest_gap_actionable": (
                    (hotel, source, tuple(current)) in actionable if current is not None else None
                ),
            })
    return diagnostics


def main() -> None:
    payload = build_warehouse_analysis()
    for diagnostic in review_diagnostics(payload):
        print(json.dumps({"strict_metadata_review": diagnostic}, sort_keys=True))
    PUBLIC_TARGET.parent.mkdir(parents=True, exist_ok=True)
    PUBLIC_TARGET.write_text(
        json.dumps(public_quality_payload(payload), ensure_ascii=False, indent=2)
        + "\n",
        encoding="utf-8",
    )
    print(
        f"Profiled {payload['rows']} Parquet rows across "
        f"{payload['hotels']} hotels and {len(payload['sources'])} sources; "
        f"wrote {PUBLIC_TARGET}"
    )


if __name__ == "__main__":
    main()
