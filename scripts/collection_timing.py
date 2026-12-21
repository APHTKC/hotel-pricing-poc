"""Record elapsed time since the latest daily cron slot at runner setup."""

import json
import os
from datetime import UTC, datetime, timedelta, timezone


def collection_timing(cron: str, observed: datetime) -> dict:
    minute, hour, *days = cron.split()
    if days != ["*", "*", "*"] or observed.utcoffset() is None:
        raise ValueError("Expected daily UTC cron and timezone-aware observation")
    now = observed.astimezone(UTC)
    slot = now.replace(hour=int(hour), minute=int(minute), second=0, microsecond=0)
    if slot > now:
        slot -= timedelta(days=1)
    return {
        "cron": cron,
        "latest_slot_taipei": slot.astimezone(timezone(timedelta(hours=8))).isoformat(),
        "observed_at_utc": now.isoformat(),
        "seconds_since_slot": int((now - slot).total_seconds()),
    }


if __name__ == "__main__":
    timing = collection_timing(os.environ["COLLECTION_CRON"], datetime.now(UTC))
    print(json.dumps(timing))
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as summary:
        print(f"Latest Taipei schedule slot {timing['latest_slot_taipei']} "
              f"({timing['seconds_since_slot'] // 60} minutes before runner setup)", file=summary)
