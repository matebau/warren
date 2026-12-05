"""Clean plug-in adapter sockets for Warren's Flet UI.

Teammate modules (receipts OCR, Health Connect, Arfigyelo, public events,
or live Gemini AI coach) plug in here in ~10 lines without touching any
Flet UI view file.
"""

from __future__ import annotations

from .calendar_adapter import CalendarAdapter, CalendarLoadResult
from .coach_adapter import (
    CoachContext,
    CoachProvider,
    CoachReply,
    MockCoachProvider,
    build_compact_context,
)
from .deals_adapter import CsvDealsAdapter, DealRouteInfo
from .events_adapter import CsvEventsAdapter, MatchedPublicEvent
from .health_adapter import CsvHealthAdapter
from .planner_store import FinancialPlan, FixedBill, PlannerStore
from .profile_store import ProfileStore, UserProfile
from .receipts_adapter import CsvReceiptsAdapter

__all__ = [
    "CalendarAdapter",
    "CalendarLoadResult",
    "CoachContext",
    "CoachProvider",
    "CoachReply",
    "CsvDealsAdapter",
    "CsvEventsAdapter",
    "CsvHealthAdapter",
    "CsvReceiptsAdapter",
    "DealRouteInfo",
    "FinancialPlan",
    "FixedBill",
    "MatchedPublicEvent",
    "MockCoachProvider",
    "PlannerStore",
    "ProfileStore",
    "UserProfile",
    "build_compact_context",
]
