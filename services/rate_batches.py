"""Select explicitly linked official supplements within one hotel/source stream."""

from datetime import UTC, datetime, timedelta


def collected_by_run(row: dict, run_id: str | None) -> bool:
    """Credit an official supplement to its collector, never to its parent."""
    stored = row.get("run_id")
    if not run_id or not isinstance(stored, str):
        return False
    if stored == run_id:
        return True
    if row.get("source_platform") != "official":
        return False
    parts = stored.split(":")
    return (
        len(parts) == 3 and parts[0] == "supplement"
        and all(part and part == part.strip() for part in parts[1:])
        and parts[1] != parts[2] and parts[2] == run_id
    )


def linked_run_rows(rows: list[dict], latest: dict) -> list[dict]:
    """Keep exact runs by default. Only supplement:<parent>:<id> can extend a run."""
    run_id = latest["run_id"]
    current = [row for row in rows if row.get("run_id") == run_id]
    if latest.get("source_platform") != "official" or not str(run_id).startswith("supplement:"):
        return current
    parts = run_id.split(":")
    if len(parts) != 3 or not parts[1] or not parts[2]:
        return current

    def timestamp(row):
        # DuckDB emits UTC wall times without offsets for the warehouse mirror.
        value = datetime.fromisoformat(row["queried_at"])
        return value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)

    def belongs_to_parent(row):
        candidate = row.get("run_id") or ""
        if candidate == parts[1]:
            return True
        # More than one supplemental collection can finish on the same Taipei day.
        fields = candidate.split(":")
        return len(fields) == 3 and fields[:2] == parts[:2] and bool(fields[2])

    end = timestamp(latest)
    start = (end + timedelta(hours=8)).replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(hours=8)
    return [
        row for row in rows
        if (
            belongs_to_parent(row)
            and row.get("source_platform") == "official"
            and row.get("hotel_id") == latest.get("hotel_id")
            and start <= timestamp(row) <= end
        )
    ]
