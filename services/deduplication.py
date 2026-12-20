from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import UTC, date, datetime
from typing import Any, TypeVar


T = TypeVar("T")
NaturalKey = tuple[str, ...]


def _field(row: object, name: str) -> Any:
    if isinstance(row, Mapping):
        return row.get(name)
    return getattr(row, name, None)


def _date_text(value: Any) -> str:
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    text = str(value or "")
    return text[:10]


def _timestamp_order(row: object) -> tuple[bool, str]:
    """Compare instants within a storage key, preserving legacy wall times."""
    value = _field(row, "queried_at")
    try:
        stamp = value if isinstance(value, datetime) else datetime.fromisoformat(str(value))
        if stamp.tzinfo is not None:
            stamp = stamp.astimezone(UTC).replace(tzinfo=None)
    except (ValueError, OverflowError):
        return False, str(value or "")
    return True, stamp.isoformat(timespec="microseconds")


def _normalized_text(row: object, name: str, default: str = "") -> str:
    value = _field(row, name)
    if value in (None, ""):
        value = default
    return str(value).strip()


def _occupancy_text(row: object, name: str, default: int) -> str:
    """Normalize model defaults while keeping invalid legacy values distinct."""
    value = _field(row, name)
    if value in (None, ""):
        value = default
    return str(value).strip()


def _currency_text(row: object) -> str:
    currency = _normalized_text(row, "currency").upper()
    return "TWD" if currency == "NTD" else currency


def observation_natural_key(row: object) -> NaturalKey:
    """Return the stable daily natural key used by storage and publishing.

    Some booking engines omit their internal room/rate codes. Names are used
    only as a fallback in those cases so distinct public plans are not lost.
    """

    room_code = _field(row, "room_type_code")
    rate_code = _field(row, "rate_plan_code")
    room_key = str(room_code) if room_code not in (None, "") else f"name:{_field(row, 'room_type_name') or ''}"
    rate_key = str(rate_code) if rate_code not in (None, "") else f"name:{_field(row, 'rate_plan_name') or ''}"
    return (
        str(_field(row, "hotel_id") or ""),
        _normalized_text(row, "source_platform", "official").lower(),
        _date_text(_field(row, "check_in")),
        _date_text(_field(row, "check_out")),
        _occupancy_text(row, "rooms", 1),
        _occupancy_text(row, "adults", 2),
        _occupancy_text(row, "children", 0),
        room_key,
        rate_key,
        _currency_text(row),
        _date_text(_field(row, "queried_at")),
    )


def deduplicate_observations(rows: Iterable[T], *, keep: str = "latest") -> list[T]:
    """Deduplicate observations while preserving deterministic ordering."""

    if keep not in {"first", "latest"}:
        raise ValueError("keep must be 'first' or 'latest'")
    unique: dict[NaturalKey, T] = {}
    for row in rows:
        key = observation_natural_key(row)
        if keep == "first" and key in unique:
            continue
        if (
            keep == "latest"
            and key in unique
            and _timestamp_order(row) < _timestamp_order(unique[key])
        ):
            continue
        unique[key] = row
    return list(unique.values())
