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

    def test_ios_payload_timed_all_day_dst_and_account_filter(self) -> None:
        from zoneinfo import ZoneInfo

        tz = ZoneInfo("Europe/Budapest")

        def utc_ms(*args: int) -> int:
            return int(datetime(*args, tzinfo=timezone.utc).timestamp() * 1000)

        # Timed event: 18:00-19:30 Budapest time (CET, UTC+1)
        t0 = int(datetime(2026, 3, 27, 18, 0, tzinfo=tz).timestamp() * 1000)
        t1 = int(datetime(2026, 3, 27, 19, 30, tzinfo=tz).timestamp() * 1000)
        payload = {
            "status": "ok",
            "timezone": "Europe/Budapest",
            "filtered_email": "",
            "calendars": ["Home", "Work"],
            "events": [
                {
                    "id": "ios:ABC-1:%d" % t0,
                    "title": "Vacsora",
                    "start_ms": t0,
                    "end_ms": t1,
                    "is_all_day": False,
                    "location": "Budapest",
                    "calendar_name": "Home",
                    "account_name": "iCloud",
                },
                # All-day Sat 28 Mar - Mon 30 Mar 2026 (DST starts Sun 29 Mar), end exclusive.
                {
                    "id": "ios:ABC-2:%d" % utc_ms(2026, 3, 28),
                    "title": "Kirandulas",
                    "start_ms": utc_ms(2026, 3, 28),
                    "end_ms": utc_ms(2026, 3, 31),
                    "is_all_day": True,
                    "location": "",
                    "calendar_name": "Work",
                    "account_name": "Attila@Gmail.com",
                },
            ],
        }
        events, cals = parse_device_calendar_payload(payload, tz=tz)
        self.assertEqual(cals, ["Home", "Work"])
        self.assertEqual(len(events), 2)
        timed = [e for e in events if not e.is_all_day][0]
        self.assertEqual((timed.start.hour, timed.start.minute), (18, 0))
        self.assertEqual((timed.end.hour, timed.end.minute), (19, 30))
        self.assertTrue(timed.id.startswith("ios:"))
        allday = [e for e in events if e.is_all_day][0]
        self.assertEqual(allday.start.date(), date(2026, 3, 28))
        self.assertEqual(allday.end.date(), date(2026, 3, 31))
        self.assertEqual((allday.start.hour, allday.end.hour), (0, 0))
        self.assertTrue(allday.id.startswith("ios:"))

        # Account filter (case-insensitive) keeps only the matching source.
        filtered, _ = parse_device_calendar_payload(payload, account_email="attila@gmail.com", tz=tz)
        self.assertEqual([e.title for e in filtered], ["Kirandulas"])
        none_matched, _ = parse_device_calendar_payload(payload, account_email="nobody@example.com", tz=tz)
        self.assertEqual(none_matched, [])

        # Unavailable wording is platform-neutral.
        with self.assertRaises(CalendarError) as ctx:
            parse_device_calendar_payload({"status": "unavailable"})
        self.assertNotIn("Android", str(ctx.exception))

    def test_device_calendar_payload_filters_by_account_email_case_insensitively(self) -> None:
        tz = local_tz()
        t0 = int(datetime(2026, 12, 6, 9, 0, tzinfo=tz).timestamp() * 1000)
        t1 = int(datetime(2026, 12, 6, 10, 0, tzinfo=tz).timestamp() * 1000)
        payload = {
            "status": "ok",
            "calendars": ["attila@gmail.com", "work@company.hu"],
            "events": [
                {
                    "id": "1",
                    "title": "Personal event",
                    "start_ms": t0,
                    "end_ms": t1,
                    "is_all_day": False,
                    "calendar_name": "Primary",
                    "account_name": "attila@gmail.com",
                },
                {
                    "id": "2",
                    "title": "Work standup",
                    "start_ms": t0,
                    "end_ms": t1,
                    "is_all_day": False,
                    "calendar_name": "attila@gmail.com",
                    "account_name": "work@company.hu",
                },
                {
                    "id": "3",
                    "title": "Unidentified calendar",
                    "start_ms": t0,
                    "end_ms": t1,
                },
            ],
        }
        # 1) Unfiltered returns all visible calendars
        all_events, _ = parse_device_calendar_payload(payload, tz=tz)
        self.assertEqual(len(all_events), 3)

        # 2) Email-filtered returns only matching account (case-insensitive)
        only_attila, _ = parse_device_calendar_payload(payload, account_email="ATTILA@GMAIL.COM", tz=tz)
        self.assertEqual([e.title for e in only_attila], ["Personal event"])

        # 3) Non-matching email returns empty list
        none_matched, _ = parse_device_calendar_payload(payload, account_email="other@example.com", tz=tz)
        self.assertEqual(none_matched, [])

        # 4) CalendarConfig mode_label reflects email filter
        self.assertEqual(
            CalendarConfig(use_device_calendar=True, email="attila@gmail.com").mode_label,
            "Phone calendar (attila@gmail.com)",
        )
        self.assertEqual(CalendarConfig(use_device_calendar=True).mode_label, "Phone calendar")


if __name__ == "__main__":
    unittest.main()
