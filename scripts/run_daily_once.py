import asyncio
import os
from pathlib import Path

from app.settings import get_settings
from jobs.daily_rates import TAIPEI_TIMEZONE, run_daily_rates
from services.timezones import local_date_at


async def main() -> None:
    settings = get_settings()
    result = await run_daily_rates(settings)
    print(result.model_dump_json(indent=2))
    if output := os.environ.get("GITHUB_OUTPUT"):
        with Path(output).open("a", encoding="utf-8") as handle:
            handle.write(f"has_new_rates={str(result.observations > 0).lower()}\n")
    if summary := os.environ.get("GITHUB_STEP_SUMMARY"):
        day = local_date_at(result.started_at, TAIPEI_TIMEZONE)
        missing = sorted(hotel for hotel, count in result.priority_live_rows.items() if count == 0)
        with Path(summary).open("a", encoding="utf-8") as handle:
            handle.write(f"## Priority hotel rates for {day} (Taipei)\n\n")
            handle.write(f"- New observations saved by this run: {result.observations}\n")
            handle.write(f"- Priority hotels that returned live official rates: {sum(count > 0 for count in result.priority_live_rows.values())}\n")
            handle.write(f"- Priority hotels already covered before recovery: {len(result.priority_already_covered)}\n")
            if missing:
                handle.write("- Priority hotels with no live official rates this run: " + ", ".join(missing) + "\n")
            if result.core_missing_dates:
                handle.write("\n### Core hotels · previous 30 complete Taipei query days\n\n")
                handle.write("Live official quotes for one room and two adults. A gap does not imply sold out.\n\n")
                handle.write("| Hotel | Days covered | Missing query dates |\n|---|---:|---|\n")
                for hotel_id, gaps in result.core_missing_dates.items():
                    dates = ", ".join(d.isoformat() for d in gaps) or "—"
                    handle.write(f"| {hotel_id} | {30 - len(gaps)}/30 | {dates} |\n")
    if result.observations == 0 and not settings.priority_only:
        raise SystemExit(
            "No live observations were collected; existing published data was preserved."
        )


if __name__ == "__main__":
    asyncio.run(main())
