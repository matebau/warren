"""Schedule & Free Windows view — Phone-friendly & wired live to CalendarService."""

from __future__ import annotations

from datetime import date
from typing import Callable
import flet as ft

from ..state import AppState
from ..theme import build_badge, build_card, build_section_title


def _friendly_busy_label(level: str) -> str:
    lvl = level.lower()
    if lvl in ("high", "critical"):
        return "Packed"
    if lvl == "moderate":
        return "Busy"
    return "Light"


def build_schedule_view(
    state: AppState,
    refresh_cb: Callable[[], None],
) -> ft.Control:
    """Build the Schedule & Free Windows view for Phone & Laptop modes."""
    t = state.theme
    compact = state.is_phone
    cal_res = state.calendar_result
    is_live = bool(cal_res and cal_res.active_mode == "google")

    source_badge = build_badge(
        "LIVE GOOGLE CALENDAR" if is_live else "MOCK 60-DAY SCHEDULE",
        bgcolor=t.stress_low if is_live else t.chip_bg,
        text_color="#FFFFFF" if is_live else t.blue_primary,
        icon=ft.Icons.CALENDAR_MONTH,
    )

    header = build_section_title(
        title="Schedule & Free Windows",
        subtitle="Spot packed weeks early and find open windows for low-cost plans or quick errands.",
        theme=t,
        trailing=source_badge,
        compact=compact,
    )

    # 60-day clickable busyness heatmap tiles
    def _on_select_day(target_date: date, day_idx: int) -> Callable[[ft.ControlEvent], None]:
        def _handler(_e: ft.ControlEvent) -> None:
            state.selected_date = target_date
            state.selected_week = max(1, min(9, (day_idx // 7) + 1))
            refresh_cb()

        return _handler

    tile_size = 28 if compact else 36
    heatmap_tiles: list[ft.Control] = []
    for idx, day_rec in enumerate(state.days):
        lvl = day_rec.summary.stress_level
        tile_color = t.stress_color(lvl)
        is_selected = state.selected_date == day_rec.date
        heatmap_tiles.append(
            ft.Container(
                content=ft.Column(
                    [
                        ft.Text(
                            day_rec.date.strftime("%d"),
                            size=9 if compact else 10,
                            weight=ft.FontWeight.W_700,
                            color="#FFFFFF",
                        ),
                        *(
                            []
                            if compact
                            else [
                                ft.Text(
                                    str(day_rec.summary.stress_score),
                                    size=9,
                                    color="#FFFFFF",
                                )
                            ]
                        ),
                    ],
                    spacing=0,
                    alignment=ft.MainAxisAlignment.CENTER,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                width=tile_size,
                height=tile_size,
                bgcolor=tile_color,
                border=ft.Border.all(2.2, t.lime if is_selected else "transparent"),
                border_radius=ft.BorderRadius.all(6 if compact else 7),
                tooltip=(
                    f"{day_rec.date.isoformat()} · {_friendly_busy_label(lvl)} "
                    f"({day_rec.summary.stress_score}/100) · "
                    f"{day_rec.summary.total_busy_hours:.1f}h busy · "
                    f"{len(day_rec.summary.free_slots)} open windows"
                ),
                ink=True,
                on_click=_on_select_day(day_rec.date, idx),
            )
        )

    legend_row = ft.Row(
        [
            build_badge("Light", t.stress_low, "#FFFFFF"),
            build_badge("Busy", t.stress_moderate, "#FFFFFF"),
            build_badge("Packed", t.stress_high, "#FFFFFF"),
        ],
        wrap=True,
        spacing=6,
        run_spacing=6,
    )
    heatmap_header: ft.Control = (
        ft.Column(
            [
                ft.Text(
                    "60-Day Schedule Heatmap",
                    size=14.5,
                    weight=ft.FontWeight.W_700,
                    color=t.text_primary,
                ),
                legend_row,
            ],
            spacing=6,
        )
        if compact
        else ft.Row(
            [
                ft.Text(
                    "60-Day Schedule Heatmap",
                    size=15,
                    weight=ft.FontWeight.W_700,
                    color=t.text_primary,
                ),
                legend_row,
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            wrap=True,
            spacing=6,
            run_spacing=6,
        )
    )

    heatmap_card = build_card(
        ft.Column(
            [
                heatmap_header,
                ft.Row(
                    heatmap_tiles,
                    wrap=True,
                    spacing=4 if compact else 5,
                    run_spacing=4 if compact else 5,
                ),
            ],
            spacing=10,
        ),
        theme=t,
        padding=13 if compact else 16,
    )

    # Week 1-9 selector
    def _select_week(wk: int) -> Callable[[ft.ControlEvent], None]:
        def _handler(_e: ft.ControlEvent) -> None:
            state.selected_week = wk
            wk_days = state.get_week_days(wk)
            if wk_days:
                state.selected_date = wk_days[0].date
            refresh_cb()

        return _handler

    week_buttons: list[ft.Control] = []
    for wk in range(1, 10):
        active = state.selected_week == wk
        if active:
            week_buttons.append(
                ft.FilledButton(
                    content=ft.Text(f"W{wk}", size=11.5, weight=ft.FontWeight.W_700),
                    on_click=_select_week(wk),
                    style=ft.ButtonStyle(
                        bgcolor=t.navy if not t.is_dark else t.blue_primary,
                        color="#FFFFFF" if not t.is_dark else "#081126",
                    ),
                )
            )
        else:
            week_buttons.append(
                ft.OutlinedButton(
                    content=ft.Text(f"W{wk}", size=11.5, color=t.text_secondary),
                    on_click=_select_week(wk),
                )
            )

    week_days = state.get_week_days(state.selected_week)
    week_range_label = (
        f"{week_days[0].date.strftime('%b %d')} – {week_days[-1].date.strftime('%b %d')}"
        if week_days
        else "Selected Week"
    )

    # Concise day cards
    day_cards: list[ft.Control] = []
    for day_rec in week_days:
        s = day_rec.summary
        is_sel = state.selected_date == day_rec.date
        evt_rows: list[ft.Control] = []
        for ev in s.events[: (3 if compact else 5)]:
            time_label = f"{ev.start.strftime('%H:%M')}–{ev.end.strftime('%H:%M')}"
            if compact:
                # Mobile-native 2-line event item: compact time metadata above full-width title
                evt_rows.append(
                    ft.Container(
                        content=ft.Column(
                            [
                                ft.Row(
                                    [
                                        ft.Text(
                                            time_label,
                                            size=11,
                                            weight=ft.FontWeight.W_700,
                                            color=t.blue_primary,
                                            expand=True,
                                        ),
                                        ft.Text(
                                            f"{int((ev.end - ev.start).total_seconds() // 60)}m",
                                            size=10.5,
                                            color=t.text_muted,
                                        ),
                                    ],
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                    spacing=6,
                                ),
                                ft.Text(
                                    ev.title,
                                    size=12.5,
                                    weight=ft.FontWeight.W_600,
                                    color=t.text_primary,
                                ),
                            ],
                            spacing=2,
                        ),
                        bgcolor=t.bg if not t.is_dark else t.surface_alt,
                        border_radius=ft.BorderRadius.all(8),
                        padding=ft.Padding.symmetric(horizontal=10, vertical=7),
                    )
                )
            else:
                evt_rows.append(
                    ft.Row(
                        [
                            ft.Text(
                                time_label,
                                size=11,
                                weight=ft.FontWeight.W_600,
                                color=t.blue_primary,
                                width=78,
                            ),
                            ft.Text(
                                ev.title,
                                size=12,
                                color=t.text_primary,
                                expand=True,
                            ),
                        ],
                        spacing=6,
                    )
                )
        if not evt_rows:
            evt_rows = [
                ft.Text("Open day — plenty of breathing room!", size=12, color=t.text_muted)
            ]

        slot_chips = [
            build_badge(
                f"{slot.start.strftime('%H:%M')}–{slot.end.strftime('%H:%M')}",
                bgcolor=t.success_bg,
                text_color=t.stress_low,
            )
            for slot in s.free_slots[: (3 if compact else 4)]
        ]

        day_header = ft.Row(
            [
                ft.Text(
                    f"{day_rec.date.strftime('%a, %b %d')} · {s.total_busy_hours:.1f}h",
                    size=13,
                    weight=ft.FontWeight.W_700,
                    color=t.text_primary,
                    expand=True,
                ),
                build_badge(
                    f"{_friendly_busy_label(s.stress_level)} · {s.stress_score}",
                    bgcolor=t.stress_color(s.stress_level),
                    text_color="#FFFFFF",
                ),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=8,
        )

        day_cards.append(
            build_card(
                ft.Column(
                    [
                        day_header,
                        ft.Column(evt_rows, spacing=6 if compact else 3),
                        ft.Row(
                            [
                                ft.Text(
                                    "Free:",
                                    size=11,
                                    weight=ft.FontWeight.W_600,
                                    color=t.text_muted,
                                ),
                                *slot_chips,
                            ],
                            wrap=True,
                            spacing=6,
                            run_spacing=6,
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        ),
                    ],
                    spacing=8,
                ),
                theme=t,
                padding=12 if compact else 14,
                border_color=t.lime if is_sel else t.border,
            )
        )

    week_panel = build_card(
        ft.Column(
            [
                ft.Text(
                    f"Week {state.selected_week}: {week_range_label}",
                    size=15,
                    weight=ft.FontWeight.W_700,
                    color=t.text_primary,
                ),
                ft.Row(week_buttons, wrap=True, spacing=6, run_spacing=6),
                ft.Column(day_cards, spacing=8),
            ],
            spacing=10,
        ),
        theme=t,
        padding=13 if compact else 16,
        expand=None if compact else 3,
    )

    # "Fits Your Free Time" community events (highlighting Free Pizza!)
    matched_sorted = sorted(
        state.matched_events,
        key=lambda m: (not m.fits_free_slot, not m.is_free_pizza, m.event.start),
    )
    event_cards: list[ft.Control] = []
    for item in matched_sorted:
        ev = item.event
        badges: list[ft.Control] = []
        if item.fits_free_slot:
            badges.append(
                build_badge(
                    "FITS FREE TIME",
                    bgcolor=t.lime,
                    text_color=t.lime_text,
                    icon=ft.Icons.EVENT_AVAILABLE,
                )
            )
        else:
            badges.append(
                build_badge("OVERLAPS", bgcolor=t.surface_alt, text_color=t.text_muted)
            )
        if item.is_free_pizza:
            badges.append(
                build_badge("FREE PIZZA", bgcolor=t.stress_moderate, text_color="#FFFFFF")
            )
        elif ev.is_free:
            badges.append(
                build_badge("FREE · 0 Ft", bgcolor=t.success_bg, text_color=t.stress_low)
            )

        event_cards.append(
            build_card(
                ft.Column(
                    [
                        ft.Row(badges, wrap=True, spacing=6, run_spacing=6),
                        ft.Text(
                            ev.title,
                            size=13.5,
                            weight=ft.FontWeight.W_700,
                            color=t.text_primary,
                        ),
                        ft.Text(
                            f"{ev.start.strftime('%a, %b %d · %H:%M')}–{ev.end.strftime('%H:%M')} · {ev.location}",
                            size=12,
                            color=t.text_secondary,
                        ),
                        ft.Text(
                            f"Perk: {item.perk}" if item.perk else f"Category: {ev.category}",
                            size=11.5,
                            weight=ft.FontWeight.W_600,
                            color=t.blue_primary,
                        ),
                    ],
                    spacing=5,
                ),
                theme=t,
                padding=13,
                bgcolor=t.lime_soft if (item.fits_free_slot and item.is_free_pizza) else t.surface_alt,
                border_color=t.lime if item.is_free_pizza else t.border,
            )
        )

    events_panel = build_card(
        ft.Column(
            [
                ft.Text(
                    "Fits Your Free Time",
                    size=15,
                    weight=ft.FontWeight.W_700,
                    color=t.text_primary,
                ),
                ft.Text(
                    "Free & low-cost local community events matched to your open windows.",
                    size=12,
                    color=t.text_muted,
                ),
                ft.Column(event_cards, spacing=9),
            ],
            spacing=10,
        ),
        theme=t,
        padding=13 if compact else 16,
        expand=None if compact else 2,
    )

    body_controls: list[ft.Control] = [header, heatmap_card]
    if compact:
        body_controls.extend([events_panel, week_panel])
    else:
        body_controls.append(
            ft.Row(
                [week_panel, events_panel],
                spacing=16,
                vertical_alignment=ft.CrossAxisAlignment.START,
            )
        )

    return ft.Column(
        body_controls,
        spacing=14 if compact else 16,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    )
