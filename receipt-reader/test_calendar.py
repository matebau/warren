"""Offline unit & Flet layout tests for receipt-reader calendar integration."""

from __future__ import annotations

import sys
import tempfile
import tomllib
import unittest
from datetime import date, datetime, timezone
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
    parse_device_calendar_payload,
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

    def test_parse_device_calendar_payload_timed_all_day_and_neptun(self) -> None:
        tz = local_tz()
        timed_start = int(datetime(2026, 12, 6, 9, 0, tzinfo=tz).timestamp() * 1000)
        timed_end = int(datetime(2026, 12, 6, 10, 30, tzinfo=tz).timestamp() * 1000)
        all_day_start = int(datetime(2026, 12, 6, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)
        all_day_end = int(datetime(2026, 12, 7, 0, 0, tzinfo=timezone.utc).timestamp() * 1000)

        payload = {
            "status": "ok",
            "timezone": "Europe/Budapest",
            "calendars": ["attila@gmail.com", "Neptun - Órarend"],
            "events": [
                {
                    "id": "android:1:timed",
                    "title": "Kvantummechanika előadás",
                    "start_ms": timed_start,
                    "end_ms": timed_end,
                    "is_all_day": False,
                    "location": "F29",
                    "calendar_name": "Neptun - Órarend",
                },
                {
                    "id": "android:2:allday",
                    "title": "Projekt határidő",
                    "start_ms": all_day_start,
                    "end_ms": all_day_end,
                    "is_all_day": True,
                    "location": "",
                    "calendar_name": "attila@gmail.com",
                },
            ],
        }

        events, calendars = parse_device_calendar_payload(payload, tz=tz)
        self.assertEqual(calendars, ["attila@gmail.com", "Neptun - Órarend"])
        self.assertEqual(len(events), 2)

        all_day = [e for e in events if e.is_all_day][0]
        timed = [e for e in events if not e.is_all_day][0]

        self.assertEqual(all_day.start.date(), date(2026, 12, 6))
        self.assertEqual(all_day.end.date(), date(2026, 12, 7))
        self.assertEqual(all_day.source, "phone")

        self.assertEqual(timed.title, "Kvantummechanika előadás")
        self.assertEqual(timed.location, "F29")
        self.assertEqual(timed.duration_minutes, 90)
        self.assertEqual(timed.source, "neptun")

    def test_parse_device_calendar_payload_error_states(self) -> None:
        with self.assertRaises(CalendarError):
            parse_device_calendar_payload({"status": "denied"})
        with self.assertRaises(CalendarError):
            parse_device_calendar_payload({"status": "unavailable"})
        with self.assertRaisesRegex(CalendarError, "boom"):
            parse_device_calendar_payload({"status": "error", "message": "boom"})

    def test_device_calendar_extension_control_imports_as_flet_service(self) -> None:
        ext_src = str(Path(__file__).resolve().parent / "extensions" / "warren_device_calendar" / "src")
        added = ext_src not in sys.path
        if added:
            sys.path.insert(0, ext_src)
        try:
            from warren_device_calendar import DeviceCalendar

            self.assertTrue(issubclass(DeviceCalendar, ft.Service))
            svc = DeviceCalendar()
            self.assertIsInstance(svc, ft.Service)
        finally:
            if added:
                sys.path.remove(ext_src)

    def test_pyproject_toml_valid_and_declares_device_calendar(self) -> None:
        root = Path(__file__).resolve().parent
        app_cfg = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
        ext_cfg = tomllib.loads(
            (root / "extensions" / "warren_device_calendar" / "pyproject.toml").read_text(encoding="utf-8")
        )
        self.assertIn("warren-device-calendar", app_cfg["project"]["dependencies"])
        dev_pkg_rel = app_cfg["tool"]["flet"]["dev_packages"]["warren-device-calendar"]
        self.assertTrue((root / dev_pkg_rel / "pyproject.toml").is_file())
        self.assertTrue(app_cfg["tool"]["flet"]["android"]["permission"]["android.permission.READ_CALENDAR"])
        self.assertEqual(ext_cfg["project"]["name"], "warren-device-calendar")

    def test_calendar_view_builds_cleanly_populated_and_empty_android(self) -> None:
        def _collect_texts_and_check_layout(ctrl: ft.Control, in_scroll: bool = False) -> list[str]:
            texts: list[str] = []
            self.assertIsNot(getattr(ctrl, "expand", None), False)
            if isinstance(ctrl, ft.Text) and isinstance(ctrl.value, str):
                texts.append(ctrl.value)
            if isinstance(getattr(ctrl, "content", None), str):
                texts.append(ctrl.content)
            if isinstance(ctrl, ft.Column):
                now_scroll = in_scroll or (ctrl.scroll is not None)
                for child in ctrl.controls or []:
                    if now_scroll:
                        self.assertFalse(bool(getattr(child, "expand", None)))
                    texts.extend(_collect_texts_and_check_layout(child, now_scroll))
            elif isinstance(ctrl, (ft.Row, ft.ListView)):
                for child in ctrl.controls or []:
                    texts.extend(_collect_texts_and_check_layout(child, in_scroll))
            elif isinstance(getattr(ctrl, "content", None), ft.Control):
                texts.extend(_collect_texts_and_check_layout(ctrl.content, in_scroll))
            return texts

        async def _noop() -> None:
            return None

        with tempfile.TemporaryDirectory() as tmp:
            store = CalendarStore(Path(tmp) / "calendar.sqlite3")
            mock_page = MagicMock(spec=ft.Page)

            # 1) Empty state on Android shows 1-tap Connect Phone Calendar button
            cfg = CalendarConfig()
            view, reload_fn = create_calendar_view(
                mock_page,
                store,
                lambda: cfg,
                _noop,
                _noop,
                _noop,
                is_android=True,
            )
            reload_fn()
            self.assertIsInstance(view, ft.Column)
            empty_texts = _collect_texts_and_check_layout(view)
            self.assertIn("Connect Phone Calendar", empty_texts)

            # 2) Populated state after phone sync renders cleanly with zero layout violations
            cfg = CalendarConfig(use_device_calendar=True)
            store.replace_events(parse_ics_text(SAMPLE_ICS, source="phone"))
            reload_fn("Synced 2 events")
            populated_texts = _collect_texts_and_check_layout(view)
            self.assertIn("Projekt megbeszélés, fontos", populated_texts)


if __name__ == "__main__":
    unittest.main()
