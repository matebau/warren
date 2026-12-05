"""Shared domain dataclasses for Warren (Attila workspace).

Single source of truth for calendar models and placeholder contracts for
future teammate modules (receipts, health metrics, deals, public events).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Literal, Optional

EventSource = Literal["google", "neptun", "mock"]
EventCategory = Literal["work", "class", "exam", "personal", "other"]
StressLevel = Literal["low", "moderate", "high", "critical"]


@dataclass
class CalendarEvent:
    """Normalized calendar event from Google Calendar, Neptun, or mock data."""

    id: str
    title: str
    start: datetime
    end: datetime
    is_all_day: bool
    source: EventSource
    calendar_name: str
    category: EventCategory
    location: str = ""

    @property
    def duration_minutes(self) -> int:
        """Return non-negative event duration in whole minutes."""
        delta = self.end - self.start
        return max(0, int(delta.total_seconds() // 60))


@dataclass
class FreeSlot:
    """Unoccupied waking-hours window suitable for shopping, cooking, or events."""

    date: date
    start: datetime
    end: datetime
    duration_minutes: int


@dataclass
class WorkDaySummary:
    """Daily schedule rollup consumed by Warren's UI and habit-nudge logic."""

    date: date
    total_busy_minutes: int
    work_or_class_minutes: int
    is_long_workday: bool
    events: list[CalendarEvent] = field(default_factory=list)
    free_slots: list[FreeSlot] = field(default_factory=list)
    nudge_hint: str = ""
    stress_score: int = 0
    stress_level: StressLevel = "low"
    consecutive_heavy_days: int = 0
    upcoming_exams_3d: int = 0
    phase_hint: str = "normal"

    @property
    def total_busy_hours(self) -> float:
        return round(self.total_busy_minutes / 60.0, 2)

    @property
    def work_or_class_hours(self) -> float:
        return round(self.work_or_class_minutes / 60.0, 2)

    @property
    def total_free_minutes(self) -> int:
        return sum(slot.duration_minutes for slot in self.free_slots)


@dataclass
class StressPeriod:
    """Contiguous multi-day elevated stress window detected from schedule load."""

    start_date: date
    end_date: date
    peak_stress_score: int
    avg_stress_score: float
    stress_level: StressLevel
    exam_count: int
    summary_note: str = ""

    @property
    def duration_days(self) -> int:
        """Return inclusive number of days covered by this stress period."""
        return max(1, (self.end_date - self.start_date).days + 1)


# ---------------------------------------------------------------------------
# Lightweight placeholder contracts for future teammate modules
# ---------------------------------------------------------------------------


@dataclass
class SpendingEntry:
    """Placeholder contract for receipt / expense tracking modules."""

    id: str
    timestamp: datetime
    merchant: str
    category: str
    amount_huf: int
    source: str = "receipt"
    notes: str = ""


@dataclass
class DailyHealthMetrics:
    """Placeholder contract for Health Connect / Apple Health daily metrics."""

    date: date
    sleep_hours: float = 0.0
    steps: int = 0
    stress_level: Optional[int] = None
    resting_hr: Optional[int] = None
    notes: str = ""


@dataclass
class DealRecommendation:
    """Placeholder contract for Arfigyelo / local grocery deal modules."""

    id: str
    store: str
    item_name: str
    price_huf: int
    original_price_huf: Optional[int] = None
    discount_pct: Optional[float] = None
    valid_until: Optional[date] = None
    url: str = ""


@dataclass
class PublicEvent:
    """Placeholder contract for free/low-cost local public events modules."""

    id: str
    title: str
    start: datetime
    end: datetime
    location: str
    is_free: bool = True
    price_huf: int = 0
    category: str = "community"
    url: str = ""
