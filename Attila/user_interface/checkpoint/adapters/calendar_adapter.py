"""Live adapter wired to ``Attila.calendar_integration.CalendarService``.

Supports ``mode="mock"`` (60-day realistic mock schedule) and
``mode="google"`` (live Google Calendar OAuth) with automatic graceful
fallback to ``mock`` if credentials or network access are unavailable.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Literal

from .._paths import ensure_attila_on_path

_ATTILA_DIR = ensure_attila_on_path()
DEFAULT_CREDENTIALS_PATH = _ATTILA_DIR / "calendar_integration" / "credentials.json"
DEFAULT_TOKEN_PATH = _ATTILA_DIR / "calendar_integration" / "token.json"

from Attila.calendar_integration import CalendarService
from Attila.shared.models import StressPeriod, WorkDaySummary

CalendarMode = Literal["mock", "google"]

# Default 60-day mock dataset range (2026-11-01 .. 2026-12-30)
DEFAULT_MOCK_START = date(2026, 11, 1)
DEFAULT_MOCK_DAYS = 60


@dataclass
class CalendarLoadResult:
    """Bundle returned by ``CalendarAdapter.load_schedule``."""

    requested_mode: CalendarMode
    active_mode: CalendarMode
    used_fallback: bool
    status_message: str
    calendars: list[dict[str, Any]] = field(default_factory=list)
    summaries: list[WorkDaySummary] = field(default_factory=list)
    stress_periods: list[StressPeriod] = field(default_factory=list)


class CalendarAdapter:
    """Thin UI adapter around ``CalendarService`` with safe mock fallback."""

    def __init__(
        self,
        credentials_path: Path | str | None = None,
        token_path: Path | str | None = None,
        db_path: Path | str = ":memory:",
    ) -> None:
        self.credentials_path = (
            Path(credentials_path)
            if credentials_path is not None
            else DEFAULT_CREDENTIALS_PATH
        )
        self.token_path = (
            Path(token_path) if token_path is not None else DEFAULT_TOKEN_PATH
        )
        self.db_path = str(db_path)

    def load_schedule(
        self,
        mode: CalendarMode = "mock",
        start_date: date = DEFAULT_MOCK_START,
        days: int = DEFAULT_MOCK_DAYS,
        waking_start_hour: int = 8,
        waking_end_hour: int = 22,
        long_day_threshold_minutes: int = 480,
        stress_min_score: int = 55,
    ) -> CalendarLoadResult:
        """Sync and compute daily summaries + stress periods from CalendarService."""
        requested_mode: CalendarMode = "google" if mode == "google" else "mock"
        active_mode: CalendarMode = requested_mode
        used_fallback = False
        status_message = "Live 60-day Mock CalendarService (SQLite)"

        if requested_mode == "google":
            try:
                return self._run_service(
                    requested_mode="google",
                    active_mode="google",
                    used_fallback=False,
                    status_message="Connected to Live Google Calendar API",
                    start_date=start_date,
                    days=days,
                    waking_start_hour=waking_start_hour,
                    waking_end_hour=waking_end_hour,
                    long_day_threshold_minutes=long_day_threshold_minutes,
                    stress_min_score=stress_min_score,
                )
            except Exception as exc:
                active_mode = "mock"
                used_fallback = True
                status_message = (
                    f"Google Calendar unavailable ({type(exc).__name__}); "
                    "using 60-day Mock fallback."
                )

        return self._run_service(
            requested_mode=requested_mode,
            active_mode=active_mode,
            used_fallback=used_fallback,
            status_message=status_message,
            start_date=start_date,
            days=days,
            waking_start_hour=waking_start_hour,
            waking_end_hour=waking_end_hour,
            long_day_threshold_minutes=long_day_threshold_minutes,
            stress_min_score=stress_min_score,
        )

    def _run_service(
        self,
        requested_mode: CalendarMode,
        active_mode: CalendarMode,
        used_fallback: bool,
        status_message: str,
        start_date: date,
        days: int,
        waking_start_hour: int,
        waking_end_hour: int,
        long_day_threshold_minutes: int,
        stress_min_score: int,
    ) -> CalendarLoadResult:
        with CalendarService(
            mode=active_mode,
            db_path=self.db_path,
            credentials_path=self.credentials_path,
            token_path=self.token_path,
        ) as service:
            calendars = service.list_calendars()
            service.sync(start_date=start_date, days=days)
            summaries = service.get_summaries(
                start_date=start_date,
                days=days,
                long_day_threshold_minutes=long_day_threshold_minutes,
                waking_start_hour=waking_start_hour,
                waking_end_hour=waking_end_hour,
            )
            stress_periods = service.get_stress_periods(
                start_date=start_date,
                days=days,
                min_score=stress_min_score,
                min_days=2,
                long_day_threshold_minutes=long_day_threshold_minutes,
                waking_start_hour=waking_start_hour,
                waking_end_hour=waking_end_hour,
            )
        return CalendarLoadResult(
            requested_mode=requested_mode,
            active_mode=active_mode,
            used_fallback=used_fallback,
            status_message=status_message,
            calendars=calendars,
            summaries=summaries,
            stress_periods=stress_periods,
        )
