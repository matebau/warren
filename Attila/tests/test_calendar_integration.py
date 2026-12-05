"""Offline unit, contract, and smoke tests for Warren calendar integration (v002).

Covers ``Attila/shared/``, ``Attila/calendar_integration/checkpoint/`` (v002
pre-promotion candidate), and ``Attila/calendar_integration/mock_data/`` using
Python's stdlib ``unittest`` (also auto-discovered by ``pytest``). Runs 100%
offline with zero Google credentials and zero network calls.
"""

from __future__ import annotations

import dataclasses
import json
import re
import sys
import tempfile
import unittest
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from unittest import mock

# Ensure the repository root is importable regardless of current working directory.
_TESTS_DIR = Path(__file__).resolve().parent
_ATTILA_DIR = _TESTS_DIR.parent
_REPO_ROOT = _ATTILA_DIR.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

# Temporarily target v002 in checkpoint/ for pre-promotion validation.
from Attila.calendar_integration import (
    CalendarRepository,
    CalendarService,
    GoogleCalendarProvider,
    MockCalendarProvider,
    build_week_summaries,
    classify_category,
    classify_source,
    compute_free_slots,
    day_bounds,
    deduplicate_events,
    detect_stress_periods,
    ensure_budapest_dt,
    generate_html_preview,
    get_budapest_tz,
    merge_busy_intervals,
    parse_google_event,
    parse_google_events_payload,
    parse_iso_datetime,
    render_terminal_report,
)
from Attila.calendar_integration.mock_provider import DEFAULT_MOCK_DATA_DIR
from Attila.calendar_integration.mock_data.export_ics import (
    escape_ics_text,
    export_mock_ics_files,
    fold_ics_line,
)
from Attila.calendar_integration.mock_data.generate_mock_data import (
    NEPTUN_CAL_ID,
    NUM_DAYS,
    PRIMARY_CAL_ID,
    START_DATE,
    generate_mock_files,
)
from Attila.shared import (
    CalendarEvent,
    CalendarProvider,
    DailyHealthMetrics,
    DealRecommendation,
    DealsProvider,
    EventsProvider,
    FreeSlot,
    HealthProvider,
    PublicEvent,
    ReceiptProvider,
    SpendingEntry,
    StressPeriod,
    WorkDaySummary,
)

MOCK_WEEK_START = date(2026, 12, 1)
MOCK_WEEK_DAYS = 7

SIXTY_DAY_START = date(2026, 11, 1)
SIXTY_DAY_END = date(2026, 12, 30)
SIXTY_DAY_COUNT = 60

_BLOCKED_GOOGLE_MODULES = {
    "google_auth_httplib2": None,
    "httplib2": None,
    "google.auth.transport.requests": None,
    "google.oauth2.credentials": None,
    "google_auth_oauthlib.flow": None,
    "googleapiclient.discovery": None,
}

_EXTERNAL_URL_PATTERN = re.compile(
    r"""(?:https?://|//(?:cdn|fonts|unpkg|jsdelivr|cdnjs))""",
    re.IGNORECASE,
)


def _budapest_dt(year: int, month: int, day: int, hour: int, minute: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=get_budapest_tz())


def _make_event(
    event_id: str,
    title: str,
    day: date,
    start_hm: tuple[int, int],
    end_hm: tuple[int, int],
    *,
    is_all_day: bool = False,
    source: str = "google",
    calendar_name: str = "Primary",
    category: str = "work",
    location: str = "",
) -> CalendarEvent:
    tz = get_budapest_tz()
    if is_all_day:
        start_dt = datetime.combine(day, time(0, 0), tzinfo=tz)
        end_dt = datetime.combine(day + timedelta(days=1), time(0, 0), tzinfo=tz)
    else:
        start_dt = datetime.combine(day, time(*start_hm), tzinfo=tz)
        end_dt = datetime.combine(day, time(*end_hm), tzinfo=tz)
    return CalendarEvent(
        id=event_id,
        title=title,
        start=start_dt,
        end=end_dt,
        is_all_day=is_all_day,
        source=source,  # type: ignore[arg-type]
        calendar_name=calendar_name,
        category=category,  # type: ignore[arg-type]
        location=location,
    )


def _load_sixty_day_events() -> list[CalendarEvent]:
    provider = MockCalendarProvider(mock_data_dir=DEFAULT_MOCK_DATA_DIR)
    tz = get_budapest_tz()
    start_dt, _ = day_bounds(SIXTY_DAY_START, 0, 24, tz)
    _, end_dt = day_bounds(SIXTY_DAY_END, 0, 24, tz)
    return provider.fetch_events(start_dt, end_dt)


class TestSharedContracts(unittest.TestCase):
    """Verify Attila/shared models and @runtime_checkable provider protocols."""

    def test_providers_satisfy_runtime_checkable_calendar_provider(self) -> None:
        mock_provider = MockCalendarProvider()
        google_provider = GoogleCalendarProvider()

        self.assertIsInstance(mock_provider, CalendarProvider)
        self.assertIsInstance(google_provider, CalendarProvider)
        self.assertTrue(callable(mock_provider.list_calendars))
        self.assertTrue(callable(mock_provider.fetch_events))
        self.assertTrue(callable(google_provider.list_calendars))
        self.assertTrue(callable(google_provider.fetch_events))

    def test_calendar_event_fields_and_duration_property(self) -> None:
        field_names = [f.name for f in dataclasses.fields(CalendarEvent)]
        self.assertEqual(
            field_names,
            [
                "id",
                "title",
                "start",
                "end",
                "is_all_day",
                "source",
                "calendar_name",
                "category",
                "location",
            ],
        )

        ev = _make_event(
            "e1",
            "Kvantummechanika",
            date(2026, 12, 1),
            (8, 15),
            (10, 0),
            source="neptun",
            category="class",
            location="0.83",
        )
        self.assertIsInstance(ev.id, str)
        self.assertIsInstance(ev.title, str)
        self.assertIsInstance(ev.start, datetime)
        self.assertIsInstance(ev.end, datetime)
        self.assertIsInstance(ev.is_all_day, bool)
        self.assertEqual(ev.duration_minutes, 105)
        self.assertEqual(ev.location, "0.83")

        # Default location should be empty string and negative delta clamps to 0.
        reversed_ev = CalendarEvent(
            id="e2",
            title="Zero",
            start=_budapest_dt(2026, 12, 1, 10, 0),
            end=_budapest_dt(2026, 12, 1, 9, 0),
            is_all_day=False,
            source="mock",
            calendar_name="Test",
            category="other",
        )
        self.assertEqual(reversed_ev.location, "")
        self.assertEqual(reversed_ev.duration_minutes, 0)

    def test_free_slot_and_work_day_summary_fields_and_properties(self) -> None:
        free_fields = [f.name for f in dataclasses.fields(FreeSlot)]
        self.assertEqual(free_fields, ["date", "start", "end", "duration_minutes"])

        summary_fields = [f.name for f in dataclasses.fields(WorkDaySummary)]
        self.assertEqual(
            summary_fields,
            [
                "date",
                "total_busy_minutes",
                "work_or_class_minutes",
                "is_long_workday",
                "events",
                "free_slots",
                "nudge_hint",
                "stress_score",
                "stress_level",
                "consecutive_heavy_days",
                "upcoming_exams_3d",
                "phase_hint",
            ],
        )

        slot_a = FreeSlot(
            date=date(2026, 12, 1),
            start=_budapest_dt(2026, 12, 1, 13, 15),
            end=_budapest_dt(2026, 12, 1, 14, 0),
            duration_minutes=45,
        )
        slot_b = FreeSlot(
            date=date(2026, 12, 1),
            start=_budapest_dt(2026, 12, 1, 19, 0),
            end=_budapest_dt(2026, 12, 1, 22, 0),
            duration_minutes=180,
        )
        summary = WorkDaySummary(
            date=date(2026, 12, 1),
            total_busy_minutes=585,
            work_or_class_minutes=510,
            is_long_workday=True,
            events=[],
            free_slots=[slot_a, slot_b],
            nudge_hint="Test nudge",
        )
        self.assertEqual(summary.total_busy_hours, 9.75)
        self.assertEqual(summary.work_or_class_hours, 8.5)
        self.assertEqual(summary.total_free_minutes, 225)
        self.assertEqual(summary.stress_score, 0)
        self.assertEqual(summary.stress_level, "low")

        # Verify StressPeriod contract and inclusive duration_days property
        sp = StressPeriod(
            start_date=date(2026, 11, 24),
            end_date=date(2026, 11, 27),
            peak_stress_score=66,
            avg_stress_score=62.8,
            stress_level="high",
            exam_count=2,
            summary_note="ZH crunch test",
        )
        self.assertEqual(sp.duration_days, 4)

    def test_placeholder_contracts_are_importable_and_well_typed(self) -> None:
        self.assertTrue(dataclasses.is_dataclass(SpendingEntry))
        self.assertTrue(dataclasses.is_dataclass(DailyHealthMetrics))
        self.assertTrue(dataclasses.is_dataclass(DealRecommendation))
        self.assertTrue(dataclasses.is_dataclass(PublicEvent))
        self.assertTrue(dataclasses.is_dataclass(StressPeriod))
        for proto in (ReceiptProvider, HealthProvider, DealsProvider, EventsProvider):
            self.assertTrue(getattr(proto, "_is_runtime_protocol", False))


class TestParserAndMockData(unittest.TestCase):
    """Verify Google/Neptun parsing, Hungarian UTF-8 preservation, and classification."""

    def setUp(self) -> None:
        self.provider = MockCalendarProvider(mock_data_dir=DEFAULT_MOCK_DATA_DIR)
        tz = get_budapest_tz()
        self.range_start, _ = day_bounds(MOCK_WEEK_START, 0, 24, tz)
        _, self.range_end = day_bounds(
            MOCK_WEEK_START + timedelta(days=MOCK_WEEK_DAYS - 1), 0, 24, tz
        )

    def test_mock_calendars_and_sources_loaded(self) -> None:
        calendars = self.provider.list_calendars()
        cal_ids = {cal["id"] for cal in calendars}
        self.assertIn("primary", cal_ids)
        self.assertIn("neptun_orarend@group.calendar.google.com", cal_ids)

        # Dec 1..7 window in the 60-day dataset: 16 Google + 8 Neptun = 24 raw events
        events = self.provider.fetch_events(self.range_start, self.range_end)
        self.assertEqual(len(events), 24)

        google_events = [ev for ev in events if ev.source == "google"]
        neptun_events = [ev for ev in events if ev.source == "neptun"]
        self.assertEqual(len(google_events), 16)
        self.assertEqual(len(neptun_events), 8)

        # Single-calendar filtering also works cleanly.
        only_neptun = self.provider.fetch_events(
            self.range_start,
            self.range_end,
            calendar_ids=["neptun_orarend@group.calendar.google.com"],
        )
        self.assertEqual(len(only_neptun), 8)
        self.assertTrue(all(ev.source == "neptun" for ev in only_neptun))

    def test_hungarian_utf8_characters_preserved(self) -> None:
        events = self.provider.fetch_events(self.range_start, self.range_end)
        combined_mock_text = " ".join(
            f"{ev.title} {ev.location} {ev.calendar_name}" for ev in events
        )
        # Verify authentic Hungarian diacritics in mock fixtures are not mangled.
        for expected_char in ("á", "é", "í", "ó", "ö", "ő"):
            self.assertIn(expected_char, combined_mock_text)
        self.assertIn("Ösztöndíj beadási határidő", combined_mock_text)
        self.assertIn("Kvantummechanika előadás", combined_mock_text)
        self.assertIn("Számítógépes fizika gyakorlat", combined_mock_text)

        # Verify ALL nine Hungarian accented vowels (lower & upper) round-trip via parser.
        all_hu_vowels = "áéíóöőúüű ÁÉÍÓÖŐÚÜŰ"
        raw_item = {
            "id": "hu_utf8_full",
            "status": "confirmed",
            "summary": f"Árvíztűrő tükörfúrógép - {all_hu_vowels}",
            "description": "Öt szép szűzlány őrült írót nyúz",
            "location": "Budapest, Űrhajós út 12. (Földszint)",
            "start": {"dateTime": "2026-12-04T10:00:00+01:00"},
            "end": {"dateTime": "2026-12-04T11:00:00+01:00"},
        }
        parsed = parse_google_event(raw_item, calendar_id="primary", calendar_name="Saját")
        self.assertIsNotNone(parsed)
        assert parsed is not None
        for ch in ("á", "é", "í", "ó", "ö", "ő", "ú", "ü", "ű"):
            self.assertIn(ch, parsed.title)
        self.assertIn("Űrhajós út", parsed.location)

    def test_event_category_classification_on_mock_data_and_edge_cases(self) -> None:
        events = self.provider.fetch_events(self.range_start, self.range_end)
        categories_present = {ev.category for ev in events}
        self.assertTrue({"exam", "class", "work", "personal"}.issubset(categories_present))

        by_id = {ev.id: ev for ev in events}
        self.assertEqual(by_id["neptun_20261203_ed_zh_01"].category, "exam")
        self.assertEqual(by_id["gcal_20261203_exam_dup"].category, "exam")
        self.assertEqual(by_id["neptun_20261201_qm_01"].category, "class")
        self.assertEqual(by_id["gcal_20261201_work_01"].category, "work")
        self.assertEqual(by_id["gcal_20261202_run_03"].category, "personal")
        self.assertEqual(by_id["gcal_20261202_allday_01"].category, "personal")

        # Direct helper checks
        self.assertEqual(classify_source("primary", "Personal"), "google")
        self.assertEqual(
            classify_source("neptun_orarend@group.calendar.google.com", "Órarend"),
            "neptun",
        )
        self.assertEqual(classify_category("Analízis zárthelyi", source="neptun"), "exam")
        self.assertEqual(classify_category("Ismeretlen Neptun tárgy", source="neptun"), "class")
        self.assertEqual(classify_category("Random item", source="google"), "other")

    def test_parser_skips_cancelled_and_invalid_and_normalizes_utc(self) -> None:
        payload = {
            "summary": "Primary",
            "items": [
                {
                    "id": "cancelled_1",
                    "status": "cancelled",
                    "summary": "Should be skipped",
                    "start": {"dateTime": "2026-12-01T10:00:00+01:00"},
                    "end": {"dateTime": "2026-12-01T11:00:00+01:00"},
                },
                {
                    "id": "invalid_bounds",
                    "status": "confirmed",
                    "summary": "End before start",
                    "start": {"dateTime": "2026-12-01T12:00:00+01:00"},
                    "end": {"dateTime": "2026-12-01T11:00:00+01:00"},
                },
                {
                    "status": "confirmed",
                    "summary": "UTC Meeting",
                    "start": {"dateTime": "2026-12-01T09:00:00Z"},
                    "end": {"dateTime": "2026-12-01T10:30:00Z"},
                },
            ],
        }
        parsed = parse_google_events_payload(payload)
        self.assertEqual(len(parsed), 1)
        ev = parsed[0]
        self.assertTrue(ev.id.startswith("evt_"))
        self.assertEqual(ev.category, "work")
        # 09:00 UTC in December (CET = UTC+1) -> 10:00 Budapest local
        self.assertEqual(ev.start.hour, 10)
        self.assertEqual(ev.end.hour, 11)
        self.assertEqual(ev.end.minute, 30)
        self.assertEqual(ev.start.utcoffset(), timedelta(hours=1))

        # parse_iso_datetime date-only handling
        d_dt = parse_iso_datetime("2026-12-02")
        self.assertEqual(d_dt.hour, 0)
        self.assertIsNotNone(d_dt.tzinfo)


class TestDeduplication(unittest.TestCase):
    """Verify cross-calendar deduplication prefers richer Neptun entries."""

    def test_cross_calendar_duplicate_elektrodinamika_zh_prefers_neptun(self) -> None:
        provider = MockCalendarProvider(mock_data_dir=DEFAULT_MOCK_DATA_DIR)
        tz = get_budapest_tz()
        start, _ = day_bounds(date(2026, 12, 3), 0, 24, tz)
        _, end = day_bounds(date(2026, 12, 3), 0, 24, tz)

        raw_events = provider.fetch_events(start, end)
        zh_raw = [ev for ev in raw_events if "elektrodinamika zh" in ev.title.lower()]
        self.assertEqual(len(zh_raw), 2)
        self.assertEqual({ev.source for ev in zh_raw}, {"google", "neptun"})

        # Test both input orders (Google-first and Neptun-first)
        for ordered in (zh_raw, list(reversed(zh_raw))):
            deduped = deduplicate_events(ordered)
            self.assertEqual(len(deduped), 1)
            winner = deduped[0]
            self.assertEqual(winner.source, "neptun")
            self.assertEqual(winner.id, "neptun_20261203_ed_zh_01")
            self.assertIn("Ortvay terem", winner.location)
            self.assertEqual(winner.category, "exam")

    def test_deduplication_preserves_distinct_events(self) -> None:
        day = date(2026, 12, 3)
        ev1 = _make_event("a", "Elektrodinamika ZH", day, (8, 30), (10, 30), source="neptun")
        ev2 = _make_event("b", "Elektrodinamika ZH", day, (14, 0), (16, 0), source="google")
        ev3 = _make_event(
            "c", "Elektrodinamika ZH", day, (0, 0), (0, 0), is_all_day=True, source="google"
        )
        deduped = deduplicate_events([ev1, ev2, ev3])
        self.assertEqual(len(deduped), 3)


class TestIntervalUnionAndFreeSlots(unittest.TestCase):
    """Verify interval merging, all-day handling, free-slot complement, and long days."""

    def setUp(self) -> None:
        provider = MockCalendarProvider(mock_data_dir=DEFAULT_MOCK_DATA_DIR)
        tz = get_budapest_tz()
        start, _ = day_bounds(MOCK_WEEK_START, 0, 24, tz)
        _, end = day_bounds(
            MOCK_WEEK_START + timedelta(days=MOCK_WEEK_DAYS - 1), 0, 24, tz
        )
        self.mock_events = provider.fetch_events(start, end)
        self.summaries = build_week_summaries(
            self.mock_events, start_date=MOCK_WEEK_START, days=MOCK_WEEK_DAYS
        )
        self.by_date = {s.date: s for s in self.summaries}

    def test_overlapping_events_merge_cleanly_without_double_counting(self) -> None:
        tue = date(2026, 12, 1)
        merged = merge_busy_intervals(self.mock_events, tue)
        # Expected merged blocks: 08:15-10:00, 10:15-13:15, and 14:00-19:00 (union of 14:00-18:30 & 17:30-19:00)
        self.assertEqual(len(merged), 3)
        self.assertEqual((merged[2][0].hour, merged[2][0].minute), (14, 0))
        self.assertEqual((merged[2][1].hour, merged[2][1].minute), (19, 0))

        tue_summary = self.by_date[tue]
        # 105m + 180m + 300m = 585m (NOT 645m with double-counted 60m overlap)
        self.assertEqual(tue_summary.total_busy_minutes, 585)
        self.assertEqual(tue_summary.work_or_class_minutes, 585)
        self.assertTrue(tue_summary.is_long_workday)

        # Free slots >= 30m: 13:15-14:00 (45m) and 19:00-22:00 (180m)
        slot_pairs = [
            ((s.start.hour, s.start.minute), (s.end.hour, s.end.minute), s.duration_minutes)
            for s in tue_summary.free_slots
        ]
        self.assertEqual(
            slot_pairs,
            [
                ((13, 15), (14, 0), 45),
                ((19, 0), (22, 0), 180),
            ],
        )

    def test_all_day_event_does_not_block_waking_hours(self) -> None:
        wed = date(2026, 12, 2)
        wed_summary = self.by_date[wed]

        all_day_events = [ev for ev in wed_summary.events if ev.is_all_day]
        self.assertEqual(len(all_day_events), 1)
        self.assertIn("Ösztöndíj", all_day_events[0].title)

        # Only timed events count: 10:00-12:00 (120m) + 13:30-16:00 (150m) + 18:00-19:00 (60m) = 330m
        self.assertEqual(wed_summary.total_busy_minutes, 330)
        self.assertEqual(wed_summary.work_or_class_minutes, 270)
        self.assertEqual(wed_summary.total_free_minutes, 510)
        self.assertFalse(wed_summary.is_long_workday)
        self.assertEqual(len(wed_summary.free_slots), 4)

    def test_minimum_slot_duration_filtering(self) -> None:
        day = date(2026, 12, 10)
        events = [
            _make_event("m1", "Morning", day, (8, 0), (10, 0)),
            # 20-minute gap: 10:00-10:20
            _make_event("m2", "Midday", day, (10, 20), (12, 0)),
            # 45-minute gap: 12:00-12:45
            _make_event("m3", "Afternoon", day, (12, 45), (21, 45)),
            # 15-minute trailing gap: 21:45-22:00
        ]

        slots_30 = compute_free_slots(events, day, min_slot_minutes=30)
        self.assertEqual([s.duration_minutes for s in slots_30], [45])

        slots_20 = compute_free_slots(events, day, min_slot_minutes=20)
        self.assertEqual([s.duration_minutes for s in slots_20], [20, 45])

        slots_15 = compute_free_slots(events, day, min_slot_minutes=15)
        self.assertEqual([s.duration_minutes for s in slots_15], [20, 45, 15])

        slots_60 = compute_free_slots(events, day, min_slot_minutes=60)
        self.assertEqual(slots_60, [])

    def test_empty_day_returns_single_full_waking_free_slot(self) -> None:
        empty_day = date(2026, 12, 12)
        slots = compute_free_slots([], empty_day, waking_start_hour=8, waking_end_hour=22)
        self.assertEqual(len(slots), 1)
        slot = slots[0]
        self.assertEqual(slot.date, empty_day)
        self.assertEqual((slot.start.hour, slot.start.minute), (8, 0))
        self.assertEqual((slot.end.hour, slot.end.minute), (22, 0))
        self.assertEqual(slot.duration_minutes, 840)

        summaries = build_week_summaries([], start_date=empty_day, days=1)
        self.assertEqual(summaries[0].total_busy_minutes, 0)
        self.assertFalse(summaries[0].is_long_workday)
        self.assertEqual(summaries[0].total_free_minutes, 840)
        self.assertTrue(bool(summaries[0].nudge_hint.strip()))

    def test_long_day_detection_threshold_and_nudge_hints(self) -> None:
        # Exact boundary: 479m -> False, 480m -> True
        day_479 = date(2026, 12, 14)
        day_480 = date(2026, 12, 15)
        ev_479 = _make_event("b1", "Shift 7h59m", day_479, (9, 0), (16, 59), category="work")
        ev_480 = _make_event("b2", "Shift 8h00m", day_480, (9, 0), (17, 0), category="work")

        s_479 = build_week_summaries([ev_479], start_date=day_479, days=1)[0]
        s_480 = build_week_summaries([ev_480], start_date=day_480, days=1)[0]

        self.assertEqual(s_479.total_busy_minutes, 479)
        self.assertFalse(s_479.is_long_workday)
        self.assertEqual(s_480.total_busy_minutes, 480)
        self.assertTrue(s_480.is_long_workday)
        self.assertTrue(bool(s_480.nudge_hint.strip()))

        # Dec 1..7 flags Dec 1, Dec 3, Dec 6 (exam-period kick-off), and Dec 7 as long days.
        long_dates = [s.date for s in self.summaries if s.is_long_workday]
        self.assertEqual(
            long_dates,
            [
                date(2026, 12, 1),
                date(2026, 12, 3),
                date(2026, 12, 6),
                date(2026, 12, 7),
            ],
        )
        for s in self.summaries:
            self.assertTrue(bool(s.nudge_hint.strip()), f"Missing nudge_hint for {s.date}")


class TestSQLiteRepository(unittest.TestCase):
    """Verify CalendarRepository idempotent upserts, range queries, types, and cleanup."""

    def test_idempotent_upsert_range_queries_all_day_tz_and_clear(self) -> None:
        provider = MockCalendarProvider(mock_data_dir=DEFAULT_MOCK_DATA_DIR)
        tz = get_budapest_tz()
        week_start, _ = day_bounds(MOCK_WEEK_START, 0, 24, tz)
        _, week_end = day_bounds(
            MOCK_WEEK_START + timedelta(days=MOCK_WEEK_DAYS - 1), 0, 24, tz
        )
        events = provider.fetch_events(week_start, week_end)

        with CalendarRepository(":memory:") as repo:
            first_count = repo.upsert_events(events)
            second_count = repo.upsert_events(events)
            self.assertEqual(first_count, len(events))
            self.assertEqual(second_count, len(events))

            # Double upsert must not duplicate rows
            all_stored = repo.get_all_events()
            self.assertEqual(len(all_stored), len(events))

            # Updating an existing ID overwrites in-place without increasing row count
            updated = dataclasses.replace(events[0], title="Frissített esemény cím")
            repo.upsert_events([updated])
            after_update = repo.get_all_events()
            self.assertEqual(len(after_update), len(events))
            updated_row = next(ev for ev in after_update if ev.id == updated.id)
            self.assertEqual(updated_row.title, "Frissített esemény cím")

            # Preserve is_all_day and timezone-aware datetimes (Dec 2 & Dec 6 all-day reminders)
            all_day_ids = {ev.id for ev in after_update if ev.is_all_day}
            self.assertEqual(
                all_day_ids,
                {"gcal_20261202_allday_01", "gcal_20261206_allday_01"},
            )
            for ev in after_update:
                self.assertIsNotNone(ev.start.tzinfo)
                self.assertIsNotNone(ev.end.tzinfo)
                self.assertEqual(ev.start.utcoffset(), timedelta(hours=1))

            # Accurate date-range query for a single day (2026-12-02)
            d2_start, d2_end = day_bounds(date(2026, 12, 2), 0, 24, tz)
            day2_all = repo.get_events_in_range(d2_start, d2_end)
            self.assertEqual(len(day2_all), 4)
            day2_neptun = repo.get_events_in_range(d2_start, d2_end, source="neptun")
            self.assertEqual(len(day2_neptun), 1)
            self.assertEqual(day2_neptun[0].source, "neptun")

            # Querying a range outside stored dates returns empty list
            far_start, far_end = day_bounds(date(2027, 1, 15), 0, 24, tz)
            self.assertEqual(repo.get_events_in_range(far_start, far_end), [])

            # UTC-aware event upserted and queried cleanly
            utc_ev = CalendarEvent(
                id="utc_roundtrip",
                title="UTC Sync Check",
                start=datetime(2026, 12, 10, 12, 0, tzinfo=timezone.utc),
                end=datetime(2026, 12, 10, 13, 0, tzinfo=timezone.utc),
                is_all_day=False,
                source="google",
                calendar_name="Primary",
                category="other",
            )
            repo.upsert_events([utc_ev])
            d10_start, d10_end = day_bounds(date(2026, 12, 10), 0, 24, tz)
            fetched_utc = repo.get_events_in_range(d10_start, d10_end)
            self.assertEqual(len(fetched_utc), 1)
            self.assertEqual(fetched_utc[0].start.hour, 13)  # 12:00 UTC -> 13:00 CET
            self.assertEqual(
                ensure_budapest_dt(utc_ev.start), fetched_utc[0].start
            )

            # Clear removes all rows cleanly
            deleted = repo.clear_all()
            self.assertEqual(deleted, len(events) + 1)
            self.assertEqual(repo.get_all_events(), [])


class TestGoogleClientSafety(unittest.TestCase):
    """Verify GoogleCalendarProvider fails safely offline without Google OAuth libs."""

    def test_list_calendars_without_google_packages_raises_clear_runtime_error(self) -> None:
        provider = GoogleCalendarProvider(
            credentials_path="nonexistent_credentials.json",
            token_path="nonexistent_token.json",
        )
        # Force ImportError for optional Google packages even if installed later,
        # guaranteeing zero network calls and deterministic offline execution.
        with mock.patch.dict(sys.modules, _BLOCKED_GOOGLE_MODULES):
            with self.assertRaises(RuntimeError) as ctx:
                provider.list_calendars()

        msg = str(ctx.exception)
        self.assertIn("requirements.txt", msg)
        self.assertIn("MockCalendarProvider", msg)


class TestVisualizerSmoke(unittest.TestCase):
    """Smoke tests for ASCII terminal report and self-contained HTML preview."""

    def setUp(self) -> None:
        provider = MockCalendarProvider(mock_data_dir=DEFAULT_MOCK_DATA_DIR)
        tz = get_budapest_tz()
        start, _ = day_bounds(MOCK_WEEK_START, 0, 24, tz)
        _, end = day_bounds(
            MOCK_WEEK_START + timedelta(days=MOCK_WEEK_DAYS - 1), 0, 24, tz
        )
        events = provider.fetch_events(start, end)
        self.summaries = build_week_summaries(
            events, start_date=MOCK_WEEK_START, days=MOCK_WEEK_DAYS
        )

    def test_render_terminal_report_ascii_chrome_and_expected_metrics(self) -> None:
        # 1. Pure-ASCII synthetic input produces 100% pure-ASCII output (no box-drawing/emojis).
        ascii_day = date(2026, 12, 1)
        ascii_events = [
            _make_event("a1", "Physics Lecture", ascii_day, (8, 0), (12, 0), source="neptun", category="class", location="Room 101"),
            _make_event("a2", "Research Shift", ascii_day, (13, 0), (18, 0), source="google", category="work", location="Lab 3"),
        ]
        ascii_summaries = build_week_summaries(ascii_events, start_date=ascii_day, days=1)
        ascii_report = render_terminal_report(ascii_summaries)
        self.assertTrue(ascii_report.isascii(), "Terminal report chrome must be pure ASCII")
        self.assertIn("2026-12-01", ascii_report)
        self.assertIn("YES (!)", ascii_report)
        self.assertIn("9h", ascii_report)

        # 2. Full 7-day Hungarian mock report (Dec 1..7): summary table block is pure ASCII
        # and includes expected day headers, metrics, and Hungarian event titles.
        full_report = render_terminal_report(self.summaries)
        table_block = full_report.split("DAILY BREAKDOWN")[0]
        self.assertTrue(
            table_block.isascii(),
            "Summary header and table section must be strictly pure ASCII",
        )
        for day_offset in range(MOCK_WEEK_DAYS):
            day_str = (MOCK_WEEK_START + timedelta(days=day_offset)).isoformat()
            self.assertIn(day_str, full_report)
        self.assertIn("Total Events: 23", full_report)
        self.assertIn("Long Days (>=8h): 4", full_report)
        self.assertIn("Total Free: 48h 45m", full_report)
        self.assertIn("9h 45m", full_report)
        self.assertIn("Timeline Legend:", full_report)

        # 3. Empty input returns a clear pure-ASCII fallback message.
        empty_report = render_terminal_report([])
        self.assertTrue(empty_report.isascii())
        self.assertIn("No schedule data", empty_report)

    def test_generate_html_preview_writes_self_contained_html_with_no_external_cdns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            out_path = Path(tmp_dir) / "preview.html"
            returned_path = generate_html_preview(self.summaries, output_path=out_path)

            self.assertEqual(returned_path, out_path)
            self.assertTrue(out_path.exists())
            content = out_path.read_text(encoding="utf-8")

            # Valid self-contained HTML structure
            self.assertTrue(content.lstrip().startswith("<!DOCTYPE html>"))
            self.assertIn("<html", content)
            self.assertIn("</html>", content)
            self.assertIn("<style>", content)
            self.assertIn("<script>", content)
            self.assertIn("Warren", content)
            self.assertIn("2026-12-01", content)
            self.assertIn("2026-12-07", content)
            self.assertIn("Elektrodinamika ZH", content)
            self.assertIn("Ösztöndíj beadási határidő", content)

            # Strictly zero external HTTP/HTTPS or protocol-relative CDN URLs
            matches = _EXTERNAL_URL_PATTERN.findall(content)
            self.assertEqual(
                matches,
                [],
                f"HTML preview must not reference external URLs/CDNs, found: {matches}",
            )


# ---------------------------------------------------------------------------
# v002 Test Suites: 60-day dataset, rolling stress, CalendarService, ICS, Visualizer
# ---------------------------------------------------------------------------


class TestSixtyDayMockDataset(unittest.TestCase):
    """Verify 60-day mock_data/google_events.json fixtures and deterministic generator."""

    def test_mock_dataset_covers_60_days_both_calendars_and_preserves_anchor_scenarios(self) -> None:
        events_json = DEFAULT_MOCK_DATA_DIR / "google_events.json"
        self.assertTrue(events_json.exists(), "mock_data/google_events.json must exist")

        raw = json.loads(events_json.read_text(encoding="utf-8"))
        calendars_map = raw.get("calendars", {})
        self.assertIn(PRIMARY_CAL_ID, calendars_map)
        self.assertIn(NEPTUN_CAL_ID, calendars_map)

        primary_items = calendars_map[PRIMARY_CAL_ID]["items"]
        neptun_items = calendars_map[NEPTUN_CAL_ID]["items"]
        total_raw = len(primary_items) + len(neptun_items)
        self.assertGreaterEqual(total_raw, 150)
        self.assertEqual(total_raw, 160)
        self.assertGreater(len(primary_items), 0)
        self.assertGreater(len(neptun_items), 0)

        events = _load_sixty_day_events()
        self.assertEqual(len(events), total_raw)
        dates = {ev.start.date() for ev in events}
        self.assertEqual(min(dates), SIXTY_DAY_START)
        self.assertEqual(max(dates), SIXTY_DAY_END)

        by_id = {ev.id: ev for ev in events}

        # Preserve Dec 1 overlap (14:00-18:30 & 17:30-19:00)
        self.assertIn("gcal_20261201_work_01", by_id)
        self.assertIn("gcal_20261201_consult_02", by_id)
        work_ev = by_id["gcal_20261201_work_01"]
        consult_ev = by_id["gcal_20261201_consult_02"]
        self.assertLess(consult_ev.start, work_ev.end)

        # Preserve Dec 2 all-day event
        self.assertIn("gcal_20261202_allday_01", by_id)
        all_day_ev = by_id["gcal_20261202_allday_01"]
        self.assertTrue(all_day_ev.is_all_day)
        self.assertIn("Ösztöndíj", all_day_ev.title)

        # Preserve Dec 3 cross-calendar duplicate
        self.assertIn("neptun_20261203_ed_zh_01", by_id)
        self.assertIn("gcal_20261203_exam_dup", by_id)
        self.assertEqual(
            by_id["neptun_20261203_ed_zh_01"].title,
            by_id["gcal_20261203_exam_dup"].title,
        )
        self.assertEqual(by_id["neptun_20261203_ed_zh_01"].source, "neptun")
        self.assertEqual(by_id["gcal_20261203_exam_dup"].source, "google")

    def test_generator_determinism_and_four_behavioral_phases(self) -> None:
        self.assertEqual(START_DATE, SIXTY_DAY_START)
        self.assertEqual(NUM_DAYS, SIXTY_DAY_COUNT)

        with tempfile.TemporaryDirectory() as tmp1, tempfile.TemporaryDirectory() as tmp2:
            cal1, ev1, stats1 = generate_mock_files(tmp1)
            cal2, ev2, stats2 = generate_mock_files(tmp2)

            self.assertEqual(stats1, stats2)
            self.assertEqual(stats1["days"], 60)
            self.assertEqual(stats1["total_events"], 160)
            self.assertEqual(cal1.read_bytes(), cal2.read_bytes())
            self.assertEqual(ev1.read_bytes(), ev2.read_bytes())

            # Verify generated files match the committed mock_data counts
            committed_raw = json.loads(
                (DEFAULT_MOCK_DATA_DIR / "google_events.json").read_text(encoding="utf-8")
            )
            committed_total = sum(
                len(v["items"]) for v in committed_raw["calendars"].values()
            )
            self.assertEqual(stats1["total_events"], committed_total)

            # Verify all 4 behavioral phases have consistent, realistic event counts
            provider = MockCalendarProvider(mock_data_dir=tmp1)
            tz = get_budapest_tz()
            start_dt, _ = day_bounds(SIXTY_DAY_START, 0, 24, tz)
            _, end_dt = day_bounds(SIXTY_DAY_END, 0, 24, tz)
            events = provider.fetch_events(start_dt, end_dt)

            phase1 = [ev for ev in events if ev.start.date() <= date(2026, 11, 21)]
            phase2 = [
                ev
                for ev in events
                if date(2026, 11, 22) <= ev.start.date() <= date(2026, 12, 5)
            ]
            phase3 = [
                ev
                for ev in events
                if date(2026, 12, 6) <= ev.start.date() <= date(2026, 12, 19)
            ]
            phase4 = [ev for ev in events if ev.start.date() >= date(2026, 12, 20)]

            # Every phase is populated and totals sum to 160
            for phase_list in (phase1, phase2, phase3, phase4):
                self.assertGreater(len(phase_list), 0)
            self.assertEqual(
                len(phase1) + len(phase2) + len(phase3) + len(phase4),
                160,
            )

            # Behavioral phase invariants
            self.assertEqual(sum(1 for ev in phase1 if ev.category == "exam"), 0)
            self.assertGreaterEqual(sum(1 for ev in phase2 if ev.category == "exam"), 3)
            self.assertGreaterEqual(sum(1 for ev in phase3 if ev.category == "exam"), 4)
            self.assertEqual(sum(1 for ev in phase4 if ev.category == "exam"), 0)
            self.assertEqual(sum(1 for ev in phase4 if ev.source == "neptun"), 0)


class TestStressMetricsAndPeriods(unittest.TestCase):
    """Verify rolling stress scores, StressPeriod detection, and mindset nudges."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.events_60d = _load_sixty_day_events()
        cls.summaries_60d = build_week_summaries(
            cls.events_60d, start_date=SIXTY_DAY_START, days=SIXTY_DAY_COUNT
        )

    def test_work_day_summary_stress_fields_and_backward_compatibility(self) -> None:
        # Backward compatibility: constructing with ONLY original 4 required fields works
        minimal = WorkDaySummary(
            date=date(2026, 11, 10),
            total_busy_minutes=300,
            work_or_class_minutes=240,
            is_long_workday=False,
        )
        self.assertEqual(minimal.events, [])
        self.assertEqual(minimal.free_slots, [])
        self.assertEqual(minimal.nudge_hint, "")
        self.assertEqual(minimal.stress_score, 0)
        self.assertEqual(minimal.stress_level, "low")
        self.assertEqual(minimal.consecutive_heavy_days, 0)
        self.assertEqual(minimal.upcoming_exams_3d, 0)
        self.assertEqual(minimal.phase_hint, "normal")

        # Full 60-day summaries populate valid rolling stress fields on every day
        self.assertEqual(len(self.summaries_60d), SIXTY_DAY_COUNT)
        valid_levels = {"low", "moderate", "high", "critical"}
        valid_phases = {"normal", "crunch", "exam_period", "recovery"}
        seen_phases: set[str] = set()
        for s in self.summaries_60d:
            self.assertGreaterEqual(s.stress_score, 0)
            self.assertLessEqual(s.stress_score, 100)
            self.assertIn(s.stress_level, valid_levels)
            self.assertGreaterEqual(s.consecutive_heavy_days, 0)
            self.assertGreaterEqual(s.upcoming_exams_3d, 0)
            self.assertIn(s.phase_hint, valid_phases)
            seen_phases.add(s.phase_hint)

        self.assertEqual(seen_phases, valid_phases)

    def test_detect_stress_periods_on_60_day_dataset_and_recovery_low_stress(self) -> None:
        self.assertEqual(detect_stress_periods([]), [])

        periods = detect_stress_periods(self.summaries_60d)
        self.assertGreaterEqual(len(periods), 2)

        # 1. Late-November ZH crunch period detected
        nov_periods = [
            sp
            for sp in periods
            if sp.start_date.month == 11 and sp.start_date.day >= 22
        ]
        self.assertEqual(len(nov_periods), 1)
        zh_crunch = nov_periods[0]
        self.assertEqual(zh_crunch.start_date, date(2026, 11, 24))
        self.assertEqual(zh_crunch.end_date, date(2026, 11, 27))
        self.assertGreaterEqual(zh_crunch.duration_days, 3)
        self.assertGreaterEqual(zh_crunch.exam_count, 2)
        self.assertIn(zh_crunch.stress_level, ("high", "critical"))
        self.assertIn("ZH", zh_crunch.summary_note)

        # 2. Mid-December Exam Period surge detected as CRITICAL
        dec_periods = [
            sp
            for sp in periods
            if sp.start_date >= date(2026, 12, 6) and sp.end_date <= date(2026, 12, 19)
        ]
        self.assertEqual(len(dec_periods), 1)
        exam_surge = dec_periods[0]
        self.assertEqual(exam_surge.stress_level, "critical")
        self.assertGreaterEqual(exam_surge.peak_stress_score, 75)
        self.assertGreaterEqual(exam_surge.exam_count, 3)
        self.assertIn("Exam Period", exam_surge.summary_note)

        # 3. Late-December recovery weeks have low stress (< 30)
        recovery_days = [
            s for s in self.summaries_60d if s.date >= date(2026, 12, 20)
        ]
        self.assertGreaterEqual(len(recovery_days), 10)
        for s in recovery_days:
            self.assertLess(
                s.stress_score,
                30,
                f"Expected low recovery stress (<30) on {s.date}, got {s.stress_score}",
            )
            self.assertEqual(s.stress_level, "low")

    def test_high_and_critical_stress_days_generate_comfort_spending_nudge_hints(self) -> None:
        critical_days = [s for s in self.summaries_60d if s.stress_level == "critical"]
        high_days = [s for s in self.summaries_60d if s.stress_level == "high"]
        self.assertGreater(len(critical_days), 0)
        self.assertGreater(len(high_days), 0)

        comfort_keywords = (
            "comfort",
            "mindset",
            "chocolate",
            "snacks",
            "snack",
            "delivery",
            "stress spending",
            "treats",
        )
        for s in critical_days:
            lower_hint = s.nudge_hint.lower()
            self.assertIn("critical", lower_hint)
            self.assertIn("comfort", lower_hint)
            self.assertTrue(
                any(kw in lower_hint for kw in ("mindset", "chocolate", "delivery")),
                f"Critical nudge missing mindset/comfort detail on {s.date}: {s.nudge_hint}",
            )

        for s in high_days:
            lower_hint = s.nudge_hint.lower()
            self.assertTrue(
                any(kw in lower_hint for kw in comfort_keywords),
                f"High-stress nudge missing comfort/spending awareness on {s.date}: {s.nudge_hint}",
            )

        # Synthetic 4-day heavy streak + upcoming exam check for rolling streak & lookahead
        base = date(2026, 11, 2)
        synthetic_events = [
            _make_event("s1", "Heavy Shift 1", base, (8, 0), (17, 0), category="work"),
            _make_event("s2", "Heavy Shift 2", base + timedelta(days=1), (8, 0), (17, 0), category="work"),
            _make_event("s3", "Heavy Shift 3", base + timedelta(days=2), (8, 0), (17, 0), category="work"),
            _make_event(
                "s4",
                "Fizika vizsga",
                base + timedelta(days=3),
                (9, 0),
                (12, 0),
                source="neptun",
                category="exam",
            ),
            _make_event("s5", "Afternoon Lab", base + timedelta(days=3), (13, 0), (20, 0), category="work"),
        ]
        synth_summaries = build_week_summaries(synthetic_events, start_date=base, days=4)
        self.assertEqual(
            [s.consecutive_heavy_days for s in synth_summaries],
            [1, 2, 3, 4],
        )
        self.assertEqual(synth_summaries[0].upcoming_exams_3d, 0)
        self.assertEqual(synth_summaries[1].upcoming_exams_3d, 1)  # exam 2 days ahead
        self.assertEqual(synth_summaries[2].upcoming_exams_3d, 1)  # exam 1 day ahead
        self.assertEqual(synth_summaries[3].upcoming_exams_3d, 1)  # exam today
        self.assertEqual(synth_summaries[3].stress_level, "critical")


class TestCalendarService(unittest.TestCase):
    """Verify CalendarService facade across mock mode, validation, and offline google mode."""

    def test_service_mock_mode_sync_stored_summaries_and_stress_periods(self) -> None:
        with CalendarService(mode="mock", db_path=":memory:") as svc:
            calendars = svc.list_calendars()
            cal_ids = {cal["id"] for cal in calendars}
            self.assertIn(PRIMARY_CAL_ID, cal_ids)
            self.assertIn(NEPTUN_CAL_ID, cal_ids)

            synced = svc.sync(start_date=SIXTY_DAY_START, days=SIXTY_DAY_COUNT)
            self.assertEqual(len(synced), 160)

            stored = svc.get_stored_events(start_date=SIXTY_DAY_START, days=SIXTY_DAY_COUNT)
            self.assertEqual(len(stored), 160)

            stored_neptun = svc.get_stored_events(
                start_date=SIXTY_DAY_START, days=SIXTY_DAY_COUNT, source="neptun"
            )
            self.assertEqual(len(stored_neptun), 47)
            self.assertTrue(all(ev.source == "neptun" for ev in stored_neptun))

            summaries = svc.get_summaries(start_date=SIXTY_DAY_START, days=SIXTY_DAY_COUNT)
            self.assertEqual(len(summaries), SIXTY_DAY_COUNT)
            self.assertEqual(summaries[0].date, SIXTY_DAY_START)
            self.assertEqual(summaries[-1].date, SIXTY_DAY_END)

            stress_periods = svc.get_stress_periods(
                start_date=SIXTY_DAY_START, days=SIXTY_DAY_COUNT
            )
            self.assertGreaterEqual(len(stress_periods), 2)
            self.assertTrue(any(sp.stress_level == "critical" for sp in stress_periods))

            # Non-positive days handled safely without error
            self.assertEqual(svc.sync(start_date=SIXTY_DAY_START, days=0), [])
            self.assertEqual(svc.get_stored_events(start_date=SIXTY_DAY_START, days=0), [])
            self.assertEqual(svc.get_summaries(start_date=SIXTY_DAY_START, days=0), [])

    def test_service_invalid_mode_raises_value_error(self) -> None:
        with self.assertRaises(ValueError) as ctx:
            CalendarService(mode="invalid_mode", db_path=":memory:")  # type: ignore[arg-type]
        self.assertIn("invalid_mode", str(ctx.exception))

    def test_service_google_mode_fails_safely_offline_without_network(self) -> None:
        with mock.patch.dict(sys.modules, _BLOCKED_GOOGLE_MODULES):
            with CalendarService(
                mode="google",
                db_path=":memory:",
                credentials_path="nonexistent_credentials.json",
                token_path="nonexistent_token.json",
            ) as svc:
                with self.assertRaises(RuntimeError) as cal_ctx:
                    svc.list_calendars()
                self.assertIn("requirements.txt", str(cal_ctx.exception))

                with self.assertRaises(RuntimeError) as sync_ctx:
                    svc.sync(start_date=MOCK_WEEK_START, days=MOCK_WEEK_DAYS)
                self.assertIn("requirements.txt", str(sync_ctx.exception))


class TestIcsExporter(unittest.TestCase):
    """Verify RFC 5545 .ics export compliance, CRLF endings, folding, and UTF-8 accents."""

    def test_export_mock_ics_files_rfc5545_compliance_and_utf8(self) -> None:
        raw_events = json.loads(
            (DEFAULT_MOCK_DATA_DIR / "google_events.json").read_text(encoding="utf-8")
        )
        expected_counts = {
            "demo_primary_work.ics": len(raw_events["calendars"][PRIMARY_CAL_ID]["items"]),
            "demo_neptun_orarend.ics": len(raw_events["calendars"][NEPTUN_CAL_ID]["items"]),
        }

        with tempfile.TemporaryDirectory() as tmp_dir:
            results = export_mock_ics_files(
                mock_data_dir=DEFAULT_MOCK_DATA_DIR,
                export_dir=tmp_dir,
            )
            self.assertEqual(set(results.keys()), set(expected_counts.keys()))

            unfolded_by_file: dict[str, str] = {}
            for filename, expected_count in expected_counts.items():
                out_path, reported_count = results[filename]
                self.assertTrue(out_path.exists(), f"Missing exported file {filename}")
                self.assertEqual(out_path.name, filename)
                self.assertEqual(reported_count, expected_count)

                raw_bytes = out_path.read_bytes()
                # Strictly CRLF (\r\n) endings: ends with CRLF and no lone CR or lone LF
                self.assertTrue(
                    raw_bytes.endswith(b"\r\n"),
                    f"{filename} must end with CRLF",
                )
                without_crlf = raw_bytes.replace(b"\r\n", b"")
                self.assertNotIn(b"\n", without_crlf, f"{filename} has bare LF line ending")
                self.assertNotIn(b"\r", without_crlf, f"{filename} has bare CR line ending")

                text = raw_bytes.decode("utf-8")
                lines = text.split("\r\n")[:-1]

                self.assertEqual(lines[0], "BEGIN:VCALENDAR")
                self.assertEqual(lines[-1], "END:VCALENDAR")
                self.assertIn("BEGIN:VTIMEZONE", lines)
                self.assertIn("TZID:Europe/Budapest", lines)
                self.assertIn("END:VTIMEZONE", lines)

                begin_vevent = sum(1 for ln in lines if ln == "BEGIN:VEVENT")
                end_vevent = sum(1 for ln in lines if ln == "END:VEVENT")
                self.assertEqual(begin_vevent, expected_count)
                self.assertEqual(end_vevent, expected_count)

                # RFC 5545 line folding: every content line <= 75 UTF-8 octets
                for idx, ln in enumerate(lines, start=1):
                    octets = len(ln.encode("utf-8"))
                    self.assertLessEqual(
                        octets,
                        75,
                        f"{filename} line {idx} exceeds 75 octets ({octets}): {ln!r}",
                    )

                unfolded_by_file[filename] = text.replace("\r\n ", "")

            # Hungarian UTF-8 accents preserved in both calendars after unfolding
            primary_text = unfolded_by_file["demo_primary_work.ics"]
            neptun_text = unfolded_by_file["demo_neptun_orarend.ics"]
            self.assertIn("Ösztöndíj beadási határidő", primary_text)
            self.assertIn("Diákmunka - Kutatócsoport", primary_text)
            self.assertIn("Karácsony - Ünnepnap", primary_text)
            self.assertIn("Kvantummechanika előadás", neptun_text)
            self.assertIn("Elektrodinamika ZH", neptun_text)
            self.assertIn("Számítógépes fizika gyakorlat", neptun_text)

            combined = primary_text + neptun_text
            for ch in ("á", "é", "í", "ó", "ö", "ő", "ú", "ü", "ű"):
                self.assertIn(ch, combined)

    def test_fold_ics_line_and_escape_ics_text_edge_cases(self) -> None:
        long_hu = "SUMMARY:" + ("Árvíztűrő tükörfúrógép " * 6)
        folded = fold_ics_line(long_hu, max_octets=75)
        self.assertIn("\r\n ", folded)
        for part in folded.split("\r\n"):
            self.assertLessEqual(len(part.encode("utf-8")), 75)
        # Unfolding restores original UTF-8 text without splitting any multi-byte character
        self.assertEqual(folded.replace("\r\n ", ""), long_hu)

        escaped = escape_ics_text("A\\B; C, D\r\nLine 2\nLine 3")
        self.assertEqual(escaped, r"A\\B\; C\, D\nLine 2\nLine 3")


class TestSixtyDayVisualizer(unittest.TestCase):
    """Verify 60-day multi-week terminal report and interactive HTML stress visualizer."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.events_60d = _load_sixty_day_events()
        cls.summaries_60d = build_week_summaries(
            cls.events_60d, start_date=SIXTY_DAY_START, days=SIXTY_DAY_COUNT
        )

    def test_render_terminal_report_60_day_multiweek_rollup_and_stress_periods(self) -> None:
        report = render_terminal_report(self.summaries_60d)

        self.assertIn("60-DAY SCHEDULE & STRESS REPORT", report)
        self.assertIn("2026-11-01 .. 2026-12-30", report)
        self.assertIn("DETECTED STRESS PERIODS", report)
        self.assertIn("WEEKLY ROLLUP:", report)
        self.assertIn("TOP 5 HIGHEST-STRESS DAYS", report)
        self.assertIn("TOP 5 BEST FREE WINDOWS", report)

        # Both stress periods and all 9 weekly rollup rows are rendered
        self.assertIn("2026-11-24..2026-11-27", report)
        self.assertIn("2026-12-07..2026-12-18", report)
        self.assertIn("CRITICAL", report)
        for wk in range(1, 10):
            self.assertIn(f"| W{wk} |", report)

        # Executive header, stress-periods table, and weekly rollup chrome are pure ASCII
        rollup_and_periods = report.split("TOP 5 HIGHEST-STRESS DAYS")[0]
        self.assertTrue(
            rollup_and_periods.isascii(),
            "Multi-week header, stress periods, and weekly rollup must be pure ASCII",
        )

        # Synthetic pure-ASCII 21-day multi-week dataset renders 100% pure ASCII end-to-end
        base = date(2026, 11, 1)
        ascii_events = [
            _make_event(
                f"wk_{offset}",
                "Physics Seminar",
                base + timedelta(days=offset),
                (9, 0),
                (17, 30),
                source="neptun",
                category="exam" if offset in (4, 5) else "class",
                location="Room 101",
            )
            for offset in range(21)
        ]
        ascii_summaries = build_week_summaries(ascii_events, start_date=base, days=21)
        ascii_multiweek = render_terminal_report(ascii_summaries)
        self.assertTrue(
            ascii_multiweek.isascii(),
            "Multi-week terminal report chrome must be strictly ASCII-safe",
        )
        self.assertIn("WEEKLY ROLLUP:", ascii_multiweek)
        self.assertIn("DETECTED STRESS PERIODS", ascii_multiweek)

    def test_generate_html_preview_60_day_heatmap_week_switcher_and_stress_banner(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            out_path = Path(tmp_dir) / "calendar_preview_60d.html"
            returned = generate_html_preview(self.summaries_60d, output_path=out_path)

            self.assertEqual(returned, out_path)
            self.assertTrue(out_path.exists())
            content = out_path.read_text(encoding="utf-8")

            # Valid self-contained HTML with strictly zero external CDN URLs
            self.assertTrue(content.lstrip().startswith("<!DOCTYPE html>"))
            self.assertIn("<html", content)
            self.assertIn("</html>", content)
            self.assertIn("<style>", content)
            self.assertIn("<script>", content)
            self.assertIn("60-Day Schedule", content)
            self.assertEqual(
                _EXTERNAL_URL_PATTERN.findall(content),
                [],
                "60-day HTML preview must contain zero external URLs/CDNs",
            )

            # 60 stress heatmap cells covering 2026-11-01 .. 2026-12-30
            hm_cells = re.findall(r'class="hm-cell hm-(?:low|moderate|high|critical)"', content)
            self.assertEqual(len(hm_cells), SIXTY_DAY_COUNT)
            self.assertIn('data-date="2026-11-01"', content)
            self.assertIn('data-date="2026-12-30"', content)

            # 9 Week switcher buttons (W1..W9, data-week="0".."8") & Week 1..Week 9 panels
            week_btns = re.findall(r'class="week-btn(?:\s+active)?"\s+data-week="(\d+)"', content)
            self.assertEqual(week_btns, [str(i) for i in range(9)])
            for wk in range(1, 10):
                self.assertIn(f"<span>W{wk}</span>", content)
                self.assertIn(f"Week {wk}", content)

            # Detected Stress Periods banner with jump cards for late-Nov & mid-Dec surges
            self.assertIn('class="stress-banner"', content)
            self.assertIn("Detected Stress Periods", content)
            self.assertIn('data-jump-date="2026-11-24"', content)
            self.assertIn('data-jump-date="2026-12-07"', content)
            self.assertIn("CRITICAL", content)
            self.assertIn("Exam Period Surge", content)


if __name__ == "__main__":
    unittest.main()
