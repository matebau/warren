"""High-level CalendarService facade combining Provider, SQLite Repository, and Processor.

Provides one promotion-safe entry point for Warren's CLI demo, Flet UI, and
future behavioral finance AI agent across both offline ``mock`` mode and live
``google`` OAuth mode.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Any, Literal, Optional, Sequence

if __package__ and __package__.startswith("Attila."):
    from Attila.shared.models import (
        CalendarEvent,
        EventSource,
        StressPeriod,
        WorkDaySummary,
    )
    from Attila.shared.protocols import CalendarProvider
else:
    try:
        from shared.models import (
            CalendarEvent,
            EventSource,
            StressPeriod,
            WorkDaySummary,
        )
        from shared.protocols import CalendarProvider
    except ImportError:
        from Attila.shared.models import (
            CalendarEvent,
            EventSource,
            StressPeriod,
            WorkDaySummary,
        )
        from Attila.shared.protocols import CalendarProvider

from .google_client import GoogleCalendarProvider
from .mock_provider import MockCalendarProvider
from .processor import build_week_summaries, detect_stress_periods
from .repository import CalendarRepository
from .tz_utils import day_bounds, get_budapest_tz

CalendarMode = Literal["mock", "google"]


class CalendarService:
    """Facade wrapping CalendarProvider -> CalendarRepository -> Schedule Processor."""

    def __init__(
        self,
        mode: CalendarMode = "mock",
        db_path: Path | str = ":memory:",
        credentials_path: Path | str = "credentials.json",
        token_path: Path | str = "token.json",
        mock_data_dir: Optional[Path | str] = None,
    ) -> None:
        if mode not in ("mock", "google"):
            raise ValueError(
                f"Unsupported CalendarService mode {mode!r}. Expected 'mock' or 'google'."
            )
        self.mode: CalendarMode = mode
        self.db_path = str(db_path)

        if mode == "mock":
            self.provider: CalendarProvider = MockCalendarProvider(
                mock_data_dir=mock_data_dir
            )
        else:
            self.provider = GoogleCalendarProvider(
                credentials_path=credentials_path,
                token_path=token_path,
            )

        self.repository = CalendarRepository(db_path=db_path)

    def __enter__(self) -> CalendarService:
        return self

    def __exit__(self, exc_type: object, exc_val: object, exc_tb: object) -> None:
        self.close()

    def close(self) -> None:
        """Close the underlying SQLite repository connection."""
        self.repository.close()

    def list_calendars(self) -> list[dict[str, Any]]:
        """Return calendars available from the configured provider."""
        return self.provider.list_calendars()

    def sync(
        self,
        start_date: date,
        days: int = 60,
        calendar_ids: Optional[Sequence[str]] = None,
    ) -> list[CalendarEvent]:
        """Fetch events from provider for ``[start_date, start_date + days)`` and upsert to SQLite."""
        if days <= 0:
            return []
        tz = get_budapest_tz()
        range_start, _ = day_bounds(start_date, 0, 24, tz)
        _, range_end = day_bounds(start_date + timedelta(days=days - 1), 0, 24, tz)

        events = self.provider.fetch_events(
            start=range_start,
            end=range_end,
            calendar_ids=calendar_ids,
        )
        self.repository.upsert_events(events)
        return events

    def get_stored_events(
        self,
        start_date: date,
        days: int = 60,
        source: Optional[EventSource] = None,
    ) -> list[CalendarEvent]:
        """Query persisted events from SQLite for ``[start_date, start_date + days)``."""
        if days <= 0:
            return []
        tz = get_budapest_tz()
        range_start, _ = day_bounds(start_date, 0, 24, tz)
        _, range_end = day_bounds(start_date + timedelta(days=days - 1), 0, 24, tz)
        return self.repository.get_events_in_range(
            start=range_start,
            end=range_end,
            source=source,
        )

    def get_summaries(
        self,
        start_date: date,
        days: int = 60,
        long_day_threshold_minutes: int = 480,
        waking_start_hour: int = 8,
        waking_end_hour: int = 22,
        min_slot_minutes: int = 30,
    ) -> list[WorkDaySummary]:
        """Build daily ``WorkDaySummary`` list from persisted SQLite events."""
        if days <= 0:
            return []
        # Look 2 days ahead in SQLite so upcoming_exams_3d is accurate on trailing days
        stored = self.get_stored_events(start_date=start_date, days=days + 2)
        return build_week_summaries(
            events=stored,
            start_date=start_date,
            days=days,
            long_day_threshold_minutes=long_day_threshold_minutes,
            waking_start_hour=waking_start_hour,
            waking_end_hour=waking_end_hour,
            min_slot_minutes=min_slot_minutes,
        )

    def get_stress_periods(
        self,
        start_date: date,
        days: int = 60,
        min_score: int = 55,
        min_days: int = 2,
        long_day_threshold_minutes: int = 480,
        waking_start_hour: int = 8,
        waking_end_hour: int = 22,
        min_slot_minutes: int = 30,
    ) -> list[StressPeriod]:
        """Detect contiguous elevated stress periods over ``[start_date, start_date + days)``."""
        summaries = self.get_summaries(
            start_date=start_date,
            days=days,
            long_day_threshold_minutes=long_day_threshold_minutes,
            waking_start_hour=waking_start_hour,
            waking_end_hour=waking_end_hour,
            min_slot_minutes=min_slot_minutes,
        )
        return detect_stress_periods(
            summaries=summaries,
            min_score=min_score,
            min_days=min_days,
        )
