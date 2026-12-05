"""Shared domain models and provider protocols for Warren (Attila workspace)."""

from .models import (
    CalendarEvent,
    DailyHealthMetrics,
    DealRecommendation,
    EventCategory,
    EventSource,
    FreeSlot,
    PublicEvent,
    SpendingEntry,
    StressLevel,
    StressPeriod,
    WorkDaySummary,
)
from .protocols import (
    CalendarProvider,
    DealsProvider,
    EventsProvider,
    HealthProvider,
    ReceiptProvider,
)

__all__ = [
    "CalendarEvent",
    "CalendarProvider",
    "DailyHealthMetrics",
    "DealRecommendation",
    "DealsProvider",
    "EventCategory",
    "EventSource",
    "EventsProvider",
    "FreeSlot",
    "HealthProvider",
    "PublicEvent",
    "ReceiptProvider",
    "SpendingEntry",
    "StressLevel",
    "StressPeriod",
    "WorkDaySummary",
]
