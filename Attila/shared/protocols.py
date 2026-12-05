"""Protocol interfaces for Warren data providers (Attila workspace).

Keep providers behind these small typing.Protocol contracts so mock data,
live APIs, and teammates' modules can plug cleanly into Warren without tight
coupling.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional, Protocol, Sequence, runtime_checkable

from .models import (
    CalendarEvent,
    DailyHealthMetrics,
    DealRecommendation,
    PublicEvent,
    SpendingEntry,
)


@runtime_checkable
class CalendarProvider(Protocol):
    """Read-only calendar provider (Google Calendar live API or mock JSON)."""

    def list_calendars(self) -> list[dict[str, Any]]:
        """Return available calendars in Google calendarList item shape."""
        ...

    def fetch_events(
        self,
        start: datetime,
        end: datetime,
        calendar_ids: Optional[Sequence[str]] = None,
    ) -> list[CalendarEvent]:
        """Fetch normalized events overlapping the [start, end) window."""
        ...


@runtime_checkable
class ReceiptProvider(Protocol):
    """Future provider for scanned receipts and spending records."""

    def fetch_spending(self, start: date, end: date) -> list[SpendingEntry]:
        ...


@runtime_checkable
class HealthProvider(Protocol):
    """Future provider for daily sleep, steps, and stress metrics."""

    def fetch_daily_metrics(self, start: date, end: date) -> list[DailyHealthMetrics]:
        ...


@runtime_checkable
class DealsProvider(Protocol):
    """Future provider for Arfigyelo / grocery discount recommendations."""

    def fetch_deals(
        self,
        categories: Optional[Sequence[str]] = None,
    ) -> list[DealRecommendation]:
        ...


@runtime_checkable
class EventsProvider(Protocol):
    """Future provider for local public events."""

    def fetch_public_events(
        self,
        start: datetime,
        end: datetime,
        free_only: bool = False,
    ) -> list[PublicEvent]:
        ...
