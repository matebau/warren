"""Terminal ASCII reporter and self-contained HTML timetable visualizer for Warren.

Supports both short 7-day views and multi-week / 60-day behavioral datasets with
stress heatmaps, detected stress-period banners, and interactive week switching —
with strictly zero external CDNs or third-party dependencies.
"""

from __future__ import annotations

import html
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from typing import Sequence

if __package__ and __package__.startswith("Attila."):
    from Attila.shared.models import (
        CalendarEvent,
        FreeSlot,
        StressPeriod,
        WorkDaySummary,
    )
else:
    try:
        from shared.models import (
            CalendarEvent,
            FreeSlot,
            StressPeriod,
            WorkDaySummary,
        )
    except ImportError:
        from Attila.shared.models import (
            CalendarEvent,
            FreeSlot,
            StressPeriod,
            WorkDaySummary,
        )

from .processor import detect_stress_periods, merge_busy_intervals
from .tz_utils import day_bounds, ensure_budapest_dt, get_budapest_tz

_WEEKDAY_SHORT = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_WEEKDAY_HU = ("Hétfő", "Kedd", "Szerda", "Csütörtök", "Péntek", "Szombat", "Vasárnap")
_STRESS_SHORT = {
    "low": "LOW",
    "moderate": "MOD",
    "high": "HIGH",
    "critical": "CRIT",
}
_PHASE_LABELS = {
    "normal": "Normal Semester",
    "crunch": "ZH / Crunch",
    "exam_period": "Exam Period",
    "recovery": "Recovery",
}


def _fmt_minutes(minutes: int) -> str:
    hours, rem = divmod(max(0, minutes), 60)
    if hours and rem:
        return f"{hours}h {rem:02d}m"
    if hours:
        return f"{hours}h 00m"
    return f"{rem}m"


def _fmt_minutes_compact(minutes: int) -> str:
    hours, rem = divmod(max(0, minutes), 60)
    if hours and rem:
        return f"{hours}h {rem}m"
    if hours:
        return f"{hours}h"
    return f"{rem}m"


def _build_hourly_bar(
    summary: WorkDaySummary,
    waking_start_hour: int = 8,
    waking_end_hour: int = 22,
) -> str:
    """Build an ASCII hourly bar ('#' busy, '.' free) from waking_start to waking_end."""
    tz = get_budapest_tz()
    busy = merge_busy_intervals(
        summary.events,
        summary.date,
        waking_start_hour=waking_start_hour,
        waking_end_hour=waking_end_hour,
    )
    chars: list[str] = []
    for hour in range(waking_start_hour, waking_end_hour):
        slot_start, _ = day_bounds(summary.date, hour, hour + 1, tz)
        slot_end = slot_start + timedelta(hours=1)
        overlap_minutes = 0.0
        for b_start, b_end in busy:
            o_start = max(b_start, slot_start)
            o_end = min(b_end, slot_end)
            if o_end > o_start:
                overlap_minutes += (o_end - o_start).total_seconds() / 60.0
        chars.append("#" if overlap_minutes >= 15.0 else ".")
    return "".join(chars)


def _find_best_free_slot(summaries: Sequence[WorkDaySummary]) -> FreeSlot | None:
    best: FreeSlot | None = None
    for summary in summaries:
        for slot in summary.free_slots:
            if best is None or slot.duration_minutes > best.duration_minutes:
                best = slot
    return best


def _top_free_slots(
    summaries: Sequence[WorkDaySummary],
    limit: int = 5,
) -> list[FreeSlot]:
    all_slots = [slot for summary in summaries for slot in summary.free_slots]
    all_slots.sort(key=lambda s: (-s.duration_minutes, s.date, s.start))
    return all_slots[:limit]


def _dominant_phase(week_summaries: Sequence[WorkDaySummary]) -> str:
    counts = Counter(s.phase_hint for s in week_summaries)
    if not counts:
        return "normal"
    return counts.most_common(1)[0][0]


def _render_short_terminal_report(
    summaries: Sequence[WorkDaySummary],
    stress_periods: Sequence[StressPeriod],
    waking_start_hour: int = 8,
    waking_end_hour: int = 22,
) -> str:
    """Crisp per-day ASCII table + daily breakdown for <= 14-day spans."""
    total_events = sum(len(s.events) for s in summaries)
    long_days = sum(1 for s in summaries if s.is_long_workday)
    total_free_minutes = sum(s.total_free_minutes for s in summaries)
    best_slot = _find_best_free_slot(summaries)
    n_days = len(summaries)

    hour_count = waking_end_hour - waking_start_hour
    timeline_header = f"{waking_start_hour:02d}..{waking_end_hour:02d}".ljust(hour_count)
    sep = (
        "+------------+-----+-----+---------+---------+---------+----------+----------+-"
        + ("-" * hour_count)
        + "-+"
    )

    lines: list[str] = [
        "=" * len(sep),
        f" WARREN CALENDAR INTEGRATION - {n_days}-DAY SCHEDULE REPORT (Europe/Budapest)",
        "=" * len(sep),
        (
            f" Total Events: {total_events} | Long Days (>=8h): {long_days} | "
            f"Stress Periods: {len(stress_periods)} | "
            f"Total Free: {_fmt_minutes_compact(total_free_minutes)}"
        ),
    ]

    if best_slot is not None:
        best_day_name = _WEEKDAY_SHORT[best_slot.date.weekday()]
        lines.append(
            f" Best Free Window: {best_slot.date.isoformat()} ({best_day_name}) "
            f"{best_slot.start.strftime('%H:%M')}-{best_slot.end.strftime('%H:%M')} "
            f"({_fmt_minutes_compact(best_slot.duration_minutes)})"
        )

    lines.extend(
        [
            " Timeline Legend: '#' = Busy hour   '.' = Free hour",
            sep,
            (
                f"| {'Date':<10} | {'Day':<3} | {'Evt':>3} | {'Busy':>7} | "
                f"{'Work/Cl':>7} | {'Free':>7} | {'LongDay':<8} | {'Stress':<8} | "
                f"{timeline_header} |"
            ),
            sep,
        ]
    )

    for summary in summaries:
        day_abbr = _WEEKDAY_SHORT[summary.date.weekday()]
        busy_str = _fmt_minutes_compact(summary.total_busy_minutes)
        wc_str = _fmt_minutes_compact(summary.work_or_class_minutes)
        free_str = _fmt_minutes_compact(summary.total_free_minutes)
        long_flag = "YES (!)" if summary.is_long_workday else "no"
        stress_str = f"{summary.stress_score:>3} {_STRESS_SHORT.get(summary.stress_level, 'LOW'):<4}"
        bar = _build_hourly_bar(summary, waking_start_hour, waking_end_hour)
        lines.append(
            f"| {summary.date.isoformat():<10} | {day_abbr:<3} | "
            f"{len(summary.events):>3} | {busy_str:>7} | {wc_str:>7} | "
            f"{free_str:>7} | {long_flag:<8} | {stress_str:<8} | {bar} |"
        )

    lines.append(sep)

    if stress_periods:
        lines.append("")
        lines.append("DETECTED STRESS PERIODS:")
        for sp in stress_periods:
            lines.append(
                f"  * {sp.start_date.isoformat()} .. {sp.end_date.isoformat()} "
                f"({sp.duration_days}d) | Peak: {sp.peak_stress_score}/100 "
                f"(Avg: {sp.avg_stress_score:.1f}) [{sp.stress_level.upper()}] | "
                f"Exams: {sp.exam_count}"
            )
            if sp.summary_note:
                lines.append(f"    -> {sp.summary_note}")

    lines.append("")
    lines.append("DAILY BREAKDOWN & WARREN HABIT NUDGES:")
    lines.append("-" * len(sep))

    for summary in summaries:
        day_abbr = _WEEKDAY_SHORT[summary.date.weekday()]
        badge = " [LONG DAY]" if summary.is_long_workday else ""
        stress_tag = f" [STRESS {summary.stress_score}/100 {summary.stress_level.upper()}]"
        lines.append(
            f"{summary.date.isoformat()} ({day_abbr}) - "
            f"Busy: {_fmt_minutes(summary.total_busy_minutes)} | "
            f"Free: {_fmt_minutes(summary.total_free_minutes)}{badge}{stress_tag}"
        )
        for ev in summary.events:
            if ev.is_all_day:
                time_part = "ALL-DAY    "
            else:
                time_part = f"{ev.start.strftime('%H:%M')}-{ev.end.strftime('%H:%M')}"
            loc_part = f" @ {ev.location}" if ev.location else ""
            lines.append(
                f"  * [{ev.source.upper():<6} / {ev.category:<8}] "
                f"{time_part}  {ev.title}{loc_part}"
            )
        if summary.free_slots:
            slot_strs = [
                f"{s.start.strftime('%H:%M')}-{s.end.strftime('%H:%M')} "
                f"({_fmt_minutes_compact(s.duration_minutes)})"
                for s in summary.free_slots
            ]
            lines.append("  + Free slots: " + ", ".join(slot_strs))
        lines.append(f"  > Warren nudge: {summary.nudge_hint}")
        lines.append("")

    return "\n".join(lines)


def _render_multiweek_terminal_report(
    summaries: Sequence[WorkDaySummary],
    stress_periods: Sequence[StressPeriod],
) -> str:
    """Multi-week / 60-day ASCII executive report with stress periods & weekly rollup."""
    n_days = len(summaries)
    total_events = sum(len(s.events) for s in summaries)
    neptun_events = sum(1 for s in summaries for ev in s.events if ev.source == "neptun")
    google_events = total_events - neptun_events
    total_exams = sum(1 for s in summaries for ev in s.events if ev.category == "exam")
    long_days = sum(1 for s in summaries if s.is_long_workday)
    high_stress_days = sum(1 for s in summaries if s.stress_score >= 55)
    critical_days = sum(1 for s in summaries if s.stress_score >= 75)
    total_free_minutes = sum(s.total_free_minutes for s in summaries)
    peak_day = max(summaries, key=lambda s: (s.stress_score, s.total_busy_minutes))
    best_slot = _find_best_free_slot(summaries)

    week_sep = (
        "+----+-----------------------+-----------------+-----+------+---------+---------+"
        "-------+---------+--------+"
    )
    width = len(week_sep)

    lines: list[str] = [
        "=" * width,
        (
            f" WARREN CALENDAR INTEGRATION - {n_days}-DAY SCHEDULE & STRESS REPORT "
            f"({summaries[0].date.isoformat()} .. {summaries[-1].date.isoformat()})"
        ),
        "=" * width,
        (
            f" Total Days: {n_days} | Total Events: {total_events} "
            f"(Neptun: {neptun_events}, Google: {google_events}) | Exams: {total_exams}"
        ),
        (
            f" Long Days (>=8h): {long_days} | High/Crit Stress Days: {high_stress_days} "
            f"(Critical: {critical_days}) | Stress Periods: {len(stress_periods)}"
        ),
        (
            f" Total Free: {_fmt_minutes_compact(total_free_minutes)} | "
            f"Peak Stress: {peak_day.stress_score}/100 ({peak_day.stress_level.upper()}) "
            f"on {peak_day.date.isoformat()} ({_WEEKDAY_SHORT[peak_day.date.weekday()]})"
        ),
    ]
    if best_slot is not None:
        lines.append(
            f" Best Free Window: {best_slot.date.isoformat()} "
            f"({_WEEKDAY_SHORT[best_slot.date.weekday()]}) "
            f"{best_slot.start.strftime('%H:%M')}-{best_slot.end.strftime('%H:%M')} "
            f"({_fmt_minutes_compact(best_slot.duration_minutes)})"
        )

    # Section 1: Detected Stress Periods
    lines.append("")
    lines.append("DETECTED STRESS PERIODS (MULTI-DAY HIGH/CRITICAL STREAKS):")
    sp_sep = "+-----------------------+------+------+------+----------+-------+-----------------------------------+"
    lines.append(sp_sep)
    lines.append(
        f"| {'Date Range':<21} | {'Days':>4} | {'Peak':>4} | {'Avg':>4} | "
        f"{'Level':<8} | {'Exams':>5} | {'Behavioral Risk Summary':<33} |"
    )
    lines.append(sp_sep)
    if stress_periods:
        for sp in stress_periods:
            date_rng = f"{sp.start_date.isoformat()}..{sp.end_date.isoformat()}"
            short_note = (
                sp.summary_note[:33]
                if len(sp.summary_note) <= 33
                else sp.summary_note[:30] + "..."
            )
            lines.append(
                f"| {date_rng:<21} | {sp.duration_days:>4} | {sp.peak_stress_score:>4} | "
                f"{sp.avg_stress_score:>4.1f} | {sp.stress_level.upper():<8} | "
                f"{sp.exam_count:>5} | {short_note:<33} |"
            )
    else:
        lines.append(f"| {'No multi-day stress periods detected (threshold >= 55).':<97} |")
    lines.append(sp_sep)
    for idx, sp in enumerate(stress_periods, start=1):
        lines.append(
            f"  [Period {idx}] {sp.start_date.isoformat()} to {sp.end_date.isoformat()}: "
            f"{sp.summary_note}"
        )

    # Section 2: Weekly Rollup Table
    lines.append("")
    lines.append("WEEKLY ROLLUP:")
    lines.append(week_sep)
    lines.append(
        f"| {'Wk':<2} | {'Date Range':<21} | {'Phase':<15} | {'Evt':>3} | "
        f"{'Exam':>4} | {'AvgBusy':>7} | {'AvgFree':>7} | {'LongD':>5} | "
        f"{'PeakStr':>7} | {'AvgStr':>6} |"
    )
    lines.append(week_sep)

    for wk_idx, start_i in enumerate(range(0, n_days, 7), start=1):
        chunk = summaries[start_i : start_i + 7]
        wk_range = f"{chunk[0].date.isoformat()}..{chunk[-1].date.isoformat()}"
        phase = _PHASE_LABELS.get(_dominant_phase(chunk), _dominant_phase(chunk))[:15]
        wk_events = sum(len(s.events) for s in chunk)
        wk_exams = sum(1 for s in chunk for ev in s.events if ev.category == "exam")
        avg_busy_m = int(round(sum(s.total_busy_minutes for s in chunk) / float(len(chunk))))
        avg_free_m = int(round(sum(s.total_free_minutes for s in chunk) / float(len(chunk))))
        wk_long = sum(1 for s in chunk if s.is_long_workday)
        wk_peak = max(s.stress_score for s in chunk)
        wk_avg_str = sum(s.stress_score for s in chunk) / float(len(chunk))
        lines.append(
            f"| W{wk_idx:<1} | {wk_range:<21} | {phase:<15} | {wk_events:>3} | "
            f"{wk_exams:>4} | {_fmt_minutes_compact(avg_busy_m):>7} | "
            f"{_fmt_minutes_compact(avg_free_m):>7} | {wk_long:>5} | "
            f"{wk_peak:>3}/100 | {wk_avg_str:>6.1f} |"
        )
    lines.append(week_sep)

    # Section 3: Top 5 Highest-Stress Days
    top_stress = sorted(
        summaries,
        key=lambda s: (-s.stress_score, -s.total_busy_minutes, s.date),
    )[:5]
    lines.append("")
    lines.append("TOP 5 HIGHEST-STRESS DAYS (COMFORT-SPEND RISK WATCH):")
    lines.append("-" * width)
    for rank, s in enumerate(top_stress, start=1):
        day_abbr = _WEEKDAY_SHORT[s.date.weekday()]
        exams_today = [ev.title for ev in s.events if ev.category == "exam"]
        exam_txt = f" | Exams: {', '.join(exams_today)}" if exams_today else ""
        lines.append(
            f"  {rank}. {s.date.isoformat()} ({day_abbr}) | "
            f"Stress: {s.stress_score}/100 [{s.stress_level.upper()}] | "
            f"Busy: {_fmt_minutes_compact(s.total_busy_minutes)} | "
            f"Streak: {s.consecutive_heavy_days}d{exam_txt}"
        )
        lines.append(f"     > {s.nudge_hint}")

    # Section 4: Top 5 Best Free Windows
    best_windows = _top_free_slots(summaries, limit=5)
    lines.append("")
    lines.append("TOP 5 BEST FREE WINDOWS (ARFIGYELO DEALS & FREE LOCAL EVENTS):")
    lines.append("-" * width)
    for rank, slot in enumerate(best_windows, start=1):
        day_abbr = _WEEKDAY_SHORT[slot.date.weekday()]
        lines.append(
            f"  {rank}. {slot.date.isoformat()} ({day_abbr}) "
            f"{slot.start.strftime('%H:%M')}-{slot.end.strftime('%H:%M')} "
            f"({_fmt_minutes_compact(slot.duration_minutes)} free)"
        )

    return "\n".join(lines)


def render_terminal_report(
    summaries: Sequence[WorkDaySummary],
    waking_start_hour: int = 8,
    waking_end_hour: int = 22,
) -> str:
    """Render an ASCII-safe terminal summary report for both short and 60-day spans."""
    if not summaries:
        return "No schedule data available."

    stress_periods = detect_stress_periods(summaries)
    if len(summaries) > 14:
        return _render_multiweek_terminal_report(summaries, stress_periods)
    return _render_short_terminal_report(
        summaries=summaries,
        stress_periods=stress_periods,
        waking_start_hour=waking_start_hour,
        waking_end_hour=waking_end_hour,
    )


def _layout_overlapping_events(
    timed_events: Sequence[CalendarEvent],
    window_start: datetime,
    window_end: datetime,
) -> list[tuple[CalendarEvent, int, int]]:
    """Assign (event, col_index, total_cols) for clean side-by-side overlap layout."""
    tz = get_budapest_tz()
    visible: list[tuple[CalendarEvent, datetime, datetime]] = []
    for ev in timed_events:
        if ev.is_all_day:
            continue
        s = max(ensure_budapest_dt(ev.start, tz), window_start)
        e = min(ensure_budapest_dt(ev.end, tz), window_end)
        if e > s:
            visible.append((ev, s, e))

    visible.sort(key=lambda item: (item[1], item[2]))
    if not visible:
        return []

    clusters: list[list[tuple[CalendarEvent, datetime, datetime]]] = []
    current_cluster: list[tuple[CalendarEvent, datetime, datetime]] = [visible[0]]
    cluster_end = visible[0][2]

    for item in visible[1:]:
        if item[1] < cluster_end:
            current_cluster.append(item)
            cluster_end = max(cluster_end, item[2])
        else:
            clusters.append(current_cluster)
            current_cluster = [item]
            cluster_end = item[2]
    clusters.append(current_cluster)

    result: list[tuple[CalendarEvent, int, int]] = []
    for cluster in clusters:
        col_ends: list[datetime] = []
        placements: list[tuple[CalendarEvent, int]] = []
        for ev, s, e in cluster:
            placed_col = -1
            for idx, end_time in enumerate(col_ends):
                if s >= end_time:
                    col_ends[idx] = e
                    placed_col = idx
                    break
            if placed_col == -1:
                placed_col = len(col_ends)
                col_ends.append(e)
            placements.append((ev, placed_col))
        total_cols = max(1, len(col_ends))
        for ev, col_idx in placements:
            result.append((ev, col_idx, total_cols))

    return result


def _stress_badge_class(level: str) -> str:
    return f"stress-{level}"


def _build_week_panel_html(
    week_idx: int,
    week_summaries: Sequence[WorkDaySummary],
    waking_start_hour: int,
    waking_end_hour: int,
    time_axis_html: str,
    gridlines_str: str,
    grid_height_px: int,
    is_active: bool,
) -> str:
    """Render one interactive week's timetable grid + daily breakdown cards."""
    tz = get_budapest_tz()
    total_waking_minutes = (waking_end_hour - waking_start_hour) * 60
    col_count = max(1, len(week_summaries))

    day_headers_html: list[str] = []
    day_columns_html: list[str] = []
    day_cards_html: list[str] = []

    for summary in week_summaries:
        date_iso = summary.date.isoformat()
        day_short = _WEEKDAY_SHORT[summary.date.weekday()]
        day_hu = _WEEKDAY_HU[summary.date.weekday()]
        is_weekend = summary.date.weekday() >= 5
        header_classes = ["day-col-header", f"hdr-{summary.stress_level}"]
        if summary.is_long_workday:
            header_classes.append("is-long")
        if is_weekend:
            header_classes.append("is-weekend")

        stress_short = _STRESS_SHORT.get(summary.stress_level, "LOW")
        stress_pill = (
            f'<span class="mini-badge {_stress_badge_class(summary.stress_level)}">'
            f'{stress_short} {summary.stress_score}</span>'
        )

        all_day_events = [ev for ev in summary.events if ev.is_all_day]
        all_day_pills = [
            (
                f'<div class="allday-pill item-block" '
                f'data-source="{html.escape(ev.source)}" '
                f'data-category="{html.escape(ev.category)}" '
                f'data-kind="event" '
                f'title="{html.escape(ev.title)} (All-day)">'
                f'&#9733; {html.escape(ev.title)}</div>'
            )
            for ev in all_day_events
        ]

        day_headers_html.append(
            f'<div class="{" ".join(header_classes)}" data-date="{date_iso}">'
            f'  <div class="day-title-row">'
            f'    <span class="day-name">{html.escape(day_short)}</span>'
            f'    <span class="day-date">{summary.date.strftime("%m.%d")}</span>'
            f'  </div>'
            f'  <div class="day-sub-row">'
            f'    <span>{_fmt_minutes_compact(summary.total_busy_minutes)} busy</span>'
            f'    {stress_pill}'
            f'  </div>'
            f'  <div class="allday-strip">{"".join(all_day_pills)}</div>'
            f'</div>'
        )

        window_start, window_end = day_bounds(
            summary.date, waking_start_hour, waking_end_hour, tz
        )

        col_items: list[str] = [gridlines_str]
        for slot in summary.free_slots:
            start_offset_min = (slot.start - window_start).total_seconds() / 60.0
            top_pct = max(0.0, (start_offset_min / total_waking_minutes) * 100.0)
            height_pct = max(
                2.2, (slot.duration_minutes / total_waking_minutes) * 100.0
            )
            slot_time = f"{slot.start.strftime('%H:%M')}–{slot.end.strftime('%H:%M')}"
            dur_str = _fmt_minutes_compact(slot.duration_minutes)
            compact_cls = " compact-slot" if slot.duration_minutes < 75 else ""
            col_items.append(
                f'<div class="free-slot-block item-block{compact_cls}" '
                f'data-kind="free" data-source="free" data-category="free" '
                f'style="top: {top_pct:.2f}%; height: {height_pct:.2f}%;" '
                f'title="Free Slot: {slot_time} ({dur_str})">'
                f'  <span class="free-badge">FREE {html.escape(dur_str)}</span>'
                f'  <span class="free-time">{html.escape(slot_time)}</span>'
                f'</div>'
            )

        laid_out = _layout_overlapping_events(summary.events, window_start, window_end)
        for ev, col_idx, total_cols in laid_out:
            ev_s = max(ensure_budapest_dt(ev.start, tz), window_start)
            ev_e = min(ensure_budapest_dt(ev.end, tz), window_end)
            start_offset_min = (ev_s - window_start).total_seconds() / 60.0
            dur_min = max(15.0, (ev_e - ev_s).total_seconds() / 60.0)
            top_pct = (start_offset_min / total_waking_minutes) * 100.0
            height_pct = (dur_min / total_waking_minutes) * 100.0
            width_pct = 100.0 / total_cols
            left_pct = col_idx * width_pct

            cat_cls = f"cat-{ev.category}"
            time_str = f"{ev.start.strftime('%H:%M')}–{ev.end.strftime('%H:%M')}"
            loc_html = (
                f'<div class="ev-loc">{html.escape(ev.location)}</div>'
                if ev.location and dur_min >= 75
                else ""
            )
            tooltip = f"{ev.title} | {time_str} | {ev.calendar_name}"
            if ev.location:
                tooltip += f" | {ev.location}"

            col_items.append(
                f'<div class="event-block {cat_cls} item-block" '
                f'data-kind="event" '
                f'data-source="{html.escape(ev.source)}" '
                f'data-category="{html.escape(ev.category)}" '
                f'style="top: {top_pct:.2f}%; height: {height_pct:.2f}%; '
                f'left: calc({left_pct:.2f}% + 2px); '
                f'width: calc({width_pct:.2f}% - 4px);" '
                f'title="{html.escape(tooltip)}">'
                f'  <div class="ev-meta">'
                f'    <span class="ev-time">{html.escape(time_str)}</span>'
                f'    <span class="ev-src">{html.escape(ev.source.upper())}</span>'
                f'  </div>'
                f'  <div class="ev-title">{html.escape(ev.title)}</div>'
                f'  {loc_html}'
                f'</div>'
            )

        day_columns_html.append(
            f'<div class="day-column{" is-weekend" if is_weekend else ""}" '
            f'data-date="{date_iso}">{"".join(col_items)}</div>'
        )

        # Daily breakdown card
        busy_pct = min(
            100.0, (summary.total_busy_minutes / float(total_waking_minutes)) * 100.0
        )
        bar_cls = f"bar-fill bar-{summary.stress_level}"
        phase_txt = _PHASE_LABELS.get(summary.phase_hint, summary.phase_hint)
        streak_meta = (
            f" &bull; Streak: <strong>{summary.consecutive_heavy_days}d</strong>"
            if summary.consecutive_heavy_days >= 2
            else ""
        )
        exam_meta = (
            f" &bull; Exams (3d): <strong>{summary.upcoming_exams_3d}</strong>"
            if summary.upcoming_exams_3d > 0
            else ""
        )

        event_list_items: list[str] = []
        for ev in summary.events:
            t_str = (
                "All-day"
                if ev.is_all_day
                else f"{ev.start.strftime('%H:%M')}–{ev.end.strftime('%H:%M')}"
            )
            event_list_items.append(
                f'<li>'
                f'  <span class="dot dot-{html.escape(ev.category)}"></span>'
                f'  <span class="li-time">{html.escape(t_str)}</span>'
                f'  <span class="li-title">{html.escape(ev.title)}</span>'
                f'  <span class="li-tag">{html.escape(ev.source)}</span>'
                f'</li>'
            )
        if not event_list_items:
            event_list_items.append(
                '<li class="li-empty">No scheduled events — full recovery day!</li>'
            )

        free_chips = "".join(
            f'<span class="free-chip">'
            f'{s.start.strftime("%H:%M")}–{s.end.strftime("%H:%M")} '
            f'({_fmt_minutes_compact(s.duration_minutes)})</span>'
            for s in summary.free_slots
        )
        if not free_chips:
            free_chips = '<span class="free-chip free-chip-none">No free slots &ge; 30m</span>'

        nudge_cls = "nudge-box"
        if summary.stress_level == "critical":
            nudge_cls = "nudge-box nudge-crit"
        elif summary.stress_level == "high" or summary.is_long_workday:
            nudge_cls = "nudge-box nudge-warn"
        elif summary.phase_hint == "recovery":
            nudge_cls = "nudge-box nudge-good"

        day_cards_html.append(
            f'<article class="day-card" data-date="{date_iso}">'
            f'  <div class="day-card-head">'
            f'    <div>'
            f'      <div class="card-title-line">'
            f'        <h3>{date_iso} &middot; {html.escape(day_hu)}</h3>'
            f'        <span class="phase-pill phase-{html.escape(summary.phase_hint)}">{html.escape(phase_txt)}</span>'
            f'      </div>'
            f'      <p class="day-card-metrics">'
            f'        Busy: <strong>{_fmt_minutes(summary.total_busy_minutes)}</strong> '
            f'        &bull; Work/Class: <strong>{_fmt_minutes(summary.work_or_class_minutes)}</strong> '
            f'        &bull; Free: <strong>{_fmt_minutes(summary.total_free_minutes)}</strong>'
            f'        {streak_meta}{exam_meta}'
            f'      </p>'
            f'    </div>'
            f'    <span class="card-badge {_stress_badge_class(summary.stress_level)}">'
            f'      {html.escape(summary.stress_level.upper())} &middot; {summary.stress_score}/100'
            f'    </span>'
            f'  </div>'
            f'  <div class="progress-track">'
            f'    <div class="{bar_cls}" style="width: {busy_pct:.1f}%;"></div>'
            f'  </div>'
            f'  <ul class="card-events">{"".join(event_list_items)}</ul>'
            f'  <div class="card-free-row">'
            f'    <span class="free-label">Free windows:</span> {free_chips}'
            f'  </div>'
            f'  <div class="{nudge_cls}">'
            f'    <span class="nudge-title">Warren Mindset &amp; Budget Nudge</span>'
            f'    <p>{html.escape(summary.nudge_hint)}</p>'
            f'  </div>'
            f'</article>'
        )

    wk_start = week_summaries[0].date.isoformat()
    wk_end = week_summaries[-1].date.isoformat()
    wk_phase = _PHASE_LABELS.get(_dominant_phase(week_summaries), "Normal")
    grid_cols_style = f"grid-template-columns: 64px repeat({col_count}, 1fr);"
    active_cls = " active" if is_active else ""

    return (
        f'<section class="week-panel{active_cls}" data-week="{week_idx}" '
        f'data-start="{wk_start}" data-end="{wk_end}">'
        f'  <div class="week-subtitle">'
        f'    <strong>Week {week_idx + 1}</strong> &middot; {wk_start} &ndash; {wk_end} '
        f'    <span class="phase-pill phase-{html.escape(_dominant_phase(week_summaries))}">'
        f'      {html.escape(wk_phase)}'
        f'    </span>'
        f'  </div>'
        f'  <div class="timetable-card">'
        f'    <div class="timetable-inner">'
        f'      <div class="timetable-header" style="{grid_cols_style}">'
        f'        <div class="time-corner">CET</div>'
        f'        {"".join(day_headers_html)}'
        f'      </div>'
        f'      <div class="timetable-body" style="{grid_cols_style} height: {grid_height_px}px;">'
        f'        <div class="time-axis">{time_axis_html}</div>'
        f'        {"".join(day_columns_html)}'
        f'      </div>'
        f'    </div>'
        f'  </div>'
        f'  <h2 class="section-heading">Week {week_idx + 1} Daily Breakdown &amp; Warren Nudges</h2>'
        f'  <div class="cards-grid">{"".join(day_cards_html)}</div>'
        f'</section>'
    )


def generate_html_preview(
    summaries: Sequence[WorkDaySummary],
    output_path: Path | str,
    waking_start_hour: int = 8,
    waking_end_hour: int = 22,
) -> Path:
    """Generate a self-contained HTML schedule & stress preview (zero external CDNs)."""
    out_file = Path(output_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)

    n_days = len(summaries)
    stress_periods = detect_stress_periods(summaries)
    total_events = sum(len(s.events) for s in summaries)
    neptun_count = sum(1 for s in summaries for ev in s.events if ev.source == "neptun")
    google_count = total_events - neptun_count
    exam_count = sum(1 for s in summaries for ev in s.events if ev.category == "exam")
    long_days = sum(1 for s in summaries if s.is_long_workday)
    high_stress_days = sum(1 for s in summaries if s.stress_score >= 55)
    total_free_minutes = sum(s.total_free_minutes for s in summaries)
    best_slot = _find_best_free_slot(summaries)
    peak_day = (
        max(summaries, key=lambda s: (s.stress_score, s.total_busy_minutes))
        if summaries
        else None
    )

    if best_slot is not None:
        best_slot_sub = (
            f"Best: {best_slot.date.strftime('%b %d')} "
            f"({_WEEKDAY_SHORT[best_slot.date.weekday()]}) "
            f"{best_slot.start.strftime('%H:%M')}-{best_slot.end.strftime('%H:%M')} "
            f"({_fmt_minutes_compact(best_slot.duration_minutes)})"
        )
    else:
        best_slot_sub = "No free slots >= 30m"

    if peak_day is not None:
        peak_value = f"{peak_day.stress_score}/100"
        peak_sub = (
            f"{peak_day.date.isoformat()} ({_WEEKDAY_SHORT[peak_day.date.weekday()]}) "
            f"&middot; {peak_day.stress_level.upper()}"
        )
        peak_accent = (
            "accent-red"
            if peak_day.stress_score >= 75
            else "accent-warn"
            if peak_day.stress_score >= 55
            else "accent-green"
        )
    else:
        peak_value = "0/100"
        peak_sub = "No data"
        peak_accent = "accent-green"

    date_span = (
        f"{summaries[0].date.isoformat()} — {summaries[-1].date.isoformat()}"
        if summaries
        else "No dates"
    )

    # Chunk summaries into 7-day weeks
    weeks: list[Sequence[WorkDaySummary]] = [
        summaries[i : i + 7] for i in range(0, n_days, 7)
    ]
    date_to_week: dict[str, int] = {}
    for wk_idx, chunk in enumerate(weeks):
        for s in chunk:
            date_to_week[s.date.isoformat()] = wk_idx

    # Pick initial week: first week containing an exam or stress peak if multi-week, else Week 1
    initial_week = 0

    # Build 60-day heatmap cells
    heatmap_cells: list[str] = []
    for idx, s in enumerate(summaries):
        wk_idx = idx // 7
        date_iso = s.date.isoformat()
        has_exam = any(ev.category == "exam" for ev in s.events)
        exam_mark = '<span class="hm-exam" title="Exam day">&#9733;</span>' if has_exam else ""
        phase_lbl = _PHASE_LABELS.get(s.phase_hint, s.phase_hint)
        tip = (
            f"{date_iso} ({_WEEKDAY_SHORT[s.date.weekday()]}) | "
            f"Stress: {s.stress_score}/100 ({s.stress_level.upper()}) | "
            f"Busy: {_fmt_minutes_compact(s.total_busy_minutes)} | "
            f"Phase: {phase_lbl}"
        )
        heatmap_cells.append(
            f'<button type="button" class="hm-cell hm-{s.stress_level}" '
            f'data-week="{wk_idx}" data-date="{date_iso}" title="{html.escape(tip)}">'
            f'  <span class="hm-date">{s.date.strftime("%m.%d")}</span>'
            f'  <span class="hm-score">{s.stress_score}</span>'
            f'  {exam_mark}'
            f'</button>'
        )

    # Build Detected Stress Periods Banner
    stress_banner_cards: list[str] = []
    for sp in stress_periods:
        target_wk = date_to_week.get(sp.start_date.isoformat(), 0)
        banner_cls = "sp-card sp-crit" if sp.stress_level == "critical" else "sp-card sp-high"
        stress_banner_cards.append(
            f'<div class="{banner_cls}" data-jump-week="{target_wk}" '
            f'data-jump-date="{sp.start_date.isoformat()}" role="button" tabindex="0">'
            f'  <div class="sp-head">'
            f'    <span class="sp-dates">{sp.start_date.isoformat()} &rarr; {sp.end_date.isoformat()} '
            f'      ({sp.duration_days} days)</span>'
            f'    <span class="mini-badge {_stress_badge_class(sp.stress_level)}">'
            f'      {sp.stress_level.upper()} &middot; PEAK {sp.peak_stress_score}/100 (AVG {sp.avg_stress_score:.1f})'
            f'    </span>'
            f'  </div>'
            f'  <p class="sp-note">{html.escape(sp.summary_note)}</p>'
            f'  <div class="sp-meta">Exams in window: <strong>{sp.exam_count}</strong> '
            f'&middot; <span class="sp-jump-hint">Click to inspect Week {target_wk + 1} &rarr;</span></div>'
            f'</div>'
        )

    stress_banner_html = ""
    if stress_banner_cards:
        stress_banner_html = (
            '<section class="stress-banner">'
            '  <div class="section-row">'
            '    <h2>Detected Stress Periods &amp; Behavioral Spending Risk</h2>'
            '    <span class="muted-note">Auto-flagged for Warren\'s mindset &amp; spending correlation engine</span>'
            '  </div>'
            f'  <div class="sp-grid">{"".join(stress_banner_cards)}</div>'
            '</section>'
        )

    # Build Week Switcher buttons
    week_buttons: list[str] = []
    for wk_idx, chunk in enumerate(weeks):
        wk_peak = max(s.stress_score for s in chunk)
        wk_lvl = (
            "critical"
            if wk_peak >= 75
            else "high"
            if wk_peak >= 55
            else "moderate"
            if wk_peak >= 30
            else "low"
        )
        span_lbl = f"{chunk[0].date.strftime('%m.%d')}–{chunk[-1].date.strftime('%m.%d')}"
        active_cls = " active" if wk_idx == initial_week else ""
        week_buttons.append(
            f'<button type="button" class="week-btn{active_cls}" data-week="{wk_idx}">'
            f'  <span class="wk-dot wk-dot-{wk_lvl}"></span>'
            f'  <span>W{wk_idx + 1}</span>'
            f'  <span class="wk-span">{span_lbl}</span>'
            f'</button>'
        )

    # Time axis & gridlines shared across all week panels
    hour_height_px = 50
    grid_height_px = (waking_end_hour - waking_start_hour) * hour_height_px
    time_axis_html = "".join(
        f'<div class="time-label" style="top: {(h - waking_start_hour) * hour_height_px}px;">'
        f'{h:02d}:00</div>'
        for h in range(waking_start_hour, waking_end_hour + 1)
    )
    gridlines_str = "".join(
        f'<div class="hour-line" style="top: {(h - waking_start_hour) * hour_height_px}px;"></div>'
        for h in range(waking_start_hour, waking_end_hour)
    )

    week_panels_html = "".join(
        _build_week_panel_html(
            week_idx=wk_idx,
            week_summaries=chunk,
            waking_start_hour=waking_start_hour,
            waking_end_hour=waking_end_hour,
            time_axis_html=time_axis_html,
            gridlines_str=gridlines_str,
            grid_height_px=grid_height_px,
            is_active=(wk_idx == initial_week),
        )
        for wk_idx, chunk in enumerate(weeks)
    )

    html_doc = f"""<!DOCTYPE html>
<html lang="hu">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Warren Calendar &amp; Stress Preview ({html.escape(date_span)})</title>
  <style>
    :root {{
      --bg: #f4f6fb;
      --surface: #ffffff;
      --navy: #0f172a;
      --text: #0f172a;
      --muted: #64748b;
      --border: #e2e8f0;
      --blue: #2563eb;
      --blue-bg: #eff6ff;
      --amber: #d97706;
      --amber-bg: #fffbeb;
      --orange: #ea580c;
      --orange-bg: #fff7ed;
      --red: #dc2626;
      --red-bg: #fef2f2;
      --purple: #7c3aed;
      --purple-bg: #f5f3ff;
      --green: #059669;
      --green-bg: #ecfdf5;
      --slate: #475569;
      --slate-bg: #f1f5f9;
      --radius: 14px;
      --shadow: 0 4px 18px rgba(15, 23, 42, 0.06);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Inter, Arial, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.45;
    }}
    header {{
      background: linear-gradient(135deg, var(--navy) 0%, #1d3557 100%);
      color: #ffffff;
      padding: 24px 28px 20px;
      box-shadow: 0 4px 20px rgba(15, 23, 42, 0.16);
    }}
    .header-inner {{
      max-width: 1420px;
      margin: 0 auto;
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 16px;
    }}
    .brand h1 {{ margin: 0; font-size: 1.48rem; letter-spacing: -0.02em; }}
    .brand p {{ margin: 4px 0 0; color: #cbd5e1; font-size: 0.9rem; }}
    .legend {{ display: flex; flex-wrap: wrap; gap: 8px; font-size: 0.78rem; }}
    .legend-item {{
      display: inline-flex; align-items: center; gap: 6px;
      background: rgba(255, 255, 255, 0.11); padding: 5px 10px;
      border-radius: 999px; color: #f8fafc;
    }}
    .dot {{ width: 9px; height: 9px; border-radius: 50%; display: inline-block; flex-shrink: 0; }}
    .dot-class {{ background: var(--blue); }}
    .dot-work {{ background: var(--amber); }}
    .dot-exam {{ background: var(--red); }}
    .dot-personal {{ background: var(--purple); }}
    .dot-other {{ background: var(--slate); }}
    .dot-free {{ background: var(--green); }}

    main {{ max-width: 1420px; margin: 0 auto; padding: 22px 20px 52px; }}

    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(195px, 1fr));
      gap: 14px;
      margin-bottom: 20px;
    }}
    .kpi-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 16px 18px;
      box-shadow: var(--shadow);
    }}
    .kpi-label {{
      font-size: 0.74rem; font-weight: 700; text-transform: uppercase;
      letter-spacing: 0.05em; color: var(--muted);
    }}
    .kpi-value {{
      font-size: 1.7rem; font-weight: 800; margin: 5px 0 3px; letter-spacing: -0.02em;
    }}
    .kpi-value.accent-warn {{ color: var(--orange); }}
    .kpi-value.accent-red {{ color: var(--red); }}
    .kpi-value.accent-green {{ color: var(--green); }}
    .kpi-value.accent-blue {{ color: var(--blue); }}
    .kpi-sub {{ font-size: 0.8rem; color: var(--muted); }}

    .panel-box {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 18px 20px;
      box-shadow: var(--shadow);
      margin-bottom: 20px;
    }}
    .section-row {{
      display: flex; flex-wrap: wrap; justify-content: space-between;
      align-items: center; gap: 10px; margin-bottom: 12px;
    }}
    .section-row h2, .section-heading {{ margin: 0; font-size: 1.08rem; }}
    .section-heading {{ margin: 22px 0 12px; }}
    .muted-note {{ font-size: 0.82rem; color: var(--muted); }}

    /* Heatmap Strip */
    .hm-legend {{ display: flex; flex-wrap: wrap; gap: 10px; font-size: 0.76rem; color: var(--muted); }}
    .hm-swatch {{
      display: inline-flex; align-items: center; gap: 5px;
    }}
    .hm-box {{
      width: 12px; height: 12px; border-radius: 3px; display: inline-block;
    }}
    .hm-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(46px, 1fr));
      gap: 6px;
    }}
    .hm-cell {{
      position: relative;
      border: 1px solid transparent;
      border-radius: 8px;
      padding: 6px 4px 5px;
      display: flex; flex-direction: column; align-items: center; gap: 2px;
      cursor: pointer;
      font-family: inherit;
      transition: transform 0.12s ease, box-shadow 0.12s ease;
    }}
    .hm-cell:hover {{
      transform: translateY(-2px);
      box-shadow: 0 4px 10px rgba(15, 23, 42, 0.14);
      z-index: 2;
    }}
    .hm-cell.selected {{
      outline: 2.5px solid var(--navy);
      outline-offset: 1px;
    }}
    .hm-low {{ background: #d1fae5; color: #065f46; border-color: #a7f3d0; }}
    .hm-moderate {{ background: #fef3c7; color: #92400e; border-color: #fde68a; }}
    .hm-high {{ background: #fed7aa; color: #9a3412; border-color: #fdba74; }}
    .hm-critical {{ background: #fecaca; color: #991b1b; border-color: #fca5a5; }}
    .hm-date {{ font-size: 0.65rem; font-weight: 700; opacity: 0.85; }}
    .hm-score {{ font-size: 0.84rem; font-weight: 800; }}
    .hm-exam {{
      position: absolute; top: 2px; right: 3px; font-size: 0.62rem; color: var(--red);
    }}

    /* Stress Periods Banner */
    .stress-banner {{
      background: linear-gradient(135deg, #fff7ed 0%, #fef2f2 100%);
      border: 1px solid #fecaca;
      border-radius: var(--radius);
      padding: 18px 20px;
      margin-bottom: 20px;
      box-shadow: var(--shadow);
    }}
    .sp-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(310px, 1fr));
      gap: 12px;
    }}
    .sp-card {{
      background: #ffffff;
      border: 1px solid var(--border);
      border-left: 5px solid var(--orange);
      border-radius: 10px;
      padding: 13px 15px;
      cursor: pointer;
      transition: transform 0.12s ease, box-shadow 0.12s ease;
    }}
    .sp-card:hover {{
      transform: translateY(-1px);
      box-shadow: 0 4px 12px rgba(15, 23, 42, 0.1);
    }}
    .sp-crit {{ border-left-color: var(--red); }}
    .sp-head {{
      display: flex; flex-wrap: wrap; justify-content: space-between;
      align-items: center; gap: 6px; margin-bottom: 6px;
    }}
    .sp-dates {{ font-weight: 800; font-size: 0.9rem; }}
    .sp-note {{ margin: 0 0 8px; font-size: 0.83rem; color: #334155; }}
    .sp-meta {{ font-size: 0.78rem; color: var(--muted); }}
    .sp-jump-hint {{ color: var(--blue); font-weight: 600; }}

    /* Week Switcher & Filters */
    .controls-bar {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 14px 16px;
      margin-bottom: 16px;
      box-shadow: var(--shadow);
      display: flex;
      flex-direction: column;
      gap: 12px;
    }}
    .week-nav-row {{
      display: flex; flex-wrap: wrap; align-items: center; gap: 8px;
    }}
    .nav-arrow {{
      border: 1px solid var(--border); background: #f8fafc; color: var(--text);
      padding: 6px 12px; border-radius: 8px; font-weight: 700; cursor: pointer;
    }}
    .nav-arrow:hover {{ border-color: var(--blue); color: var(--blue); }}
    .week-pills {{ display: flex; flex-wrap: wrap; gap: 6px; flex: 1; }}
    .week-btn {{
      display: inline-flex; align-items: center; gap: 6px;
      border: 1px solid var(--border); background: #ffffff; color: var(--text);
      padding: 6px 10px; border-radius: 999px; font-size: 0.78rem; font-weight: 700;
      cursor: pointer; transition: all 0.14s ease;
    }}
    .week-btn:hover {{ border-color: var(--blue); }}
    .week-btn.active {{ background: var(--navy); color: #ffffff; border-color: var(--navy); }}
    .wk-span {{ font-weight: 500; opacity: 0.8; font-size: 0.73rem; }}
    .wk-dot {{ width: 8px; height: 8px; border-radius: 50%; display: inline-block; }}
    .wk-dot-low {{ background: var(--green); }}
    .wk-dot-moderate {{ background: var(--amber); }}
    .wk-dot-high {{ background: var(--orange); }}
    .wk-dot-critical {{ background: var(--red); }}

    .filter-row {{
      display: flex; flex-wrap: wrap; justify-content: space-between;
      align-items: center; gap: 10px; border-top: 1px solid #f1f5f9; padding-top: 10px;
    }}
    .filter-group {{ display: flex; flex-wrap: wrap; gap: 7px; }}
    .filter-btn {{
      border: 1px solid var(--border); background: var(--surface); color: var(--text);
      padding: 6px 13px; border-radius: 999px; font-size: 0.82rem; font-weight: 600;
      cursor: pointer; transition: all 0.14s ease;
    }}
    .filter-btn:hover {{ border-color: var(--blue); color: var(--blue); }}
    .filter-btn.active {{ background: var(--navy); color: #ffffff; border-color: var(--navy); }}

    .week-panel {{ display: none; }}
    .week-panel.active {{ display: block; }}
    .week-subtitle {{
      display: flex; align-items: center; gap: 10px;
      margin-bottom: 10px; font-size: 0.96rem;
    }}

    /* Timetable Grid */
    .timetable-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      box-shadow: var(--shadow);
      overflow-x: auto;
    }}
    .timetable-inner {{ min-width: 960px; }}
    .timetable-header {{
      display: grid; border-bottom: 1px solid var(--border); background: #f8fafc;
    }}
    .time-corner {{
      padding: 12px 8px; font-size: 0.72rem; font-weight: 700; color: var(--muted);
      text-align: center; border-right: 1px solid var(--border);
      display: flex; align-items: center; justify-content: center;
    }}
    .day-col-header {{
      padding: 9px 10px 8px; border-right: 1px solid var(--border);
      transition: background 0.2s ease;
    }}
    .day-col-header:last-child {{ border-right: none; }}
    .day-col-header.hdr-high {{ background: #fff7ed; }}
    .day-col-header.hdr-critical {{ background: #fef2f2; }}
    .day-col-header.is-weekend:not(.hdr-high):not(.hdr-critical) {{ background: #f0fdf4; }}
    .day-col-header.focus-day, .day-column.focus-day {{
      box-shadow: inset 0 0 0 2px var(--blue);
    }}
    .day-title-row {{ display: flex; justify-content: space-between; align-items: baseline; }}
    .day-name {{ font-weight: 700; font-size: 0.94rem; }}
    .day-date {{ font-size: 0.8rem; color: var(--muted); font-weight: 600; }}
    .day-sub-row {{
      display: flex; justify-content: space-between; align-items: center;
      margin-top: 3px; font-size: 0.75rem; color: var(--muted); min-height: 18px;
    }}
    .mini-badge, .card-badge, .phase-pill {{
      font-size: 0.66rem; font-weight: 700; padding: 2px 7px;
      border-radius: 999px; letter-spacing: 0.03em; white-space: nowrap;
    }}
    .card-badge {{ font-size: 0.72rem; padding: 4px 10px; }}
    .stress-low {{ background: #d1fae5; color: #065f46; border: 1px solid #a7f3d0; }}
    .stress-moderate {{ background: #fef3c7; color: #92400e; border: 1px solid #fde68a; }}
    .stress-high {{ background: #ffedd5; color: #9a3412; border: 1px solid #fdba74; }}
    .stress-critical {{ background: #fee2e2; color: #991b1b; border: 1px solid #fca5a5; }}

    .phase-normal {{ background: #e0f2fe; color: #075985; }}
    .phase-crunch {{ background: #ffedd5; color: #9a3412; }}
    .phase-exam_period {{ background: #fee2e2; color: #991b1b; }}
    .phase-recovery {{ background: #d1fae5; color: #065f46; }}

    .allday-strip {{ margin-top: 5px; display: flex; flex-direction: column; gap: 3px; }}
    .allday-pill {{
      font-size: 0.71rem; font-weight: 600; padding: 3px 6px; border-radius: 6px;
      background: var(--purple-bg); color: var(--purple); border: 1px solid #ddd6fe;
      white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
    }}

    .timetable-body {{ display: grid; position: relative; }}
    .time-axis {{ position: relative; border-right: 1px solid var(--border); background: #fcfdff; }}
    .time-label {{
      position: absolute; right: 8px; transform: translateY(-50%);
      font-size: 0.71rem; font-weight: 600; color: var(--muted);
    }}
    .time-label:first-child {{ transform: translateY(2px); }}
    .time-label:last-child {{ transform: translateY(-100%); }}

    .day-column {{ position: relative; border-right: 1px solid var(--border); background: #ffffff; }}
    .day-column:last-child {{ border-right: none; }}
    .day-column.is-weekend {{ background: #fafdfb; }}
    .hour-line {{
      position: absolute; left: 0; right: 0; border-top: 1px dashed #edf2f7; pointer-events: none;
    }}

    .event-block {{
      position: absolute; border-radius: 8px; padding: 4px 7px; overflow: hidden;
      border-left: 4px solid transparent; box-shadow: 0 2px 6px rgba(15, 23, 42, 0.08);
      transition: transform 0.12s ease, opacity 0.15s ease; z-index: 2;
    }}
    .event-block:hover {{ transform: translateY(-1px); z-index: 5; }}
    .cat-class {{ background: var(--blue-bg); border-left-color: var(--blue); color: #1e3a8a; }}
    .cat-work {{ background: var(--amber-bg); border-left-color: var(--amber); color: #78350f; }}
    .cat-exam {{ background: var(--red-bg); border-left-color: var(--red); color: #7f1d1d; }}
    .cat-personal {{ background: var(--purple-bg); border-left-color: var(--purple); color: #4c1d95; }}
    .cat-other {{ background: var(--slate-bg); border-left-color: var(--slate); color: #1e293b; }}

    .ev-meta {{
      display: flex; justify-content: space-between; align-items: center; gap: 4px;
      font-size: 0.67rem; font-weight: 700; opacity: 0.85;
    }}
    .ev-src {{ font-size: 0.6rem; padding: 1px 4px; border-radius: 4px; background: rgba(255,255,255,0.65); }}
    .ev-title {{
      font-size: 0.77rem; font-weight: 700; margin-top: 1px; line-height: 1.2;
      display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
    }}
    .ev-loc {{
      font-size: 0.67rem; margin-top: 2px; opacity: 0.82;
      white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
    }}

    .free-slot-block {{
      position: absolute; left: 4px; right: 4px; border-radius: 8px;
      border: 1.5px dashed #34d399; background: rgba(16, 185, 129, 0.08);
      color: #065f46; padding: 4px 6px; display: flex; flex-direction: column;
      justify-content: center; align-items: center; text-align: center; z-index: 1;
      overflow: hidden; transition: opacity 0.15s ease;
    }}
    .free-badge {{ font-size: 0.69rem; font-weight: 800; letter-spacing: 0.02em; }}
    .free-time {{ font-size: 0.64rem; opacity: 0.85; }}
    .compact-slot .free-time {{ display: none; }}

    .item-block.dimmed {{ opacity: 0.12; pointer-events: none; }}

    /* Daily Breakdown Cards */
    .cards-grid {{
      display: grid; grid-template-columns: repeat(auto-fit, minmax(360px, 1fr)); gap: 15px;
    }}
    .day-card {{
      background: var(--surface); border: 1px solid var(--border);
      border-radius: var(--radius); padding: 16px 18px; box-shadow: var(--shadow);
      display: flex; flex-direction: column; gap: 10px;
    }}
    .day-card.focus-day {{
      border-color: var(--blue); box-shadow: 0 0 0 3px rgba(37, 99, 235, 0.18);
    }}
    .day-card-head {{
      display: flex; justify-content: space-between; align-items: flex-start; gap: 10px;
    }}
    .card-title-line {{ display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }}
    .day-card-head h3 {{ margin: 0; font-size: 0.98rem; }}
    .day-card-metrics {{ margin: 4px 0 0; font-size: 0.8rem; color: var(--muted); }}
    .progress-track {{
      height: 7px; width: 100%; background: #edf2f7; border-radius: 999px; overflow: hidden;
    }}
    .bar-fill {{ height: 100%; border-radius: 999px; }}
    .bar-low {{ background: linear-gradient(90deg, #10b981, #34d399); }}
    .bar-moderate {{ background: linear-gradient(90deg, #f59e0b, #fbbf24); }}
    .bar-high {{ background: linear-gradient(90deg, #ea580c, #f97316); }}
    .bar-critical {{ background: linear-gradient(90deg, #dc2626, #ef4444); }}

    .card-events {{ list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 5px; }}
    .card-events li {{ display: flex; align-items: center; gap: 7px; font-size: 0.82rem; }}
    .li-empty {{ color: var(--muted); font-style: italic; }}
    .li-time {{ font-family: Consolas, monospace; font-size: 0.77rem; color: var(--muted); min-width: 88px; }}
    .li-title {{ font-weight: 600; flex: 1; }}
    .li-tag {{
      font-size: 0.66rem; text-transform: uppercase; font-weight: 700;
      padding: 2px 6px; border-radius: 6px; background: var(--slate-bg); color: var(--slate);
    }}
    .card-free-row {{ display: flex; flex-wrap: wrap; align-items: center; gap: 6px; font-size: 0.77rem; }}
    .free-label {{ color: var(--muted); font-weight: 600; }}
    .free-chip {{
      background: var(--green-bg); color: #065f46; border: 1px solid #a7f3d0;
      padding: 2px 7px; border-radius: 999px; font-weight: 600;
    }}
    .free-chip-none {{ background: var(--slate-bg); color: var(--slate); border-color: var(--border); }}

    .nudge-box {{
      margin-top: auto; padding: 10px 12px; border-radius: 10px;
      background: #f0f9ff; border: 1px solid #bae6fd; font-size: 0.81rem;
    }}
    .nudge-box.nudge-warn {{ background: #fff7ed; border-color: #fed7aa; }}
    .nudge-box.nudge-crit {{ background: #fef2f2; border-color: #fca5a5; }}
    .nudge-box.nudge-good {{ background: #ecfdf5; border-color: #a7f3d0; }}
    .nudge-title {{
      display: inline-block; font-size: 0.68rem; font-weight: 800;
      text-transform: uppercase; letter-spacing: 0.05em; color: #0369a1; margin-bottom: 3px;
    }}
    .nudge-box.nudge-warn .nudge-title {{ color: #c2410c; }}
    .nudge-box.nudge-crit .nudge-title {{ color: #b91c1c; }}
    .nudge-box.nudge-good .nudge-title {{ color: #047857; }}
    .nudge-box p {{ margin: 0; color: #1e293b; }}

    footer {{ text-align: center; padding: 18px; color: var(--muted); font-size: 0.79rem; }}
  </style>
</head>
<body>
  <header>
    <div class="header-inner">
      <div class="brand">
        <h1>Warren &middot; Calendar &amp; Stress Intelligence Preview</h1>
        <p>{n_days}-Day Schedule ({html.escape(date_span)}) &bull; Europe/Budapest &bull; Google Calendar + Neptun</p>
      </div>
      <div class="legend">
        <span class="legend-item"><span class="dot dot-class"></span>Neptun / Study</span>
        <span class="legend-item"><span class="dot dot-exam"></span>ZH / Exam</span>
        <span class="legend-item"><span class="dot dot-work"></span>Work / Consult</span>
        <span class="legend-item"><span class="dot dot-personal"></span>Personal / Sport</span>
        <span class="legend-item"><span class="dot dot-free"></span>Free Slot</span>
      </div>
    </div>
  </header>

  <main>
    <section class="kpi-grid">
      <div class="kpi-card">
        <div class="kpi-label">Days Covered</div>
        <div class="kpi-value">{n_days}</div>
        <div class="kpi-sub">{len(weeks)} week(s) &bull; {html.escape(date_span)}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Total Events</div>
        <div class="kpi-value accent-blue">{total_events}</div>
        <div class="kpi-sub">{neptun_count} Neptun &bull; {google_count} Google &bull; {exam_count} Exam(s)</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Long Days (&ge;8h)</div>
        <div class="kpi-value accent-warn">{long_days}</div>
        <div class="kpi-sub">{high_stress_days} high/critical stress day(s)</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Stress Periods</div>
        <div class="kpi-value {'accent-red' if stress_periods else 'accent-green'}">{len(stress_periods)}</div>
        <div class="kpi-sub">Multi-day burnout streaks (&ge;55)</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Total Free Time</div>
        <div class="kpi-value accent-green">{_fmt_minutes_compact(total_free_minutes)}</div>
        <div class="kpi-sub">{html.escape(best_slot_sub)}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Peak Stress Day</div>
        <div class="kpi-value {peak_accent}">{peak_value}</div>
        <div class="kpi-sub">{peak_sub}</div>
      </div>
    </section>

    <section class="panel-box">
      <div class="section-row">
        <h2>{n_days}-Day Stress &amp; Workload Heatmap (Click any day to jump to its week)</h2>
        <div class="hm-legend">
          <span class="hm-swatch"><span class="hm-box hm-low"></span>Low (&lt;30)</span>
          <span class="hm-swatch"><span class="hm-box hm-moderate"></span>Moderate (30-54)</span>
          <span class="hm-swatch"><span class="hm-box hm-high"></span>High (55-74)</span>
          <span class="hm-swatch"><span class="hm-box hm-critical"></span>Critical (75+)</span>
          <span class="hm-swatch">&#9733; Exam Day</span>
        </div>
      </div>
      <div class="hm-grid" id="heatmapGrid">
        {"".join(heatmap_cells)}
      </div>
    </section>

    {stress_banner_html}

    <section class="controls-bar">
      <div class="week-nav-row">
        <button type="button" class="nav-arrow" id="prevWeekBtn" title="Previous Week">&larr; Prev</button>
        <div class="week-pills" id="weekPills">
          {"".join(week_buttons)}
        </div>
        <button type="button" class="nav-arrow" id="nextWeekBtn" title="Next Week">Next &rarr;</button>
      </div>
      <div class="filter-row">
        <span class="muted-note">Filter visible timetable blocks:</span>
        <div class="filter-group" role="group" aria-label="Filter calendar items">
          <button type="button" class="filter-btn active" data-filter="all">All</button>
          <button type="button" class="filter-btn" data-filter="neptun">Neptun</button>
          <button type="button" class="filter-btn" data-filter="work">Work</button>
          <button type="button" class="filter-btn" data-filter="exam">Exams</button>
          <button type="button" class="filter-btn" data-filter="free">Free Slots</button>
        </div>
      </div>
    </section>

    <div id="weeksContainer">
      {week_panels_html}
    </div>
  </main>

  <footer>
    Generated locally by Warren Calendar Integration (100% offline, stdlib-only, zero external CDNs).
  </footer>

  <script>
    (function () {{
      var totalWeeks = {len(weeks)};
      var activeWeek = {initial_week};
      var activeFilter = "all";

      var weekPanels = Array.prototype.slice.call(document.querySelectorAll(".week-panel"));
      var weekBtns = Array.prototype.slice.call(document.querySelectorAll(".week-btn"));
      var hmCells = Array.prototype.slice.call(document.querySelectorAll(".hm-cell"));
      var filterBtns = Array.prototype.slice.call(document.querySelectorAll(".filter-btn"));
      var prevBtn = document.getElementById("prevWeekBtn");
      var nextBtn = document.getElementById("nextWeekBtn");

      function clearFocusedDay() {{
        document.querySelectorAll(".focus-day").forEach(function (el) {{
          el.classList.remove("focus-day");
        }});
        hmCells.forEach(function (c) {{ c.classList.remove("selected"); }});
      }}

      function selectWeek(idx, focusDate) {{
        if (idx < 0 || idx >= totalWeeks) return;
        activeWeek = idx;
        weekPanels.forEach(function (panel) {{
          var w = parseInt(panel.getAttribute("data-week"), 10);
          panel.classList.toggle("active", w === activeWeek);
        }});
        weekBtns.forEach(function (btn) {{
          var w = parseInt(btn.getAttribute("data-week"), 10);
          btn.classList.toggle("active", w === activeWeek);
        }});
        clearFocusedDay();
        if (focusDate) {{
          document.querySelectorAll('[data-date="' + focusDate + '"]').forEach(function (el) {{
            if (el.classList.contains("hm-cell")) {{
              el.classList.add("selected");
            }} else {{
              el.classList.add("focus-day");
            }}
          }});
        }}
        applyFilter(activeFilter);
      }}

      function applyFilter(mode) {{
        activeFilter = mode;
        var items = document.querySelectorAll(".week-panel.active .item-block");
        items.forEach(function (el) {{
          var kind = el.getAttribute("data-kind");
          var source = el.getAttribute("data-source");
          var category = el.getAttribute("data-category");
          var show = true;
          if (mode === "neptun") {{
            show = (source === "neptun");
          }} else if (mode === "work") {{
            show = (category === "work");
          }} else if (mode === "exam") {{
            show = (category === "exam");
          }} else if (mode === "free") {{
            show = (kind === "free");
          }}
          el.classList.toggle("dimmed", !show);
        }});
      }}

      weekBtns.forEach(function (btn) {{
        btn.addEventListener("click", function () {{
          selectWeek(parseInt(btn.getAttribute("data-week"), 10), null);
        }});
      }});

      if (prevBtn) {{
        prevBtn.addEventListener("click", function () {{
          if (activeWeek > 0) selectWeek(activeWeek - 1, null);
        }});
      }}
      if (nextBtn) {{
        nextBtn.addEventListener("click", function () {{
          if (activeWeek < totalWeeks - 1) selectWeek(activeWeek + 1, null);
        }});
      }}

      hmCells.forEach(function (cell) {{
        cell.addEventListener("click", function () {{
          var w = parseInt(cell.getAttribute("data-week"), 10);
          var d = cell.getAttribute("data-date");
          selectWeek(w, d);
          var container = document.getElementById("weeksContainer");
          if (container) container.scrollIntoView({{ behavior: "smooth", block: "start" }});
        }});
      }});

      document.querySelectorAll("[data-jump-week]").forEach(function (card) {{
        card.addEventListener("click", function () {{
          var w = parseInt(card.getAttribute("data-jump-week"), 10);
          var d = card.getAttribute("data-jump-date");
          selectWeek(w, d);
          var container = document.getElementById("weeksContainer");
          if (container) container.scrollIntoView({{ behavior: "smooth", block: "start" }});
        }});
      }});

      filterBtns.forEach(function (btn) {{
        btn.addEventListener("click", function () {{
          filterBtns.forEach(function (b) {{ b.classList.remove("active"); }});
          btn.classList.add("active");
          applyFilter(btn.getAttribute("data-filter"));
        }});
      }});
    }})();
  </script>
</body>
</html>
"""

    out_file.write_text(html_doc, encoding="utf-8")
    return out_file
