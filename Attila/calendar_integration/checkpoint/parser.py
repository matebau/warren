"""Shared parser converting Google Calendar API v3 JSON items into CalendarEvent.

Used identically by both ``MockCalendarProvider`` (reading mock_data JSON) and
``GoogleCalendarProvider`` (live Google Calendar API v3 responses) so parsing,
source classification, and category inference stay 100% consistent.
"""

from __future__ import annotations

import hashlib
import re
from datetime import tzinfo
from typing import Any, Optional

if __package__ and __package__.startswith("Attila."):
    from Attila.shared.models import CalendarEvent, EventCategory, EventSource
else:
    try:
        from shared.models import CalendarEvent, EventCategory, EventSource
    except ImportError:
        from Attila.shared.models import CalendarEvent, EventCategory, EventSource

from .tz_utils import get_budapest_tz, parse_iso_datetime

# Keyword patterns for Hungarian & English student/work event classification
_EXAM_PATTERNS = (
    re.compile(r"\bzh\b", re.IGNORECASE),
    re.compile(r"zárthelyi", re.IGNORECASE),
    re.compile(r"vizsga(?!időszak|jelentkezés|felkészülés)", re.IGNORECASE),
    re.compile(r"kollokvium", re.IGNORECASE),
    re.compile(r"szigorlat", re.IGNORECASE),
    re.compile(r"\bexam\b", re.IGNORECASE),
    re.compile(r"\bmidterm\b", re.IGNORECASE),
    re.compile(r"\bteszt\b", re.IGNORECASE),
)

_WORK_KEYWORDS = (
    "diákmunka",
    "munka",
    "kutatócsoport",
    "konzultáció",
    "műszak",
    "adatfeldolgozás",
    "iroda",
    "shift",
    "work",
    "meeting",
    "standup",
    "intern",
)

_CLASS_KEYWORDS = (
    "előadás",
    "labor",
    "szeminárium",
    "gyakorlat",
    "kurzus",
    "tanulás",
    "felkészülés",
    "tételkidolgozás",
    "feladatmegoldás",
    "könyvtár",
    "lecture",
    "seminar",
    "tutorial",
)

_PERSONAL_KEYWORDS = (
    "edzés",
    "futás",
    "konditerem",
    "sport",
    "túra",
    "séta",
    "ebéd",
    "vacsora",
    "kávé",
    "főzés",
    "társasjáték",
    "család",
    "barát",
    "karácsony",
    "szenteste",
    "ünnep",
    "mozi",
    "orvos",
    "bevásárlás",
    "határidő",
    "ösztöndíj",
    "nyújtás",
    "emlékeztető",
    "ellenőrzés",
    "pihenés",
    "gym",
    "run",
    "lunch",
    "dinner",
)


def classify_source(
    calendar_id: str,
    calendar_name: str,
    default_source: EventSource = "google",
) -> EventSource:
    """Classify event source: 'neptun' if calendar id/name contains 'neptun'."""
    combined = f"{calendar_id} {calendar_name}".lower()
    if "neptun" in combined:
        return "neptun"
    return default_source


def classify_category(
    title: str,
    description: str = "",
    source: EventSource = "google",
) -> EventCategory:
    """Auto-classify an event into exam / class / work / personal / other."""
    title_lower = title.lower()
    haystack = f"{title} {description}".lower()

    # Match exam patterns on title only so study prep or post-exam dinners
    # mentioning an exam in their description are not misclassified as exams.
    if any(pattern.search(title_lower) for pattern in _EXAM_PATTERNS):
        return "exam"

    if any(kw in haystack for kw in _WORK_KEYWORDS):
        return "work"

    if any(kw in title_lower for kw in _CLASS_KEYWORDS):
        return "class"

    if source == "neptun":
        return "class"

    if any(kw in haystack for kw in _PERSONAL_KEYWORDS):
        return "personal"

    if any(kw in haystack for kw in _CLASS_KEYWORDS):
        return "class"

    return "other"


def _fallback_event_id(calendar_id: str, title: str, start_raw: str) -> str:
    digest = hashlib.sha1(
        f"{calendar_id}|{title}|{start_raw}".encode("utf-8")
    ).hexdigest()[:12]
    return f"evt_{digest}"


def parse_google_event(
    item: dict[str, Any],
    calendar_id: str = "primary",
    calendar_name: str = "Primary",
    tz: Optional[tzinfo] = None,
    default_source: EventSource = "google",
) -> Optional[CalendarEvent]:
    """Convert one Google Calendar API v3 event dict into a CalendarEvent.

    Returns ``None`` for cancelled or malformed items lacking valid start/end.
    """
    if item.get("status") == "cancelled":
        return None

    start_obj = item.get("start") or {}
    end_obj = item.get("end") or {}
    target_tz = tz or get_budapest_tz()

    is_all_day = "date" in start_obj and "dateTime" not in start_obj
    if is_all_day:
        start_raw = start_obj.get("date", "")
        end_raw = end_obj.get("date", "")
    else:
        start_raw = start_obj.get("dateTime", "")
        end_raw = end_obj.get("dateTime", "")

    if not start_raw or not end_raw:
        return None

    start_dt = parse_iso_datetime(start_raw, default_tz=target_tz)
    end_dt = parse_iso_datetime(end_raw, default_tz=target_tz)

    if end_dt <= start_dt:
        return None

    title = str(item.get("summary") or "(Cím nélküli esemény)").strip()
    description = str(item.get("description") or "").strip()
    location = str(item.get("location") or "").strip()
    event_id = str(item.get("id") or _fallback_event_id(calendar_id, title, start_raw))

    source = classify_source(
        calendar_id=calendar_id,
        calendar_name=calendar_name,
        default_source=default_source,
    )
    category = classify_category(title=title, description=description, source=source)

    return CalendarEvent(
        id=event_id,
        title=title,
        start=start_dt,
        end=end_dt,
        is_all_day=is_all_day,
        source=source,
        calendar_name=calendar_name,
        category=category,
        location=location,
    )


def parse_google_events_payload(
    payload: dict[str, Any],
    calendar_id: str = "primary",
    calendar_name: Optional[str] = None,
    tz: Optional[tzinfo] = None,
    default_source: EventSource = "google",
) -> list[CalendarEvent]:
    """Parse a Google Calendar API v3 ``events.list`` payload into CalendarEvents."""
    resolved_name = calendar_name or str(payload.get("summary") or calendar_id)
    events: list[CalendarEvent] = []
    for item in payload.get("items", []):
        if not isinstance(item, dict):
            continue
        parsed = parse_google_event(
            item=item,
            calendar_id=calendar_id,
            calendar_name=resolved_name,
            tz=tz,
            default_source=default_source,
        )
        if parsed is not None:
            events.append(parsed)
    return events
