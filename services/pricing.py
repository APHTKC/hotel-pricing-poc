from __future__ import annotations

from collections.abc import Mapping
from datetime import date
from decimal import Decimal, DecimalException, InvalidOperation
from typing import Any


def field(row: object, name: str, default: Any = None) -> Any:
    if isinstance(row, Mapping):
        return row.get(name, default)
    return getattr(row, name, default)


def standard_occupancy(row: object) -> bool:
    """Require explicit counts for the one-room, two-adult coverage sample."""
    counts = (field(row, "rooms"), field(row, "adults"), field(row, "children"))
    return counts == (1, 2, 0) and not any(isinstance(value, bool) for value in counts)


def one_night_arrival(row: dict) -> date | None:
    """Require dated JSONL evidence for a one-night coverage claim."""
    if isinstance(row.get("nights"), bool) or row.get("nights") != 1:
        return None
    try:
        stay = date.fromisoformat(row["check_in"])
        departure = date.fromisoformat(row["check_out"])
    except (KeyError, TypeError, ValueError):
        return None
    return stay if (departure - stay).days == 1 else None


def stay_nights(row: object) -> int | None:
    """Return the actual positive stay length, preferring the date interval."""
    check_in = field(row, "check_in")
    check_out = field(row, "check_out")
    try:
        arrival = check_in if isinstance(check_in, date) else date.fromisoformat(str(check_in))
        departure = check_out if isinstance(check_out, date) else date.fromisoformat(str(check_out))
        interval = (departure - arrival).days
        # Explicit dates override a conflicting legacy night count.
        return interval if interval > 0 else None
    except (TypeError, ValueError):
        if check_in is not None and check_out is not None:
            return None
    raw_nights = field(row, "nights", 1)
    if raw_nights is None:
        raw_nights = 1
    if isinstance(raw_nights, bool):
        return None
    try:
        nights = int(raw_nights)
    except (TypeError, ValueError, OverflowError):
        return None
    if not isinstance(raw_nights, str) and nights != raw_nights:
        return None
    return nights if nights > 0 else None


def nightly_adr_twd(row: object) -> Decimal | None:
    """Normalize a stay total to one room-night in TWD."""
    total = field(row, "total_twd")
    if total is None:
        total = field(row, "total_price")
        currency = str(field(row, "currency", "TWD") or "TWD").upper()
        if currency not in {"TWD", "NTD"}:
            try:
                amount = Decimal(str(total))
                rate = Decimal(str(field(row, "fx_rate_to_twd")))
                if not amount.is_finite() or amount <= 0 or not rate.is_finite() or rate <= 0:
                    return None
                total = amount * rate
            except (TypeError, ValueError, DecimalException):
                return None
    nights = stay_nights(row)
    try:
        value = Decimal(str(total))
    except (TypeError, ValueError, InvalidOperation):
        return None
    if not value.is_finite() or value <= 0 or not nights:
        return None
    return value / Decimal(nights)


def nightly_price_per_sqm_twd(row: object) -> Decimal | None:
    nightly = nightly_adr_twd(row)
    raw_size = field(row, "room_size_sqm")
    if raw_size is None:
        # A legacy unit can fill missing area, but cannot rescue a rejected total.
        if nightly is None and any(field(row, k) is not None for k in ("total_twd", "total_price")):
            return None
        try:
            legacy_unit = Decimal(str(field(row, "price_per_sqm")))
        except (TypeError, ValueError, InvalidOperation):
            return None
        nights = stay_nights(row)
        if not legacy_unit.is_finite() or legacy_unit <= 0 or not nights:
            return None
        return legacy_unit / Decimal(nights)
    try:
        size = Decimal(str(raw_size))
    except (TypeError, ValueError, InvalidOperation):
        return None
    if nightly is None or not size.is_finite() or size <= 0:
        return None
    return nightly / size
