"""Warren Calendar Integration (v002 checkpoint candidate package)."""

if __package__ and __package__.startswith("Attila."):
    from Attila.shared.models import StressLevel, StressPeriod
else:
    try:
        from shared.models import StressLevel, StressPeriod
    except ImportError:
        from Attila.shared.models import StressLevel, StressPeriod

from .google_client import GoogleCalendarProvider
from .mock_provider import MockCalendarProvider
from .parser import (
    classify_category,
    classify_source,
    parse_google_event,
    parse_google_events_payload,
)
from .processor import (
    build_week_summaries,
    compute_free_slots,
    deduplicate_events,
    detect_stress_periods,
    merge_busy_intervals,
)
from .repository import CalendarRepository
from .service import CalendarService
from .tz_utils import day_bounds, ensure_budapest_dt, get_budapest_tz, parse_iso_datetime
from .visualizer import generate_html_preview, render_terminal_report

__all__ = [
    "CalendarRepository",
    "CalendarService",
    "GoogleCalendarProvider",
    "MockCalendarProvider",
    "StressLevel",
    "StressPeriod",
    "build_week_summaries",
    "classify_category",
    "classify_source",
    "compute_free_slots",
    "day_bounds",
    "deduplicate_events",
    "detect_stress_periods",
    "ensure_budapest_dt",
    "generate_html_preview",
    "get_budapest_tz",
    "merge_busy_intervals",
    "parse_google_event",
    "parse_google_events_payload",
    "parse_iso_datetime",
    "render_terminal_report",
]
