"""Schedule processing: deduplication, interval union, free slots, stress & nudges."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Sequence

if __package__ and __package__.startswith("Attila."):
    from Attila.shared.models import (
        CalendarEvent,
        FreeSlot,
        StressLevel,
        StressPeriod,
        WorkDaySummary,
    )
else:
    try:
        from shared.models import (
            CalendarEvent,
            FreeSlot,
            StressLevel,
            StressPeriod,
            WorkDaySummary,
        )
    except ImportError:
        from Attila.shared.models import (
            CalendarEvent,
            FreeSlot,
            StressLevel,
            StressPeriod,
            WorkDaySummary,
        )

from .tz_utils import day_bounds, ensure_budapest_dt, get_budapest_tz

WORK_OR_CLASS_CATEGORIES = frozenset({"work", "class", "exam"})
HEAVY_DAY_THRESHOLD_MINUTES = 420  # 7h busy or an exam counts toward heavy-day streak
_WHITESPACE_RE = re.compile(r"\s+")
_MAJOR_EXAM_RE = re.compile(r"vizsga|kollokvium|szigorlat", re.IGNORECASE)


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


def _stress_level_from_score(score: int) -> StressLevel:
    if score >= 75:
        return "critical"
    if score >= 55:
        return "high"
    if score >= 30:
        return "moderate"
    return "low"


def _compute_evening_free_minutes(
    busy_intervals: Sequence[tuple[datetime, datetime]],
    day: date,
    waking_end_hour: int = 22,
) -> int:
    """Compute unoccupied minutes in the evening wind-down window (18:00..waking_end)."""
    evening_start_hour = min(18, waking_end_hour)
    if waking_end_hour <= evening_start_hour:
        return 0
    tz = get_budapest_tz()
    ev_start, ev_end = day_bounds(day, evening_start_hour, waking_end_hour, tz)
    total_evening = int((ev_end - ev_start).total_seconds() // 60)
    busy_evening = 0
    for b_start, b_end in busy_intervals:
        o_start = max(b_start, ev_start)
        o_end = min(b_end, ev_end)
        if o_end > o_start:
            busy_evening += int((o_end - o_start).total_seconds() // 60)
    return max(0, total_evening - busy_evening)


def _compute_stress_score(
    total_busy_minutes: int,
    exam_count_today: int,
    upcoming_exams_3d: int,
    consecutive_heavy_days: int,
    total_free_minutes: int,
    evening_free_minutes: int,
) -> int:
    """Compute a transparent 0..100 daily schedule stress score.

    Component breakdown (max 100 pts):
      1. Busy hours load (0-45 pts): ramps linearly from 2h (0 pts) to 10h+ (45 pts).
      2. Exam pressure (0-30 pts): +20 per exam today, +10 per exam in next 2 days.
      3. Fatigue streak (0-15 pts): +4 pts per consecutive heavy day past day 1.
      4. Scarce free time (0-10 pts): up to +6 pts if total free < 3h,
         plus up to +4 pts if evening (18:00-22:00) free < 2h.
    """
    busy_pts = min(45.0, max(0.0, (total_busy_minutes - 120.0) / 480.0 * 45.0))

    future_exams = max(0, upcoming_exams_3d - exam_count_today)
    exam_pts = min(30.0, (exam_count_today * 20.0) + (future_exams * 10.0))

    streak_pts = min(15.0, max(0, consecutive_heavy_days - 1) * 4.0)

    daily_free_pen = (
        min(6.0, ((180.0 - total_free_minutes) / 180.0) * 6.0)
        if total_free_minutes < 180
        else 0.0
    )
    evening_free_pen = (
        min(4.0, ((120.0 - evening_free_minutes) / 120.0) * 4.0)
        if evening_free_minutes < 120
        else 0.0
    )
    free_pts = min(10.0, daily_free_pen + evening_free_pen)

    raw_total = busy_pts + exam_pts + streak_pts + free_pts
    return int(round(max(0.0, min(100.0, raw_total))))


def _build_nudge_hint(
    day: date,
    total_busy_minutes: int,
    is_long_workday: bool,
    day_events: Sequence[CalendarEvent],
    free_slots: Sequence[FreeSlot],
    busy_intervals: Sequence[tuple[datetime, datetime]],
    *,
    stress_score: int = 0,
    stress_level: StressLevel = "low",
    consecutive_heavy_days: int = 0,
    upcoming_exams_3d: int = 0,
    phase_hint: str = "normal",
) -> str:
    """Generate a stress-aware finance & habit nudge tailored to the day's load."""
    busy_hours = total_busy_minutes / 60.0
    has_exam = any(ev.category == "exam" for ev in day_events)
    best_slot = max(free_slots, key=lambda s: s.duration_minutes, default=None)
    last_end = busy_intervals[-1][1].strftime("%H:%M") if busy_intervals else "evening"

    if stress_level == "critical":
        streak_txt = (
            f"day {consecutive_heavy_days} heavy streak"
            if consecutive_heavy_days >= 2
            else "peak exam/study load"
        )
        return (
            f"CRITICAL stress ({stress_score}/100, {busy_hours:.1f}h busy, {streak_txt}) - "
            "peak risk for mindset-driven comfort spending (extra chocolate, snacks, or "
            f"late-night food delivery after {last_end}). Pre-pack affordable meals & cap impulse treats."
        )

    if stress_level == "high" and consecutive_heavy_days >= 3:
        return (
            f"HIGH stress streak ({stress_score}/100, {consecutive_heavy_days} heavy days in a row) - "
            "fatigue drives comfort purchases like extra chocolate or unplanned takeout. "
            "Keep a budget-friendly snack ready and pause before evening delivery orders."
        )

    if is_long_workday and has_exam:
        return (
            f"High-load exam day ({busy_hours:.1f}h busy, stress {stress_score}/100) - "
            "high fatigue & comfort-treat risk. Prep food early and avoid stress spending."
        )

    if stress_level == "high" and upcoming_exams_3d > 0:
        return (
            f"Elevated exam crunch ({stress_score}/100, {upcoming_exams_3d} exam(s) within 3 days) - "
            "high risk of convenience snacks or delivery; batch-prep simple meals to protect your budget."
        )

    if is_long_workday:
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
        if phase_hint == "recovery":
            return (
                f"Post-exam recovery window ({slot_range}, {dur} free) - ideal time to browse "
                "Arfigyelo grocery deals, cook at home, or enjoy a free local event."
            )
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


def _derive_phase_hints(
    day_records: Sequence[dict],
) -> list[str]:
    """Derive rolling phase hints ('normal', 'crunch', 'exam_period', 'recovery')."""
    n = len(day_records)
    hints: list[str] = []

    for idx, rec in enumerate(day_records):
        lo = max(0, idx - 3)
        hi = min(n, idx + 4)
        window = day_records[lo:hi]

        window_exams = sum(r["exam_count"] for r in window)
        window_major_exams = sum(r["major_exam_count"] for r in window)
        window_avg_busy = sum(r["total_busy_minutes"] for r in window) / float(len(window))
        window_high_days = sum(1 for r in window if r["stress_score"] >= 55)

        if (
            (window_major_exams >= 1 and (window_exams >= 2 or window_avg_busy >= 420 or rec["stress_score"] >= 55))
            or rec["stress_score"] >= 75
            or (window_exams >= 2 and window_avg_busy >= 480)
        ):
            hints.append("exam_period")
        elif (
            window_exams >= 1
            or window_high_days >= 2
            or rec["stress_score"] >= 55
        ):
            hints.append("crunch")
        elif (
            window_exams == 0
            and window_avg_busy <= 210
            and rec["total_busy_minutes"] <= 240
        ):
            hints.append("recovery")
        else:
            hints.append("normal")

    return hints


def build_week_summaries(
    events: Sequence[CalendarEvent],
    start_date: date,
    days: int = 7,
    long_day_threshold_minutes: int = 480,
    waking_start_hour: int = 8,
    waking_end_hour: int = 22,
    min_slot_minutes: int = 30,
) -> list[WorkDaySummary]:
    """Build daily ``WorkDaySummary`` objects with rolling stress metrics."""
    if days <= 0:
        return []

    tz = get_budapest_tz()
    unique_events = deduplicate_events(events)

    # Pre-index exam counts per date (including +2 lookahead days if present in events)
    exam_count_by_date: dict[date, int] = {}
    for offset in range(days + 2):
        d = start_date + timedelta(days=offset)
        d_start, d_end = day_bounds(d, 0, 24, tz)
        count = sum(
            1
            for ev in unique_events
            if ev.category == "exam"
            and ensure_budapest_dt(ev.end, tz) > d_start
            and ensure_budapest_dt(ev.start, tz) < d_end
        )
        exam_count_by_date[d] = count

    # Pass 1: per-day intervals, free slots, rolling streak, and stress scores
    day_records: list[dict] = []
    heavy_streak = 0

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
        total_free_minutes = sum(s.duration_minutes for s in free_slots)
        evening_free_minutes = _compute_evening_free_minutes(
            busy_intervals=busy_intervals,
            day=current_day,
            waking_end_hour=waking_end_hour,
        )

        exam_events_today = [ev for ev in day_events if ev.category == "exam"]
        exam_count_today = len(exam_events_today)
        major_exam_count = sum(
            1 for ev in exam_events_today if _MAJOR_EXAM_RE.search(ev.title)
        )
        upcoming_exams_3d = sum(
            exam_count_by_date.get(current_day + timedelta(days=delta), 0)
            for delta in (0, 1, 2)
        )

        if total_busy_minutes >= HEAVY_DAY_THRESHOLD_MINUTES or exam_count_today > 0:
            heavy_streak += 1
        else:
            heavy_streak = 0

        stress_score = _compute_stress_score(
            total_busy_minutes=total_busy_minutes,
            exam_count_today=exam_count_today,
            upcoming_exams_3d=upcoming_exams_3d,
            consecutive_heavy_days=heavy_streak,
            total_free_minutes=total_free_minutes,
            evening_free_minutes=evening_free_minutes,
        )
        stress_level = _stress_level_from_score(stress_score)

        day_records.append(
            {
                "date": current_day,
                "day_events": day_events,
                "busy_intervals": busy_intervals,
                "total_busy_minutes": total_busy_minutes,
                "work_or_class_minutes": work_or_class_minutes,
                "is_long_workday": is_long_workday,
                "free_slots": free_slots,
                "exam_count": exam_count_today,
                "major_exam_count": major_exam_count,
                "upcoming_exams_3d": upcoming_exams_3d,
                "consecutive_heavy_days": heavy_streak,
                "stress_score": stress_score,
                "stress_level": stress_level,
            }
        )

    # Pass 2: rolling phase hints and stress-aware habit nudges
    phase_hints = _derive_phase_hints(day_records)
    summaries: list[WorkDaySummary] = []

    for rec, phase_hint in zip(day_records, phase_hints):
        nudge_hint = _build_nudge_hint(
            day=rec["date"],
            total_busy_minutes=rec["total_busy_minutes"],
            is_long_workday=rec["is_long_workday"],
            day_events=rec["day_events"],
            free_slots=rec["free_slots"],
            busy_intervals=rec["busy_intervals"],
            stress_score=rec["stress_score"],
            stress_level=rec["stress_level"],
            consecutive_heavy_days=rec["consecutive_heavy_days"],
            upcoming_exams_3d=rec["upcoming_exams_3d"],
            phase_hint=phase_hint,
        )
        summaries.append(
            WorkDaySummary(
                date=rec["date"],
                total_busy_minutes=rec["total_busy_minutes"],
                work_or_class_minutes=rec["work_or_class_minutes"],
                is_long_workday=rec["is_long_workday"],
                events=rec["day_events"],
                free_slots=rec["free_slots"],
                nudge_hint=nudge_hint,
                stress_score=rec["stress_score"],
                stress_level=rec["stress_level"],
                consecutive_heavy_days=rec["consecutive_heavy_days"],
                upcoming_exams_3d=rec["upcoming_exams_3d"],
                phase_hint=phase_hint,
            )
        )

    return summaries


def detect_stress_periods(
    summaries: Sequence[WorkDaySummary],
    min_score: int = 55,
    min_days: int = 2,
) -> list[StressPeriod]:
    """Group consecutive high/critical stress days into named ``StressPeriod`` spans.

    Designed for Warren's behavioral finance AI agent to correlate multi-day
    academic/work burnout streaks against comfort spending (e.g. extra chocolate,
    impulse food delivery) and health metrics.
    """
    if not summaries:
        return []

    ordered = sorted(summaries, key=lambda s: s.date)
    runs: list[list[WorkDaySummary]] = []
    current_run: list[WorkDaySummary] = []

    for summary in ordered:
        if summary.stress_score >= min_score:
            if current_run and (summary.date - current_run[-1].date).days == 1:
                current_run.append(summary)
            else:
                if current_run:
                    runs.append(current_run)
                current_run = [summary]
        else:
            if current_run:
                runs.append(current_run)
                current_run = []
    if current_run:
        runs.append(current_run)

    periods: list[StressPeriod] = []
    for run in runs:
        if len(run) < min_days:
            continue

        peak_score = max(s.stress_score for s in run)
        avg_score = round(sum(s.stress_score for s in run) / float(len(run)), 1)
        level = _stress_level_from_score(peak_score)
        exam_events = [ev for s in run for ev in s.events if ev.category == "exam"]
        exam_count = len(exam_events)
        avg_busy_h = (
            sum(s.total_busy_minutes for s in run) / float(len(run)) / 60.0
        )

        has_major_exam = any(_MAJOR_EXAM_RE.search(ev.title) for ev in exam_events)
        if has_major_exam or peak_score >= 75:
            label = "Exam Period Surge"
            risk_msg = (
                "High probability of mindset-driven comfort purchases "
                "(extra chocolate, snacks, late-night food delivery)."
            )
        elif exam_count > 0:
            label = "Midterm / ZH Crunch"
            risk_msg = (
                "Elevated convenience-spending and impulse-treat risk during "
                "late study evenings."
            )
        else:
            label = "Heavy Workload Streak"
            risk_msg = (
                "Consecutive long work/study days raise takeout and impulse-spend risk."
            )

        exam_clause = f"{exam_count} exam(s)" if exam_count else "heavy schedule load"
        summary_note = (
            f"{label} ({len(run)}d, avg {avg_busy_h:.1f}h/day busy, {exam_clause}). "
            f"{risk_msg}"
        )

        periods.append(
            StressPeriod(
                start_date=run[0].date,
                end_date=run[-1].date,
                peak_stress_score=peak_score,
                avg_stress_score=avg_score,
                stress_level=level,
                exam_count=exam_count,
                summary_note=summary_note,
            )
        )

    return periods
