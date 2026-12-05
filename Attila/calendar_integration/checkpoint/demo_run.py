"""End-to-end demo runner for Warren's calendar integration (mock & live Google modes).

Pipeline:
  CalendarService (MockCalendarProvider or GoogleCalendarProvider)
  -> Shared Parser -> SQLite Repository (round-trip)
  -> Schedule Processor (dedup, interval union, free slots, rolling stress & nudges)
  -> Terminal ASCII Report + Self-Contained Interactive HTML Preview

Run offline 60-day demo from repo root:
  python Attila/calendar_integration/checkpoint/demo_run.py
Run live Google Calendar sync after OAuth setup:
  python Attila/calendar_integration/demo_run.py --mode google --start-date 2026-11-01 --days 60
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path
from typing import Literal

# Promotion-safe path resolution: works identically inside checkpoint/ or promoted
# calendar_integration/, and whether executed from repo root or inside Attila/.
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
    )
    from calendar_integration.checkpoint.processor import (  # noqa: E402
        detect_stress_periods,
    )
    from calendar_integration.checkpoint.service import CalendarService  # noqa: E402
    from calendar_integration.checkpoint.visualizer import (  # noqa: E402
        generate_html_preview,
        render_terminal_report,
    )
else:
    from calendar_integration.mock_provider import DEFAULT_MOCK_DATA_DIR  # noqa: E402
    from calendar_integration.processor import detect_stress_periods  # noqa: E402
    from calendar_integration.service import CalendarService  # noqa: E402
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
    mode: Literal["mock", "google"] = "mock",
    start_date: date = date(2026, 11, 1),
    days: int = 60,
    db_path: str = ":memory:",
    credentials_path: Path | str | None = None,
    token_path: Path | str | None = None,
    html_output: Path | None = None,
    mock_data_dir: Path | None = None,
) -> Path:
    """Execute the complete calendar sync/analysis pipeline and return HTML preview path."""
    resolved_creds = (
        Path(credentials_path)
        if credentials_path is not None
        else (_CALENDAR_DIR / "credentials.json")
    )
    resolved_token = (
        Path(token_path) if token_path is not None else (_CALENDAR_DIR / "token.json")
    )

    with CalendarService(
        mode=mode,
        db_path=db_path,
        credentials_path=resolved_creds,
        token_path=resolved_token,
        mock_data_dir=mock_data_dir,
    ) as svc:
        calendars = svc.list_calendars()
        synced_events = svc.sync(start_date=start_date, days=days)
        summaries = svc.get_summaries(
            start_date=start_date,
            days=days,
            long_day_threshold_minutes=480,
        )

    stress_periods = detect_stress_periods(summaries)
    report = render_terminal_report(summaries)
    out_path = html_output or (DEFAULT_MOCK_DATA_DIR / "calendar_preview.html")
    generated_html = generate_html_preview(summaries, output_path=out_path)

    dedup_event_count = sum(len(s.events) for s in summaries)
    print(
        f"[Warren Demo] Mode: {mode.upper()} | Loaded {len(calendars)} calendar(s), "
        f"synced {len(synced_events)} raw events -> SQLite ({db_path}) "
        f"-> deduplicated to {dedup_event_count} events across {days} days | "
        f"Detected {len(stress_periods)} stress period(s)."
    )
    print()
    print(report)
    print()
    print(f"[Warren Demo] HTML visual preview written to: {generated_html}")
    return generated_html


def main() -> int:
    _configure_console_encoding()
    parser = argparse.ArgumentParser(
        description="Run Warren's Google Calendar + Neptun pipeline demo (mock or live)."
    )
    parser.add_argument(
        "--mode",
        choices=("mock", "google"),
        default="mock",
        help="Calendar provider mode: 'mock' (offline) or 'google' (live OAuth). Default: mock",
    )
    parser.add_argument(
        "--start-date",
        default="2026-11-01",
        help="Start date in YYYY-MM-DD format (default: 2026-11-01)",
    )
    parser.add_argument(
        "--days",
        type=int,
        default=60,
        help="Number of days to sync and summarize (default: 60)",
    )
    parser.add_argument(
        "--db-path",
        default=":memory:",
        help="SQLite DB path (default: :memory:)",
    )
    parser.add_argument(
        "--credentials",
        default=None,
        help="Path to Google OAuth desktop credentials.json (for --mode google)",
    )
    parser.add_argument(
        "--token",
        default=None,
        help="Path to cached Google OAuth token.json (for --mode google)",
    )
    parser.add_argument(
        "--html-out",
        default=None,
        help="Output path for self-contained HTML preview",
    )
    args = parser.parse_args()

    run_demo(
        mode=args.mode,
        start_date=date.fromisoformat(args.start_date),
        days=args.days,
        db_path=args.db_path,
        credentials_path=args.credentials,
        token_path=args.token,
        html_output=Path(args.html_out) if args.html_out else None,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
