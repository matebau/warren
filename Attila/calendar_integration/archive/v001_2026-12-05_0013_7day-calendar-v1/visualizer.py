"""Terminal ASCII reporter and self-contained HTML timetable visualizer for Warren."""

from __future__ import annotations

import html
from datetime import datetime, timedelta
from pathlib import Path
from typing import Sequence

if __package__ and __package__.startswith("Attila."):
    from Attila.shared.models import CalendarEvent, FreeSlot, WorkDaySummary
else:
    try:
        from shared.models import CalendarEvent, FreeSlot, WorkDaySummary
    except ImportError:
        from Attila.shared.models import CalendarEvent, FreeSlot, WorkDaySummary

from .processor import merge_busy_intervals
from .tz_utils import day_bounds, ensure_budapest_dt, get_budapest_tz

_WEEKDAY_SHORT = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
_WEEKDAY_HU = ("Hétfő", "Kedd", "Szerda", "Csütörtök", "Péntek", "Szombat", "Vasárnap")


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


def render_terminal_report(
    summaries: Sequence[WorkDaySummary],
    waking_start_hour: int = 8,
    waking_end_hour: int = 22,
) -> str:
    """Render an ASCII-safe terminal summary table + hourly timeline per day."""
    if not summaries:
        return "No schedule data available."

    total_events = sum(len(s.events) for s in summaries)
    long_days = sum(1 for s in summaries if s.is_long_workday)
    total_free_minutes = sum(s.total_free_minutes for s in summaries)
    best_slot = _find_best_free_slot(summaries)

    hour_count = waking_end_hour - waking_start_hour
    timeline_header = f"{waking_start_hour:02d}..{waking_end_hour:02d}".ljust(hour_count)
    sep = (
        "+------------+-----+-----+---------+---------+---------+----------+-"
        + ("-" * hour_count)
        + "-+"
    )

    lines: list[str] = [
        "=" * len(sep),
        " WARREN CALENDAR INTEGRATION - 7-DAY SCHEDULE REPORT (Europe/Budapest)",
        "=" * len(sep),
        (
            f" Total Events: {total_events} | Long Days (>=8h): {long_days} | "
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
                f"{'Work/Cl':>7} | {'Free':>7} | {'LongDay':<8} | "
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
        bar = _build_hourly_bar(summary, waking_start_hour, waking_end_hour)
        lines.append(
            f"| {summary.date.isoformat():<10} | {day_abbr:<3} | "
            f"{len(summary.events):>3} | {busy_str:>7} | {wc_str:>7} | "
            f"{free_str:>7} | {long_flag:<8} | {bar} |"
        )

    lines.append(sep)
    lines.append("")
    lines.append("DAILY BREAKDOWN & WARREN HABIT NUDGES:")
    lines.append("-" * len(sep))

    for summary in summaries:
        day_abbr = _WEEKDAY_SHORT[summary.date.weekday()]
        badge = " [LONG DAY]" if summary.is_long_workday else ""
        lines.append(
            f"{summary.date.isoformat()} ({day_abbr}) - "
            f"Busy: {_fmt_minutes(summary.total_busy_minutes)} | "
            f"Free: {_fmt_minutes(summary.total_free_minutes)}{badge}"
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

    # Group into connected overlapping clusters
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


def generate_html_preview(
    summaries: Sequence[WorkDaySummary],
    output_path: Path | str,
    waking_start_hour: int = 8,
    waking_end_hour: int = 22,
) -> Path:
    """Generate a clean, self-contained HTML schedule preview with zero external CDNs."""
    out_file = Path(output_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)

    tz = get_budapest_tz()
    total_events = sum(len(s.events) for s in summaries)
    neptun_count = sum(
        1 for s in summaries for ev in s.events if ev.source == "neptun"
    )
    google_count = total_events - neptun_count
    long_days = sum(1 for s in summaries if s.is_long_workday)
    total_free_minutes = sum(s.total_free_minutes for s in summaries)
    best_slot = _find_best_free_slot(summaries)

    if best_slot is not None:
        best_slot_value = _fmt_minutes_compact(best_slot.duration_minutes)
        best_slot_sub = (
            f"{best_slot.date.strftime('%b %d')} ({_WEEKDAY_SHORT[best_slot.date.weekday()]}) "
            f"{best_slot.start.strftime('%H:%M')}-{best_slot.end.strftime('%H:%M')}"
        )
    else:
        best_slot_value = "None"
        best_slot_sub = "No free slots >= 30m"

    date_span = (
        f"{summaries[0].date.isoformat()} — {summaries[-1].date.isoformat()}"
        if summaries
        else "No dates"
    )

    total_waking_minutes = (waking_end_hour - waking_start_hour) * 60
    hour_height_px = 52
    grid_height_px = (waking_end_hour - waking_start_hour) * hour_height_px

    # Build time axis labels
    time_axis_html = []
    for h in range(waking_start_hour, waking_end_hour + 1):
        top_px = (h - waking_start_hour) * hour_height_px
        time_axis_html.append(
            f'<div class="time-label" style="top: {top_px}px;">{h:02d}:00</div>'
        )

    # Build horizontal gridlines
    gridlines_html = []
    for h in range(waking_start_hour, waking_end_hour):
        top_px = (h - waking_start_hour) * hour_height_px
        gridlines_html.append(
            f'<div class="hour-line" style="top: {top_px}px;"></div>'
        )
    gridlines_str = "\n".join(gridlines_html)

    # Build day headers, all-day pills, and timetable columns
    day_headers_html: list[str] = []
    day_columns_html: list[str] = []
    day_cards_html: list[str] = []

    for summary in summaries:
        day_short = _WEEKDAY_SHORT[summary.date.weekday()]
        day_hu = _WEEKDAY_HU[summary.date.weekday()]
        is_weekend = summary.date.weekday() >= 5
        header_classes = ["day-col-header"]
        if summary.is_long_workday:
            header_classes.append("is-long")
        if is_weekend:
            header_classes.append("is-weekend")

        long_pill = (
            '<span class="mini-badge badge-long">LONG DAY</span>'
            if summary.is_long_workday
            else ""
        )

        all_day_events = [ev for ev in summary.events if ev.is_all_day]
        all_day_pills = []
        for ev in all_day_events:
            all_day_pills.append(
                f'<div class="allday-pill item-block" '
                f'data-source="{html.escape(ev.source)}" '
                f'data-category="{html.escape(ev.category)}" '
                f'data-kind="event" '
                f'title="{html.escape(ev.title)} (All-day)">'
                f'&#9733; {html.escape(ev.title)}</div>'
            )

        day_headers_html.append(
            f'<div class="{" ".join(header_classes)}">'
            f'  <div class="day-title-row">'
            f'    <span class="day-name">{html.escape(day_short)}</span>'
            f'    <span class="day-date">{summary.date.strftime("%m.%d")}</span>'
            f'  </div>'
            f'  <div class="day-sub-row">'
            f'    <span>{_fmt_minutes_compact(summary.total_busy_minutes)} busy</span>'
            f'    {long_pill}'
            f'  </div>'
            f'  <div class="allday-strip">{"".join(all_day_pills)}</div>'
            f'</div>'
        )

        window_start, window_end = day_bounds(
            summary.date, waking_start_hour, waking_end_hour, tz
        )

        # Free slots blocks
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

        # Event blocks with overlap column positioning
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
            f'<div class="day-column{" is-weekend" if is_weekend else ""}">'
            f'{"".join(col_items)}</div>'
        )

        # Daily breakdown card
        busy_pct = min(
            100.0, (summary.total_busy_minutes / float(total_waking_minutes)) * 100.0
        )
        bar_cls = "bar-fill long" if summary.is_long_workday else "bar-fill"
        card_badge = (
            '<span class="card-badge badge-long">LONG DAY (&ge;8h)</span>'
            if summary.is_long_workday
            else '<span class="card-badge badge-ok">BALANCED</span>'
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

        free_chips = "".join(
            f'<span class="free-chip">'
            f'{s.start.strftime("%H:%M")}–{s.end.strftime("%H:%M")} '
            f'({_fmt_minutes_compact(s.duration_minutes)})</span>'
            for s in summary.free_slots
        )

        nudge_cls = "nudge-box nudge-warn" if summary.is_long_workday else "nudge-box"
        day_cards_html.append(
            f'<article class="day-card">'
            f'  <div class="day-card-head">'
            f'    <div>'
            f'      <h3>{summary.date.isoformat()} &middot; {html.escape(day_hu)}</h3>'
            f'      <p class="day-card-metrics">'
            f'        Busy: <strong>{_fmt_minutes(summary.total_busy_minutes)}</strong> '
            f'        &bull; Work/Class: <strong>{_fmt_minutes(summary.work_or_class_minutes)}</strong> '
            f'        &bull; Free: <strong>{_fmt_minutes(summary.total_free_minutes)}</strong>'
            f'      </p>'
            f'    </div>'
            f'    {card_badge}'
            f'  </div>'
            f'  <div class="progress-track">'
            f'    <div class="{bar_cls}" style="width: {busy_pct:.1f}%;"></div>'
            f'  </div>'
            f'  <ul class="card-events">{"".join(event_list_items)}</ul>'
            f'  <div class="card-free-row">'
            f'    <span class="free-label">Free windows:</span> {free_chips}'
            f'  </div>'
            f'  <div class="{nudge_cls}">'
            f'    <span class="nudge-title">Warren Nudge</span>'
            f'    <p>{html.escape(summary.nudge_hint)}</p>'
            f'  </div>'
            f'</article>'
        )

    html_doc = f"""<!DOCTYPE html>
<html lang="hu">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Warren Calendar Preview ({html.escape(date_span)})</title>
  <style>
    :root {{
      --bg: #f4f6fb;
      --surface: #ffffff;
      --navy: #0f172a;
      --navy-soft: #1e293b;
      --text: #0f172a;
      --muted: #64748b;
      --border: #e2e8f0;
      --blue: #2563eb;
      --blue-bg: #eff6ff;
      --amber: #d97706;
      --amber-bg: #fffbeb;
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
      padding: 26px 28px 22px;
      box-shadow: 0 4px 20px rgba(15, 23, 42, 0.16);
    }}
    .header-inner {{
      max-width: 1380px;
      margin: 0 auto;
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 16px;
    }}
    .brand h1 {{
      margin: 0;
      font-size: 1.5rem;
      letter-spacing: -0.02em;
    }}
    .brand p {{
      margin: 4px 0 0;
      color: #cbd5e1;
      font-size: 0.92rem;
    }}
    .legend {{
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      font-size: 0.8rem;
    }}
    .legend-item {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      background: rgba(255, 255, 255, 0.1);
      padding: 5px 10px;
      border-radius: 999px;
      color: #f8fafc;
    }}
    .dot {{
      width: 9px;
      height: 9px;
      border-radius: 50%;
      display: inline-block;
      flex-shrink: 0;
    }}
    .dot-class {{ background: var(--blue); }}
    .dot-work {{ background: var(--amber); }}
    .dot-exam {{ background: var(--red); }}
    .dot-personal {{ background: var(--purple); }}
    .dot-other {{ background: var(--slate); }}
    .dot-free {{ background: var(--green); }}

    main {{
      max-width: 1380px;
      margin: 0 auto;
      padding: 24px 20px 48px;
    }}
    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
      gap: 16px;
      margin-bottom: 22px;
    }}
    .kpi-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 18px 20px;
      box-shadow: var(--shadow);
    }}
    .kpi-label {{
      font-size: 0.78rem;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--muted);
    }}
    .kpi-value {{
      font-size: 1.85rem;
      font-weight: 800;
      margin: 6px 0 4px;
      letter-spacing: -0.02em;
    }}
    .kpi-value.accent-warn {{ color: var(--amber); }}
    .kpi-value.accent-green {{ color: var(--green); }}
    .kpi-value.accent-blue {{ color: var(--blue); }}
    .kpi-sub {{
      font-size: 0.84rem;
      color: var(--muted);
    }}

    .toolbar {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      margin-bottom: 14px;
    }}
    .toolbar h2 {{
      margin: 0;
      font-size: 1.15rem;
    }}
    .filter-group {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }}
    .filter-btn {{
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--text);
      padding: 7px 14px;
      border-radius: 999px;
      font-size: 0.85rem;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.15s ease;
    }}
    .filter-btn:hover {{
      border-color: var(--blue);
      color: var(--blue);
    }}
    .filter-btn.active {{
      background: var(--navy);
      color: #ffffff;
      border-color: var(--navy);
    }}

    .timetable-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      box-shadow: var(--shadow);
      overflow-x: auto;
      margin-bottom: 28px;
    }}
    .timetable-inner {{
      min-width: 980px;
    }}
    .timetable-header {{
      display: grid;
      grid-template-columns: 64px repeat(7, 1fr);
      border-bottom: 1px solid var(--border);
      background: #f8fafc;
    }}
    .time-corner {{
      padding: 12px 8px;
      font-size: 0.72rem;
      font-weight: 700;
      color: var(--muted);
      text-align: center;
      border-right: 1px solid var(--border);
      display: flex;
      align-items: center;
      justify-content: center;
    }}
    .day-col-header {{
      padding: 10px 10px 8px;
      border-right: 1px solid var(--border);
    }}
    .day-col-header:last-child {{ border-right: none; }}
    .day-col-header.is-long {{ background: #fff7ed; }}
    .day-col-header.is-weekend {{ background: #f0fdf4; }}
    .day-title-row {{
      display: flex;
      justify-content: space-between;
      align-items: baseline;
    }}
    .day-name {{ font-weight: 700; font-size: 0.95rem; }}
    .day-date {{ font-size: 0.82rem; color: var(--muted); font-weight: 600; }}
    .day-sub-row {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-top: 3px;
      font-size: 0.76rem;
      color: var(--muted);
      min-height: 18px;
    }}
    .mini-badge {{
      font-size: 0.65rem;
      font-weight: 700;
      padding: 2px 6px;
      border-radius: 999px;
      letter-spacing: 0.03em;
    }}
    .badge-long {{
      background: #fef3c7;
      color: #b45309;
      border: 1px solid #fcd34d;
    }}
    .badge-ok {{
      background: var(--green-bg);
      color: var(--green);
      border: 1px solid #a7f3d0;
    }}
    .allday-strip {{
      margin-top: 6px;
      display: flex;
      flex-direction: column;
      gap: 4px;
    }}
    .allday-pill {{
      font-size: 0.72rem;
      font-weight: 600;
      padding: 3px 7px;
      border-radius: 6px;
      background: var(--purple-bg);
      color: var(--purple);
      border: 1px solid #ddd6fe;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }}

    .timetable-body {{
      display: grid;
      grid-template-columns: 64px repeat(7, 1fr);
      position: relative;
      height: {grid_height_px}px;
    }}
    .time-axis {{
      position: relative;
      border-right: 1px solid var(--border);
      background: #fcfdff;
    }}
    .time-label {{
      position: absolute;
      right: 8px;
      transform: translateY(-50%);
      font-size: 0.72rem;
      font-weight: 600;
      color: var(--muted);
    }}
    .time-label:first-child {{ transform: translateY(2px); }}
    .time-label:last-child {{ transform: translateY(-100%); }}

    .day-column {{
      position: relative;
      border-right: 1px solid var(--border);
      background: #ffffff;
    }}
    .day-column:last-child {{ border-right: none; }}
    .day-column.is-weekend {{ background: #fafdfb; }}
    .hour-line {{
      position: absolute;
      left: 0;
      right: 0;
      border-top: 1px dashed #edf2f7;
      pointer-events: none;
    }}

    .event-block {{
      position: absolute;
      border-radius: 8px;
      padding: 5px 7px;
      overflow: hidden;
      border-left: 4px solid transparent;
      box-shadow: 0 2px 6px rgba(15, 23, 42, 0.08);
      transition: transform 0.12s ease, opacity 0.15s ease;
      z-index: 2;
    }}
    .event-block:hover {{
      transform: translateY(-1px);
      z-index: 5;
    }}
    .cat-class {{
      background: var(--blue-bg);
      border-left-color: var(--blue);
      color: #1e3a8a;
    }}
    .cat-work {{
      background: var(--amber-bg);
      border-left-color: var(--amber);
      color: #78350f;
    }}
    .cat-exam {{
      background: var(--red-bg);
      border-left-color: var(--red);
      color: #7f1d1d;
    }}
    .cat-personal {{
      background: var(--purple-bg);
      border-left-color: var(--purple);
      color: #4c1d95;
    }}
    .cat-other {{
      background: var(--slate-bg);
      border-left-color: var(--slate);
      color: #1e293b;
    }}
    .ev-meta {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 0.67rem;
      font-weight: 700;
      opacity: 0.85;
      gap: 4px;
    }}
    .ev-src {{
      font-size: 0.6rem;
      padding: 1px 4px;
      border-radius: 4px;
      background: rgba(15, 23, 42, 0.08);
    }}
    .ev-title {{
      font-size: 0.77rem;
      font-weight: 700;
      margin-top: 2px;
      line-height: 1.22;
    }}
    .ev-loc {{
      font-size: 0.68rem;
      opacity: 0.8;
      margin-top: 3px;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }}

    .free-slot-block {{
      position: absolute;
      left: 3px;
      right: 3px;
      border: 1.5px dashed var(--green);
      background: rgba(236, 253, 245, 0.75);
      border-radius: 8px;
      padding: 4px 6px;
      display: flex;
      flex-direction: column;
      justify-content: center;
      align-items: center;
      text-align: center;
      color: var(--green);
      z-index: 1;
      transition: opacity 0.15s ease;
    }}
    .free-slot-block.compact-slot {{
      flex-direction: row;
      gap: 4px;
      padding: 1px 4px;
    }}
    .free-badge {{
      font-size: 0.68rem;
      font-weight: 800;
      background: #d1fae5;
      padding: 1px 6px;
      border-radius: 999px;
    }}
    .free-time {{
      font-size: 0.66rem;
      font-weight: 600;
      margin-top: 2px;
      opacity: 0.9;
    }}
    .compact-slot .free-time {{ display: none; }}

    .is-hidden {{
      opacity: 0.1 !important;
      pointer-events: none;
    }}

    .section-title {{
      margin: 0 0 14px;
      font-size: 1.15rem;
    }}
    .cards-grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(330px, 1fr));
      gap: 16px;
    }}
    .day-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 18px;
      box-shadow: var(--shadow);
      display: flex;
      flex-direction: column;
      gap: 12px;
    }}
    .day-card-head {{
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      gap: 10px;
    }}
    .day-card h3 {{
      margin: 0;
      font-size: 1rem;
    }}
    .day-card-metrics {{
      margin: 3px 0 0;
      font-size: 0.82rem;
      color: var(--muted);
    }}
    .card-badge {{
      font-size: 0.7rem;
      font-weight: 700;
      padding: 3px 9px;
      border-radius: 999px;
      white-space: nowrap;
    }}
    .progress-track {{
      height: 8px;
      background: #e2e8f0;
      border-radius: 999px;
      overflow: hidden;
    }}
    .bar-fill {{
      height: 100%;
      background: linear-gradient(90deg, var(--blue), #38bdf8);
      border-radius: 999px;
    }}
    .bar-fill.long {{
      background: linear-gradient(90deg, var(--amber), var(--red));
    }}
    .card-events {{
      list-style: none;
      margin: 0;
      padding: 0;
      display: flex;
      flex-direction: column;
      gap: 6px;
    }}
    .card-events li {{
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 0.84rem;
    }}
    .li-time {{
      font-family: ui-monospace, SFMono-Regular, Consolas, monospace;
      font-size: 0.77rem;
      color: var(--muted);
      min-width: 82px;
    }}
    .li-title {{
      flex: 1;
      font-weight: 600;
    }}
    .li-tag {{
      font-size: 0.68rem;
      text-transform: uppercase;
      color: var(--muted);
      background: #f1f5f9;
      padding: 2px 6px;
      border-radius: 4px;
    }}
    .card-free-row {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 6px;
      font-size: 0.78rem;
    }}
    .free-label {{
      color: var(--muted);
      font-weight: 600;
    }}
    .free-chip {{
      background: var(--green-bg);
      color: var(--green);
      border: 1px solid #a7f3d0;
      padding: 2px 8px;
      border-radius: 999px;
      font-weight: 600;
    }}
    .nudge-box {{
      margin-top: auto;
      background: #f8fafc;
      border: 1px solid var(--border);
      border-left: 4px solid var(--green);
      border-radius: 10px;
      padding: 10px 12px;
    }}
    .nudge-box.nudge-warn {{
      background: #fffbeb;
      border-color: #fde68a;
      border-left-color: var(--amber);
    }}
    .nudge-title {{
      display: block;
      font-size: 0.7rem;
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.05em;
      color: var(--muted);
      margin-bottom: 3px;
    }}
    .nudge-box p {{
      margin: 0;
      font-size: 0.83rem;
      color: var(--text);
    }}
    footer {{
      text-align: center;
      color: var(--muted);
      font-size: 0.8rem;
      margin-top: 32px;
    }}
  </style>
</head>
<body>
  <header>
    <div class="header-inner">
      <div class="brand">
        <h1>Warren &mdash; Weekly Schedule &amp; Habit-Nudge Preview</h1>
        <p>Google Calendar + Neptun Unified Pipeline &bull; {html.escape(date_span)} &bull; Europe/Budapest</p>
      </div>
      <div class="legend">
        <span class="legend-item"><span class="dot dot-class"></span>Neptun Class</span>
        <span class="legend-item"><span class="dot dot-work"></span>Work</span>
        <span class="legend-item"><span class="dot dot-exam"></span>Exam / ZH</span>
        <span class="legend-item"><span class="dot dot-personal"></span>Personal</span>
        <span class="legend-item"><span class="dot dot-free"></span>Free Slot</span>
      </div>
    </div>
  </header>

  <main>
    <section class="kpi-grid">
      <div class="kpi-card">
        <div class="kpi-label">Total Events</div>
        <div class="kpi-value accent-blue">{total_events}</div>
        <div class="kpi-sub">{neptun_count} Neptun &bull; {google_count} Google (deduplicated)</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Long Days Detected</div>
        <div class="kpi-value accent-warn">{long_days}</div>
        <div class="kpi-sub">Threshold: &ge; 8h busy (impulse-risk alert)</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Total Free Hours</div>
        <div class="kpi-value accent-green">{_fmt_minutes_compact(total_free_minutes)}</div>
        <div class="kpi-sub">Waking hours {waking_start_hour:02d}:00&ndash;{waking_end_hour:02d}:00 (slots &ge; 30m)</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Best Shopping / Event Window</div>
        <div class="kpi-value">{html.escape(best_slot_value)}</div>
        <div class="kpi-sub">{html.escape(best_slot_sub)}</div>
      </div>
    </section>

    <section>
      <div class="toolbar">
        <h2>7-Day Visual Timetable ({waking_start_hour:02d}:00 &ndash; {waking_end_hour:02d}:00)</h2>
        <div class="filter-group" role="group" aria-label="Schedule filter">
          <button class="filter-btn active" data-filter="all">All</button>
          <button class="filter-btn" data-filter="neptun">Neptun</button>
          <button class="filter-btn" data-filter="work">Work</button>
          <button class="filter-btn" data-filter="free">Free Slots</button>
        </div>
      </div>

      <div class="timetable-card">
        <div class="timetable-inner">
          <div class="timetable-header">
            <div class="time-corner">CET</div>
            {"".join(day_headers_html)}
          </div>
          <div class="timetable-body">
            <div class="time-axis">
              {"".join(time_axis_html)}
            </div>
            {"".join(day_columns_html)}
          </div>
        </div>
      </div>
    </section>

    <section>
      <h2 class="section-title">Daily Breakdown &amp; Warren Habit Nudges</h2>
      <div class="cards-grid">
        {"".join(day_cards_html)}
      </div>
    </section>

    <footer>
      Generated offline by Warren Calendar Integration (checkpoint) &bull; Self-contained HTML (zero external dependencies)
    </footer>
  </main>

  <script>
    (function () {{
      const buttons = document.querySelectorAll('.filter-btn');
      const items = document.querySelectorAll('.item-block');

      function applyFilter(mode) {{
        items.forEach((el) => {{
          const kind = el.dataset.kind;
          const src = el.dataset.source;
          const cat = el.dataset.category;
          let visible = true;
          if (mode === 'neptun') {{
            visible = (src === 'neptun');
          }} else if (mode === 'work') {{
            visible = (cat === 'work');
          }} else if (mode === 'free') {{
            visible = (kind === 'free');
          }}
          el.classList.toggle('is-hidden', !visible);
        }});
      }}

      buttons.forEach((btn) => {{
        btn.addEventListener('click', () => {{
          buttons.forEach((b) => b.classList.remove('active'));
          btn.classList.add('active');
          applyFilter(btn.dataset.filter || 'all');
        }});
      }});
    }})();
  </script>
</body>
</html>
"""

    out_file.write_text(html_doc, encoding="utf-8")
    return out_file
