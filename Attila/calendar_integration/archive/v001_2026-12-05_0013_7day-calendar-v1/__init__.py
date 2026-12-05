"""Warren Calendar Integration (checkpoint candidate package)."""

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
    merge_busy_intervals,
)
from .repository import CalendarRepository
from .tz_utils import day_bounds, ensure_budapest_dt, get_budapest_tz, parse_iso_datetime
from .visualizer import generate_html_preview, render_terminal_report

__all__ = [
    "CalendarRepository",
    "GoogleCalendarProvider",
    "MockCalendarProvider",
    "build_week_summaries",
    "classify_category",
    "classify_source",
    "compute_free_slots",
    "day_bounds",
    "deduplicate_events",
    "ensure_budapest_dt",
    "generate_html_preview",
    "get_budapest_tz",
    "merge_busy_intervals",
    "parse_google_event",
    "parse_google_events_payload",
    "parse_iso_datetime",
    "render_terminal_report",
]
