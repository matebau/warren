"""Offline unit & Flet layout tests for receipt-reader calendar integration."""

from __future__ import annotations

import json
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest.mock import MagicMock

import flet as ft
import httpx

from calendar_sync import (
    CalendarConfig,
    CalendarError,
    CalendarStore,
    compute_free_slots,
    fetch_google_token_events,
    fetch_ics_events,
    local_tz,
    parse_ics_text,
    sync_calendar,
)
from calendar_view import create_calendar_view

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
    "BEGIN:VEVENT\r\n"
    "UID:evt-cancelled@warren\r\n"
    "STATUS:CANCELLED\r\n"
    "DTSTART:20261206T140000Z\r\n"
    "DTEND:20261206T150000Z\r\n"
    "SUMMARY:Cancelled event\r\n"
    "END:VEVENT\r\n"
    "END:VCALENDAR\r\n"
)


class TestCalendarSyncAndView(unittest.TestCase):
    def test_parse_ics_preserves_utf8_skips_cancelled_and_handles_all_day(self) -> None:
        events = parse_ics_text(SAMPLE_ICS, source="google")
        self.assertEqual(len(events), 2)
        all_day = [e for e in events if e.is_all_day]
        timed = [e for e in events if not e.is_all_day]
        self.assertEqual(len(all_day), 1)
        self.assertIn("őűáéíóöúü", all_day[0].title)
        self.assertEqual(timed[0].title, "Projekt megbeszélés, fontos")
        self.assertEqual(timed[0].location, "Budapest, Iroda 2.1")
        self.assertEqual(timed[0].duration_minutes, 120)

    def test_free_slots_ignore_all_day_and_find_main_gap(self) -> None:
        events = parse_ics_text(SAMPLE_ICS, source="google")
        slots = compute_free_slots(events, date(2026, 12, 6), min_minutes=60)
        self.assertEqual(len(slots), 2)
        self.assertEqual((slots[0].start.hour, slots[0].end.hour), (8, 9))
        self.assertEqual((slots[1].start.hour, slots[1].end.hour), (11, 22))

    def test_sync_calendar_via_ics_url_and_sqlite_round_trip(self) -> None:
        transport = httpx.MockTransport(
            lambda req: httpx.Response(200, content=SAMPLE_ICS.encode("utf-8"))
        )
        with tempfile.TemporaryDirectory() as tmp:
            store = CalendarStore(Path(tmp) / "calendar.sqlite3")
            cfg = CalendarConfig(email="user@gmail.com", ics_url="webcal://calendar.google.com/secret.ics")
            synced = sync_calendar(cfg, store, transport=transport)
            self.assertEqual(len(synced), 2)
            loaded = store.load_events()
            self.assertEqual(len(loaded), 2)
            self.assertEqual(loaded[1].title, "Projekt megbeszélés, fontos")

    def test_google_token_rest_fetch_with_mock_transport(self) -> None:
        def handler(req: httpx.Request) -> httpx.Response:
            if req.url.path.endswith("/calendarList"):
                return httpx.Response(200, json={"items": [{"id": "primary", "primary": True, "selected": True}]})
            if "/events" in req.url.path:
                return httpx.Response(200, json={
                    "items": [{
                        "id": "g1",
                        "summary": "Team Standup",
                        "start": {"dateTime": "2026-12-06T10:00:00+01:00"},
                        "end": {"dateTime": "2026-12-06T10:30:00+01:00"},
                    }]
                })
            return httpx.Response(404)

        tz = local_tz()
        events = fetch_google_token_events(
            "demo-token",
            datetime(2026, 12, 1, 0, 0, tzinfo=tz),
            datetime(2026, 12, 10, 0, 0, tzinfo=tz),
            transport=httpx.MockTransport(handler),
        )
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0].title, "Team Standup")

    def test_invalid_ics_url_raises_calendar_error(self) -> None:
        with self.assertRaises(CalendarError):
            fetch_ics_events("not-a-url")

    def test_calendar_view_builds_cleanly_with_no_expand_false_or_unbounded_flex(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = CalendarStore(Path(tmp) / "calendar.sqlite3")
            store.replace_events(parse_ics_text(SAMPLE_ICS, source="google"))
            mock_page = MagicMock(spec=ft.Page)

            async def _noop() -> None:
                return None

            view, reload_fn = create_calendar_view(
                mock_page,
                store,
                lambda: CalendarConfig(email="user@gmail.com", ics_url="https://example.com/cal.ics"),
                _noop,
            )
            reload_fn()
            self.assertIsInstance(view, ft.Column)

            # Verify zero expand=False and zero expand=True inside scrollable Columns
            def walk(ctrl: ft.Control, in_scroll: bool = False) -> None:
                self.assertIsNot(getattr(ctrl, "expand", None), False)
                if isinstance(ctrl, ft.Column):
                    now_scroll = in_scroll or (ctrl.scroll is not None)
                    for child in ctrl.controls or []:
                        if now_scroll:
                            self.assertFalse(bool(getattr(child, "expand", None)))
                        walk(child, now_scroll)
                elif isinstance(ctrl, (ft.Row, ft.ListView)):
                    for child in ctrl.controls or []:
                        walk(child, in_scroll)
                elif isinstance(getattr(ctrl, "content", None), ft.Control):
                    walk(ctrl.content, in_scroll)

            walk(view)


if __name__ == "__main__":
    unittest.main()
