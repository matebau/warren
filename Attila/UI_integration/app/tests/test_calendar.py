"""Offline calendar sync & payload tests inside Attila/UI_integration/app."""

from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import date, datetime, timezone
from pathlib import Path

import httpx

APP_ROOT = Path(__file__).resolve().parent.parent
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from calendar_sync import (
    CalendarConfig,
    CalendarError,
    CalendarStore,
    compute_free_slots,
    fetch_ics_events,
    local_tz,
    parse_device_calendar_payload,
    parse_ics_text,
    sync_calendar,
)

SAMPLE_ICS = (
    "BEGIN:VCALENDAR\r\n"
    "VERSION:2.0\r\n"
    "BEGIN:VEVENT\r\n"
    "UID:evt-1@warren\r\n"
    "DTSTART;TZID=Europe/Budapest:20261206T090000\r\n"
    "DTEND;TZID=Europe/Budapest:20261206T110000\r\n"
    "SUMMARY:Projekt megbeszélés\\, fontos\r\n"
    "LOCATION:Budapest\\, Iroda 2.1\r\n"
    "END:VEVENT\r\n"
    "BEGIN:VEVENT\r\n"
    "UID:evt-allday@warren\r\n"
    "DTSTART;VALUE=DATE:20261206\r\n"
    "DTEND;VALUE=DATE:20261207\r\n"
    "SUMMARY:Határidő őűáéíóöúü\r\n"
    "END:VEVENT\r\n"
    "END:VCALENDAR\r\n"
)


class TestCalendarIntegration(unittest.TestCase):
    def test_ics_parsing_and_free_slots(self) -> None:
        events = parse_ics_text(SAMPLE_ICS, source="google")
        self.assertEqual(len(events), 2)
        slots = compute_free_slots(events, date(2026, 12, 6), min_minutes=60)
        self.assertEqual(len(slots), 2)
        self.assertEqual((slots[0].start.hour, slots[0].end.hour), (8, 9))
        self.assertEqual((slots[1].start.hour, slots[1].end.hour), (11, 22))

    def test_sync_calendar_sqlite_round_trip(self) -> None:
        transport = httpx.MockTransport(lambda req: httpx.Response(200, content=SAMPLE_ICS.encode("utf-8")))
        with tempfile.TemporaryDirectory() as tmp:
            store = CalendarStore(Path(tmp) / "calendar.sqlite3")
            cfg = CalendarConfig(ics_url="webcal://calendar.google.com/secret.ics")
            synced = sync_calendar(cfg, store, transport=transport)
            self.assertEqual(len(synced), 2)
            self.assertEqual(len(store.load_events()), 2)

    def test_device_calendar_payload_and_errors(self) -> None:
        tz = local_tz()
        t0 = int(datetime(2026, 12, 6, 9, 0, tzinfo=tz).timestamp() * 1000)
        t1 = int(datetime(2026, 12, 6, 10, 30, tzinfo=tz).timestamp() * 1000)
        a0 = int(datetime(2026, 12, 6, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
        a1 = int(datetime(2026, 12, 7, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
        events, cals = parse_device_calendar_payload(
            {
                "status": "ok",
                "calendars": ["Neptun - Órarend"],
                "events": [
                    {"id": "1", "title": "Fizika", "start_ms": t0, "end_ms": t1, "is_all_day": False, "calendar_name": "Neptun - Órarend"},
                    {"id": "2", "title": "Határidő", "start_ms": a0, "end_ms": a1, "is_all_day": True, "calendar_name": "Gmail"},
                ],
            },
            tz=tz,
        )
        self.assertEqual(cals, ["Neptun - Órarend"])
        self.assertEqual(len(events), 2)
        self.assertEqual([e for e in events if not e.is_all_day][0].source, "neptun")
        self.assertEqual([e for e in events if e.is_all_day][0].start.date(), date(2026, 12, 6))

        with self.assertRaises(CalendarError):
            parse_device_calendar_payload({"status": "denied"})
        with self.assertRaises(CalendarError):
            fetch_ics_events("bad-url")


if __name__ == "__main__":
    unittest.main()
