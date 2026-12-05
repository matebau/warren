"""Pure-stdlib RFC 5545 iCalendar (.ics) exporter for Warren's 60-day mock data.

Reads ``google_events.json`` (and ``google_calendars.json``) and writes two
ready-to-import ``.ics`` files into ``mock_data/ics_exports/``:
  - ``demo_primary_work.ics``    (Personal, work shifts, study sessions, deadlines)
  - ``demo_neptun_orarend.ics``  (Neptun physics lectures, labs, ZH midterms, exams)

RFC 5545 compliance details:
  - UTF-8 encoding with strict CRLF (``\\r\\n``) line endings
  - ``VTIMEZONE`` definition for ``Europe/Budapest`` (CET +0100 / CEST +0200)
  - Proper escaping of backslashes, commas, semicolons, and newlines
  - UTF-8-safe 75-octet line folding
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path
from typing import Any

PRIMARY_CAL_ID = "primary"
NEPTUN_CAL_ID = "neptun_orarend@group.calendar.google.com"

PRODID = "-//Warren Finance AI//Calendar Demo Export v2//HU"
DEFAULT_DTSTAMP = "20261101T000000Z"

_BUDAPEST_VTIMEZONE_LINES = [
    "BEGIN:VTIMEZONE",
    "TZID:Europe/Budapest",
    "X-LIC-LOCATION:Europe/Budapest",
    "BEGIN:DAYLIGHT",
    "TZOFFSETFROM:+0100",
    "TZOFFSETTO:+0200",
    "TZNAME:CEST",
    "DTSTART:19700329T020000",
    "RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=-1SU",
    "END:DAYLIGHT",
    "BEGIN:STANDARD",
    "TZOFFSETFROM:+0200",
    "TZOFFSETTO:+0100",
    "TZNAME:CET",
    "DTSTART:19701025T030000",
    "RRULE:FREQ=YEARLY;BYMONTH=10;BYDAY=-1SU",
    "END:STANDARD",
    "END:VTIMEZONE",
]


def escape_ics_text(text: str) -> str:
    """Escape text per RFC 5545 section 3.3.11 (\\\\, ;, ,, newlines)."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized = normalized.replace("\\", "\\\\")
    normalized = normalized.replace(";", "\\;")
    normalized = normalized.replace(",", "\\,")
    normalized = normalized.replace("\n", "\\n")
    return normalized


def fold_ics_line(line: str, max_octets: int = 75) -> str:
    """Fold a single ICS content line at 75 UTF-8 octets using CRLF + space."""
    encoded = line.encode("utf-8")
    if len(encoded) <= max_octets:
        return line

    chunks: list[str] = []
    current_chars: list[str] = []
    current_octets = 0
    limit = max_octets

    for ch in line:
        ch_bytes = len(ch.encode("utf-8"))
        if current_octets + ch_bytes > limit and current_chars:
            chunks.append("".join(current_chars))
            current_chars = [ch]
            current_octets = ch_bytes
            # Continuation lines start with a single leading space (1 octet)
            limit = max_octets - 1
        else:
            current_chars.append(ch)
            current_octets += ch_bytes

    if current_chars:
        chunks.append("".join(current_chars))

    return "\r\n ".join(chunks)


def _format_local_datetime(iso_value: str) -> str:
    """Convert an ISO-8601 datetime string into ``YYYYMMDDTHHMMSS``."""
    raw = iso_value.strip()
    if raw.endswith(("Z", "z")):
        raw = raw[:-1] + "+00:00"
    dt = datetime.fromisoformat(raw)
    return dt.strftime("%Y%m%dT%H%M%S")


def _format_date_only(iso_date: str) -> str:
    """Convert ``YYYY-MM-DD`` into ``YYYYMMDD``."""
    return iso_date.strip().replace("-", "")


def build_ics_content(
    calendar_name: str,
    items: list[dict[str, Any]],
    *,
    timezone_name: str = "Europe/Budapest",
    dtstamp: str = DEFAULT_DTSTAMP,
) -> str:
    """Serialize Google Calendar API v3 event items into RFC 5545 ICS text."""
    lines: list[str] = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:{PRODID}",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{escape_ics_text(calendar_name)}",
        f"X-WR-TIMEZONE:{timezone_name}",
    ]
    lines.extend(_BUDAPEST_VTIMEZONE_LINES)

    for item in items:
        if item.get("status") == "cancelled":
            continue
        start_obj = item.get("start") or {}
        end_obj = item.get("end") or {}
        event_id = str(item.get("id") or "warren-event")
        summary = str(item.get("summary") or "(Cím nélküli esemény)").strip()
        location = str(item.get("location") or "").strip()
        description = str(item.get("description") or "").strip()

        is_all_day = "date" in start_obj and "dateTime" not in start_obj
        lines.append("BEGIN:VEVENT")
        lines.append(f"UID:{event_id}@warren-demo.local")
        lines.append(f"DTSTAMP:{dtstamp}")

        if is_all_day:
            lines.append(f"DTSTART;VALUE=DATE:{_format_date_only(str(start_obj['date']))}")
            lines.append(f"DTEND;VALUE=DATE:{_format_date_only(str(end_obj['date']))}")
        else:
            ev_tz = str(start_obj.get("timeZone") or timezone_name)
            start_fmt = _format_local_datetime(str(start_obj["dateTime"]))
            end_fmt = _format_local_datetime(str(end_obj["dateTime"]))
            lines.append(f"DTSTART;TZID={ev_tz}:{start_fmt}")
            lines.append(f"DTEND;TZID={ev_tz}:{end_fmt}")

        lines.append(f"SUMMARY:{escape_ics_text(summary)}")
        if location:
            lines.append(f"LOCATION:{escape_ics_text(location)}")
        if description:
            lines.append(f"DESCRIPTION:{escape_ics_text(description)}")
        lines.append("STATUS:CONFIRMED")
        lines.append("END:VEVENT")

    lines.append("END:VCALENDAR")

    folded_lines = [fold_ics_line(line) for line in lines]
    return "\r\n".join(folded_lines) + "\r\n"


def export_mock_ics_files(
    mock_data_dir: Path | str | None = None,
    export_dir: Path | str | None = None,
) -> dict[str, tuple[Path, int]]:
    """Read ``google_events.json`` and write both ready-to-import ``.ics`` files."""
    base_dir = Path(mock_data_dir) if mock_data_dir is not None else Path(__file__).resolve().parent
    out_dir = Path(export_dir) if export_dir is not None else (base_dir / "ics_exports")
    out_dir.mkdir(parents=True, exist_ok=True)

    events_file = base_dir / "google_events.json"
    with events_file.open("r", encoding="utf-8") as fh:
        raw_payload = json.load(fh)

    calendars_map = raw_payload.get("calendars", {})

    export_plan = [
        (PRIMARY_CAL_ID, "demo_primary_work.ics", "Warren Demo - Munka & Személyes"),
        (NEPTUN_CAL_ID, "demo_neptun_orarend.ics", "Neptun - Fizika Órarend (Demo)"),
    ]

    results: dict[str, tuple[Path, int]] = {}
    for cal_id, filename, fallback_name in export_plan:
        cal_payload = calendars_map.get(cal_id, {})
        items = [it for it in cal_payload.get("items", []) if isinstance(it, dict)]
        cal_name = str(cal_payload.get("summary") or fallback_name)
        tz_name = str(cal_payload.get("timeZone") or "Europe/Budapest")

        ics_text = build_ics_content(
            calendar_name=cal_name,
            items=items,
            timezone_name=tz_name,
        )
        out_path = out_dir / filename
        # Write raw UTF-8 bytes so CRLF endings are preserved identically on Windows/Linux
        out_path.write_bytes(ics_text.encode("utf-8"))
        results[filename] = (out_path, len(items))

    return results


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Export Warren's 60-day mock calendar JSON into RFC 5545 .ics files."
    )
    parser.add_argument(
        "--mock-data-dir",
        default=None,
        help="Directory containing google_events.json (default: next to this script)",
    )
    parser.add_argument(
        "--out-dir",
        default=None,
        help="Destination directory for .ics files (default: mock_data/ics_exports/)",
    )
    args = parser.parse_args()

    results = export_mock_ics_files(
        mock_data_dir=args.mock_data_dir,
        export_dir=args.out_dir,
    )
    print("[Warren ICS Exporter] Generated ready-to-import RFC 5545 .ics files:")
    for filename, (path, count) in results.items():
        size_kb = path.stat().st_size / 1024.0
        print(f"  - {filename}: {count} events ({size_kb:.1f} KB) -> {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
