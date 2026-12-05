"""End-to-end offline demo runner for Warren's calendar integration checkpoint.

Pipeline:
  Mock Google/Neptun JSON -> Shared Parser -> SQLite Repository (round-trip)
  -> Schedule Processor (dedup, interval union, free slots, long days, nudges)
  -> Terminal ASCII Report + Self-Contained HTML Preview

Run from repo root:
  python Attila/calendar_integration/checkpoint/demo_run.py
Or from inside Attila/:
  python calendar_integration/checkpoint/demo_run.py
"""

from __future__ import annotations

import argparse
import sys
from datetime import date, timedelta
from pathlib import Path

# Ensure imports resolve cleanly whether executed from checkpoint/ or promoted calendar_integration/,
# and from either repo root (warren/) or inside Attila/
_THIS_FILE = Path(__file__).resolve()
_THIS_DIR = _THIS_FILE.parent
_IN_CHECKPOINT = _THIS_DIR.name == "checkpoint"
_CALENDAR_DIR = _THIS_DIR.parent if _IN_CHECKPOINT else _THIS_DIR
_ATTILA_DIR = _CALENDAR_DIR.parent
if str(_ATTILA_DIR) not in sys.path:
    sys.path.insert(0, str(_ATTILA_DIR))

if _IN_CHECKPOINT:
    from calendar_integration.checkpoint.mock_provider import (  # noqa: E402
        DEFAULT_MOCK_DATA_DIR,
        MockCalendarProvider,
    )
    from calendar_integration.checkpoint.processor import build_week_summaries  # noqa: E402
    from calendar_integration.checkpoint.repository import CalendarRepository  # noqa: E402
    from calendar_integration.checkpoint.tz_utils import (  # noqa: E402
        day_bounds,
        get_budapest_tz,
    )
    from calendar_integration.checkpoint.visualizer import (  # noqa: E402
        generate_html_preview,
        render_terminal_report,
    )
else:
    from calendar_integration.mock_provider import (  # noqa: E402
        DEFAULT_MOCK_DATA_DIR,
        MockCalendarProvider,
    )
    from calendar_integration.processor import build_week_summaries  # noqa: E402
    from calendar_integration.repository import CalendarRepository  # noqa: E402
    from calendar_integration.tz_utils import (  # noqa: E402
        day_bounds,
        get_budapest_tz,
    )
    from calendar_integration.visualizer import (  # noqa: E402
        generate_html_preview,
        render_terminal_report,
    )


def _configure_console_encoding() -> None:
    """Best-effort UTF-8 console output on Windows PowerShell."""
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def run_demo(
    start_date: date = date(2026, 12, 1),
    days: int = 7,
    db_path: str = ":memory:",
    html_output: Path | None = None,
    mock_data_dir: Path | None = None,
) -> Path:
    """Execute the complete mock calendar pipeline and return HTML preview path."""
    tz = get_budapest_tz()
    range_start, _ = day_bounds(start_date, 0, 24, tz)
    _, range_end = day_bounds(start_date + timedelta(days=days - 1), 0, 24, tz)

    provider = MockCalendarProvider(mock_data_dir=mock_data_dir)
    calendars = provider.list_calendars()
    raw_events = provider.fetch_events(range_start, range_end)

    # Persist into SQLite and read back to verify storage round-trip
    with CalendarRepository(db_path=db_path) as repo:
        upserted = repo.upsert_events(raw_events)
        persisted_events = repo.get_events_in_range(range_start, range_end)

    summaries = build_week_summaries(
        events=persisted_events,
        start_date=start_date,
        days=days,
        long_day_threshold_minutes=480,
    )

    report = render_terminal_report(summaries)
    out_path = html_output or (DEFAULT_MOCK_DATA_DIR / "calendar_preview.html")
    generated_html = generate_html_preview(summaries, output_path=out_path)

    print(
        f"[Warren Demo] Loaded {len(calendars)} calendars, "
        f"parsed {len(raw_events)} raw events -> upserted {upserted} into SQLite ({db_path}) "
        f"-> deduplicated to {sum(len(s.events) for s in summaries)} events."
    )
    print()
    print(report)
    print(f"[Warren Demo] HTML visual preview written to: {generated_html}")
    return generated_html


def main() -> int:
    _configure_console_encoding()
    parser = argparse.ArgumentParser(
        description="Run Warren's offline Google Calendar + Neptun pipeline demo."
    )
    parser.add_argument(
        "--start-date",
        default="2026-12-01",
        help="Start date in YYYY-MM-DD format (default: 2026-12-01)",
    )
    parser.add_argument(
        "--days",
        type=int,
        default=7,
        help="Number of days to summarize (default: 7)",
    )
    parser.add_argument(
        "--db-path",
        default=":memory:",
        help="SQLite DB path (default: :memory:)",
    )
    parser.add_argument(
        "--html-out",
        default=None,
        help="Output path for self-contained HTML preview",
    )
    args = parser.parse_args()

    run_demo(
        start_date=date.fromisoformat(args.start_date),
        days=args.days,
        db_path=args.db_path,
        html_output=Path(args.html_out) if args.html_out else None,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
