"""Offline mock CalendarProvider backed by Google Calendar API v3 JSON fixtures.

Reads ``Attila/calendar_integration/mock_data/google_calendars.json`` and
``google_events.json`` through the shared ``parser.py`` so offline mode exercises
the exact same parsing pipeline as live Google Calendar sync.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Optional, Sequence

if __package__ and __package__.startswith("Attila."):
    from Attila.shared.models import CalendarEvent
else:
    try:
        from shared.models import CalendarEvent
    except ImportError:
        from Attila.shared.models import CalendarEvent

from .parser import parse_google_events_payload
from .tz_utils import ensure_budapest_dt, get_budapest_tz

_THIS_DIR = Path(__file__).resolve().parent
DEFAULT_MOCK_DATA_DIR = (
    _THIS_DIR / "mock_data"
    if (_THIS_DIR / "mock_data").is_dir()
    else _THIS_DIR.parent / "mock_data"
)


class MockCalendarProvider:
    """Implements ``CalendarProvider`` using local mock Google Calendar JSON."""

    def __init__(self, mock_data_dir: Optional[Path | str] = None) -> None:
        self.mock_data_dir = (
            Path(mock_data_dir) if mock_data_dir is not None else DEFAULT_MOCK_DATA_DIR
        )
        self._calendars_file = self.mock_data_dir / "google_calendars.json"
        self._events_file = self.mock_data_dir / "google_events.json"

    def list_calendars(self) -> list[dict[str, Any]]:
        """Return mock calendars in Google Calendar ``calendarList`` item format."""
        with self._calendars_file.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        items = data.get("items", [])
        return [item for item in items if isinstance(item, dict)]

    def fetch_events(
        self,
        start: datetime,
        end: datetime,
        calendar_ids: Optional[Sequence[str]] = None,
    ) -> list[CalendarEvent]:
        """Parse mock Google/Neptun events overlapping ``[start, end)``."""
        tz = get_budapest_tz()
        range_start = ensure_budapest_dt(start, tz)
        range_end = ensure_budapest_dt(end, tz)

        calendars = self.list_calendars()
        cal_name_map = {
            str(cal["id"]): str(cal.get("summary") or cal["id"])
            for cal in calendars
            if "id" in cal
        }

        if calendar_ids is not None:
            selected_ids = set(calendar_ids)
        else:
            selected_ids = {
                str(cal["id"])
                for cal in calendars
                if cal.get("selected", True) or cal.get("primary", False)
            }

        with self._events_file.open("r", encoding="utf-8") as fh:
            raw_payload = json.load(fh)

        calendars_map = raw_payload.get("calendars", {})
        collected: list[CalendarEvent] = []

        for cal_id, payload in calendars_map.items():
            if selected_ids and cal_id not in selected_ids:
                continue
            if not isinstance(payload, dict):
                continue
            cal_name = cal_name_map.get(cal_id, str(payload.get("summary") or cal_id))
            parsed = parse_google_events_payload(
                payload=payload,
                calendar_id=cal_id,
                calendar_name=cal_name,
                tz=tz,
            )
            for ev in parsed:
                if ev.end > range_start and ev.start < range_end:
                    collected.append(ev)

        collected.sort(key=lambda ev: (ev.start, ev.end, ev.title))
        return collected
