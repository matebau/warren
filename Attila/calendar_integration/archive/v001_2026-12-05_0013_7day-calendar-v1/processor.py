"""Schedule processing: deduplication, interval union, free slots, and daily nudges."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Sequence

if __package__ and __package__.startswith("Attila."):
    from Attila.shared.models import CalendarEvent, FreeSlot, WorkDaySummary
else:
    try:
        from shared.models import CalendarEvent, FreeSlot, WorkDaySummary
    except ImportError:
        from Attila.shared.models import CalendarEvent, FreeSlot, WorkDaySummary

from .tz_utils import day_bounds, ensure_budapest_dt, get_budapest_tz

WORK_OR_CLASS_CATEGORIES = frozenset({"work", "class", "exam"})
_WHITESPACE_RE = re.compile(r"\s+")


def _normalize_title(title: str) -> str:
    return _WHITESPACE_RE.sub(" ", title.strip().lower())


def _event_richness_score(ev: CalendarEvent) -> tuple[int, int, int]:
    """Higher tuple wins when deduplicating cross-calendar duplicates."""
    return (
        1 if ev.source == "neptun" else 0,
        1 if bool(ev.location.strip()) else 0,
        1 if ev.category != "other" else 0,
    )


def _are_duplicate_events(
    a: CalendarEvent,
    b: CalendarEvent,
    tolerance_seconds: int = 300,
) -> bool:
    """Return True if two events represent the same occurrence across calendars."""
    if a.id == b.id:
        return True
    if a.is_all_day != b.is_all_day:
        return False
    if _normalize_title(a.title) != _normalize_title(b.title):
        return False
    start_diff = abs((a.start - b.start).total_seconds())
    end_diff = abs((a.end - b.end).total_seconds())
    return start_diff <= tolerance_seconds and end_diff <= tolerance_seconds


def deduplicate_events(events: Sequence[CalendarEvent]) -> list[CalendarEvent]:
    """Deduplicate identical or cross-calendar-mirrored events (e.g., Neptun + primary).

    When a duplicate is detected, prefers the Neptun source and richer metadata
    (such as room location).
    """
    deduped: list[CalendarEvent] = []
    for candidate in events:
        replaced = False
        for idx, existing in enumerate(deduped):
            if _are_duplicate_events(existing, candidate):
                if _event_richness_score(candidate) > _event_richness_score(existing):
                    deduped[idx] = candidate
                replaced = True
                break
        if not replaced:
            deduped.append(candidate)

    deduped.sort(key=lambda ev: (ev.start, ev.end, ev.title))
    return deduped


def merge_busy_intervals(
    events: Sequence[CalendarEvent],
    day: date,
    waking_start_hour: int = 8,
    waking_end_hour: int = 22,
) -> list[tuple[datetime, datetime]]:
    """Return sorted, merged busy intervals for ``day`` clipped to waking hours.

    Non-blocking all-day events (``is_all_day=True``) are excluded from busy-hour
    math so reminders/deadlines do not wipe out free time slots.
    """
    tz = get_budapest_tz()
    window_start, window_end = day_bounds(day, waking_start_hour, waking_end_hour, tz)

    clipped: list[tuple[datetime, datetime]] = []
    for ev in events:
        if ev.is_all_day:
            continue
        ev_start = ensure_budapest_dt(ev.start, tz)
        ev_end = ensure_budapest_dt(ev.end, tz)
        c_start = max(ev_start, window_start)
        c_end = min(ev_end, window_end)
        if c_end > c_start:
            clipped.append((c_start, c_end))

    if not clipped:
        return []

    clipped.sort(key=lambda pair: (pair[0], pair[1]))
    merged: list[tuple[datetime, datetime]] = [clipped[0]]
    for start_dt, end_dt in clipped[1:]:
        prev_start, prev_end = merged[-1]
        if start_dt <= prev_end:
            merged[-1] = (prev_start, max(prev_end, end_dt))
        else:
            merged.append((start_dt, end_dt))

    return merged


def compute_free_slots(
    events: Sequence[CalendarEvent],
    day: date,
    waking_start_hour: int = 8,
    waking_end_hour: int = 22,
    min_slot_minutes: int = 30,
) -> list[FreeSlot]:
    """Compute unoccupied waking-hours ``FreeSlot`` windows via interval complement."""
    tz = get_budapest_tz()
    window_start, window_end = day_bounds(day, waking_start_hour, waking_end_hour, tz)
    busy = merge_busy_intervals(
        events=events,
        day=day,
        waking_start_hour=waking_start_hour,
        waking_end_hour=waking_end_hour,
    )

    slots: list[FreeSlot] = []
    cursor = window_start

    for busy_start, busy_end in busy:
        if busy_start > cursor:
            mins = int((busy_start - cursor).total_seconds() // 60)
            if mins >= min_slot_minutes:
                slots.append(
                    FreeSlot(
                        date=day,
                        start=cursor,
                        end=busy_start,
                        duration_minutes=mins,
                    )
                )
        cursor = max(cursor, busy_end)

    if window_end > cursor:
        mins = int((window_end - cursor).total_seconds() // 60)
        if mins >= min_slot_minutes:
            slots.append(
                FreeSlot(
                    date=day,
                    start=cursor,
                    end=window_end,
                    duration_minutes=mins,
                )
            )

    return slots


def _format_duration_short(minutes: int) -> str:
    hours, rem = divmod(minutes, 60)
    if hours and rem:
        return f"{hours}h {rem}m"
    if hours:
        return f"{hours}h"
    return f"{rem}m"


def _build_nudge_hint(
    day: date,
    total_busy_minutes: int,
    is_long_workday: bool,
    day_events: Sequence[CalendarEvent],
    free_slots: Sequence[FreeSlot],
    busy_intervals: Sequence[tuple[datetime, datetime]],
) -> str:
    """Generate a finance/habit nudge hint tailored to the day's workload."""
    busy_hours = total_busy_minutes / 60.0
    has_exam = any(ev.category == "exam" for ev in day_events)
    best_slot = max(free_slots, key=lambda s: s.duration_minutes, default=None)

    if is_long_workday and has_exam:
        return (
            f"High-load exam day ({busy_hours:.1f}h busy) - high fatigue & "
            "impulse-delivery risk. Prep food early and avoid stress spending."
        )

    if is_long_workday:
        last_end = busy_intervals[-1][1].strftime("%H:%M") if busy_intervals else "evening"
        return (
            f"Long workday ({busy_hours:.1f}h busy) - watch out for impulse food "
            f"delivery or treats after {last_end}. Stick to your planned budget."
        )

    is_weekend = day.weekday() >= 5
    if best_slot and best_slot.duration_minutes >= 240:
        slot_range = (
            f"{best_slot.start.strftime('%H:%M')}-{best_slot.end.strftime('%H:%M')}"
        )
        dur = _format_duration_short(best_slot.duration_minutes)
        if is_weekend:
            return (
                f"Wide weekend free window ({slot_range}, {dur}) - great time for "
                "Arfigyelo grocery deals, batch cooking, or a free local event."
            )
        return (
            f"Big free window ({slot_range}, {dur}) - ideal for budget-friendly "
            "grocery shopping or an affordable afternoon program."
        )

    if best_slot and best_slot.duration_minutes >= 90:
        slot_range = (
            f"{best_slot.start.strftime('%H:%M')}-{best_slot.end.strftime('%H:%M')}"
        )
        dur = _format_duration_short(best_slot.duration_minutes)
        return (
            f"Balanced day ({busy_hours:.1f}h busy) - use the {dur} free window "
            f"({slot_range}) for planned shopping or cooking instead of takeout."
        )

    return (
        f"Moderate schedule ({busy_hours:.1f}h busy) - keep spending intentional "
        "around short transitions."
    )


def build_week_summaries(
    events: Sequence[CalendarEvent],
    start_date: date,
    days: int = 7,
    long_day_threshold_minutes: int = 480,
    waking_start_hour: int = 8,
    waking_end_hour: int = 22,
    min_slot_minutes: int = 30,
) -> list[WorkDaySummary]:
    """Build daily ``WorkDaySummary`` objects across ``days`` starting at ``start_date``."""
    tz = get_budapest_tz()
    unique_events = deduplicate_events(events)
    summaries: list[WorkDaySummary] = []

    for offset in range(days):
        current_day = start_date + timedelta(days=offset)
        day_start, day_end = day_bounds(current_day, 0, 24, tz)

        day_events = [
            ev
            for ev in unique_events
            if ensure_budapest_dt(ev.end, tz) > day_start
            and ensure_budapest_dt(ev.start, tz) < day_end
        ]

        busy_intervals = merge_busy_intervals(
            events=day_events,
            day=current_day,
            waking_start_hour=waking_start_hour,
            waking_end_hour=waking_end_hour,
        )
        total_busy_minutes = sum(
            int((end_dt - start_dt).total_seconds() // 60)
            for start_dt, end_dt in busy_intervals
        )

        work_class_events = [
            ev for ev in day_events if ev.category in WORK_OR_CLASS_CATEGORIES
        ]
        work_class_intervals = merge_busy_intervals(
            events=work_class_events,
            day=current_day,
            waking_start_hour=waking_start_hour,
            waking_end_hour=waking_end_hour,
        )
        work_or_class_minutes = sum(
            int((end_dt - start_dt).total_seconds() // 60)
            for start_dt, end_dt in work_class_intervals
        )

        is_long_workday = total_busy_minutes >= long_day_threshold_minutes
        free_slots = compute_free_slots(
            events=day_events,
            day=current_day,
            waking_start_hour=waking_start_hour,
            waking_end_hour=waking_end_hour,
            min_slot_minutes=min_slot_minutes,
        )

        nudge_hint = _build_nudge_hint(
            day=current_day,
            total_busy_minutes=total_busy_minutes,
            is_long_workday=is_long_workday,
            day_events=day_events,
            free_slots=free_slots,
            busy_intervals=busy_intervals,
        )

        summaries.append(
            WorkDaySummary(
                date=current_day,
                total_busy_minutes=total_busy_minutes,
                work_or_class_minutes=work_or_class_minutes,
                is_long_workday=is_long_workday,
                events=day_events,
                free_slots=free_slots,
                nudge_hint=nudge_hint,
            )
        )

    return summaries
