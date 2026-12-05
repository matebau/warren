"""Schedule & Free Events view — Clean My Schedule ↔ Free Events switch (v004).

Heatmap removed per v004 redesign; focuses on airy daily timetables with exact
event times + highlighted Free Windows, and a dedicated Free Events feed.
"""

from __future__ import annotations

from typing import Callable
import flet as ft

from ..state import AppState
from ..theme import build_badge, build_card, build_pill_button, build_section_title


def _friendly_busy_label(level: str) -> str:
    lvl = level.lower()
    if lvl in ("high", "critical"):
        return "Packed"
    if lvl == "moderate":
        return "Busy"
    return "Light"


def _format_duration(minutes: int) -> str:
    if minutes >= 60:
        hrs = minutes // 60
        rem = minutes % 60
        return f"{hrs}h {rem}m" if rem else f"{hrs}h"
    return f"{minutes}m"


def build_schedule_view(
    state: AppState,
    refresh_cb: Callable[[], None],
) -> ft.Control:
    """Build the revamped Schedule view (`My Schedule` ↔ `Free Events`)."""
    t = state.theme
    compact = state.is_phone
    cal_res = state.calendar_result
    is_live = bool(cal_res and cal_res.active_mode == "google")

    source_badge = build_badge(
        "LIVE CALENDAR" if is_live else "MOCK 60-DAY",
        bgcolor=t.stress_low if is_live else t.chip_bg,
        text_color="#FFFFFF" if is_live else t.blue_primary,
        icon=ft.Icons.CALENDAR_MONTH,
    )

    header = build_section_title(
        title="Schedule & Free Windows",
        subtitle="Check your daily timetable, spot Free Windows, and explore free local events.",
        theme=t,
        trailing=source_badge,
        compact=compact,
    )

    def _set_tab(tab_name: str) -> Callable[[ft.ControlEvent], None]:
        def _handler(_e: ft.ControlEvent) -> None:
            state.schedule_tab = "events" if tab_name == "events" else "schedule"
            refresh_cb()

        return _handler

    # Clean 2-way pill toggle at the top
    tab_switch = ft.Row(
        [
            build_pill_button(
                "My Schedule",
                state.schedule_tab == "schedule",
                _set_tab("schedule"),
                theme=t,
                icon=ft.Icons.VIEW_AGENDA_OUTLINED,
                expand=compact,
            ),
            build_pill_button(
                "Free Events",
                state.schedule_tab == "events",
                _set_tab("events"),
                theme=t,
                icon=ft.Icons.LOCAL_ACTIVITY_OUTLINED,
                expand=compact,
            ),
        ],
        spacing=8,
    )

    body_controls: list[ft.Control] = [header, tab_switch]

    if state.schedule_tab == "schedule":
        # --- MY SCHEDULE TAB: Week selector (W1..W9) + airy daily timetable cards ---
        def _select_week(wk: int) -> Callable[[ft.ControlEvent], None]:
            def _handler(_e: ft.ControlEvent) -> None:
                state.selected_week = wk
                wk_days = state.get_week_days(wk)
                if wk_days:
                    state.selected_date = wk_days[0].date
                refresh_cb()

            return _handler

        week_buttons = [
            build_pill_button(
                f"W{wk}",
                state.selected_week == wk,
                _select_week(wk),
                theme=t,
                font_size=11.5,
            )
            for wk in range(1, 10)
        ]

        week_days = state.get_week_days(state.selected_week)
        week_range_label = (
            f"{week_days[0].date.strftime('%b %d')} – {week_days[-1].date.strftime('%b %d')}"
            if week_days
            else "Selected Week"
        )

        week_selector_card = build_card(
            ft.Column(
                [
                    ft.Text(
                        f"Week {state.selected_week} · {week_range_label}",
                        size=15,
                        weight=ft.FontWeight.W_800,
                        color=t.text_primary,
                    ),
                    ft.Row(week_buttons, wrap=True, spacing=6, run_spacing=6),
                ],
                spacing=10,
            ),
            theme=t,
            padding=13 if compact else 16,
            bgcolor="#FFFFFF" if not t.is_dark else t.surface,
        )
        body_controls.append(week_selector_card)

        # Daily timetable cards
        day_cards: list[ft.Control] = []
        for day_rec in week_days:
            s = day_rec.summary
            evt_items: list[ft.Control] = []
            for ev in s.events:
                time_label = f"{ev.start.strftime('%H:%M')}–{ev.end.strftime('%H:%M')}"
                dur_mins = max(0, int((ev.end - ev.start).total_seconds() // 60))
                if compact:
                    evt_items.append(
                        ft.Container(
                            content=ft.Column(
                                [
                                    ft.Row(
                                        [
                                            ft.Text(
                                                time_label,
                                                size=11.5,
                                                weight=ft.FontWeight.W_700,
                                                color=t.blue_primary,
                                                expand=True,
                                            ),
                                            ft.Text(
                                                _format_duration(dur_mins),
                                                size=11,
                                                color=t.text_muted,
                                            ),
                                        ],
                                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                        spacing=6,
                                    ),
                                    ft.Text(
                                        ev.title,
                                        size=13,
                                        weight=ft.FontWeight.W_600,
                                        color=t.text_primary,
                                    ),
                                ],
                                spacing=2,
                            ),
                            bgcolor=t.surface if not t.is_dark else t.surface_alt,
                            border=ft.Border.all(1, t.border),
                            border_radius=ft.BorderRadius.all(10),
                            padding=ft.Padding.symmetric(horizontal=11, vertical=8),
                        )
                    )
                else:
                    evt_items.append(
                        ft.Container(
                            content=ft.Row(
                                [
                                    ft.Text(
                                        time_label,
                                        size=12,
                                        weight=ft.FontWeight.W_700,
                                        color=t.blue_primary,
                                        width=94,
                                    ),
                                    ft.Text(
                                        ev.title,
                                        size=13,
                                        weight=ft.FontWeight.W_600,
                                        color=t.text_primary,
                                        expand=True,
                                    ),
                                    ft.Text(
                                        _format_duration(dur_mins),
                                        size=11.5,
                                        color=t.text_muted,
                                    ),
                                ],
                                spacing=10,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            ),
                            bgcolor=t.surface if not t.is_dark else t.surface_alt,
                            border=ft.Border.all(1, t.border),
                            border_radius=ft.BorderRadius.all(10),
                            padding=ft.Padding.symmetric(horizontal=12, vertical=8),
                        )
                    )

            if not evt_items:
                evt_items = [
                    ft.Text(
                        "Open day — plenty of breathing room!",
                        size=12.5,
                        color=t.text_muted,
                    )
                ]

            # Highlighted Free Windows
            slot_badges = [
                build_badge(
                    f"{slot.start.strftime('%H:%M')}–{slot.end.strftime('%H:%M')} · {_format_duration(slot.duration_minutes)}",
                    bgcolor=t.success_bg,
                    text_color=t.stress_low,
                    icon=ft.Icons.SCHEDULE,
                )
                for slot in s.free_slots
            ]
            if not slot_badges:
                slot_badges = [
                    build_badge("No long open slots", bgcolor=t.surface_alt, text_color=t.text_muted)
                ]

            day_header = ft.Row(
                [
                    ft.Text(
                        f"{day_rec.date.strftime('%a, %b %d')} · {s.total_busy_hours:.1f}h busy",
                        size=14,
                        weight=ft.FontWeight.W_800,
                        color=t.text_primary,
                        expand=True,
                    ),
                    build_badge(
                        f"{_friendly_busy_label(s.stress_level)}",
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
                            ft.Column(evt_items, spacing=6),
                            ft.Column(
                                [
                                    ft.Text(
                                        "Free Windows",
                                        size=11.5,
                                        weight=ft.FontWeight.W_700,
                                        color=t.stress_low,
                                    ),
                                    ft.Row(
                                        slot_badges,
                                        wrap=True,
                                        spacing=6,
                                        run_spacing=6,
                                    ),
                                ],
                                spacing=5,
                            ),
                        ],
                        spacing=10,
                    ),
                    theme=t,
                    padding=14 if compact else 16,
                    bgcolor="#FFFFFF" if not t.is_dark else t.surface,
                )
            )

        body_controls.append(ft.Column(day_cards, spacing=10))

    else:
        # --- FREE EVENTS TAB: Vertical feed matched to real Free Windows ---
        matched_sorted = sorted(
            state.matched_events,
            key=lambda m: (not m.fits_free_slot, not m.is_free_pizza, m.event.start),
        )
        fitting_count = sum(1 for m in matched_sorted if m.fits_free_slot)

        summary_bar = build_card(
            ft.Row(
                [
                    ft.Icon(ft.Icons.EVENT_AVAILABLE, color=t.blue_primary, size=20),
                    ft.Text(
                        f"{fitting_count} of {len(matched_sorted)} local events fit your detected Free Windows.",
                        size=12.5,
                        weight=ft.FontWeight.W_600,
                        color=t.text_primary,
                        expand=True,
                    ),
                ],
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            theme=t,
            padding=13,
            bgcolor=t.chip_bg if not t.is_dark else t.surface,
        )
        body_controls.append(summary_bar)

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
            if ev.is_free:
                badges.append(
                    build_badge("FREE · 0 Ft", bgcolor=t.success_bg, text_color=t.stress_low)
                )

            slot_hint = (
                f"Fits Free Window: {item.matching_slot.start.strftime('%H:%M')}–{item.matching_slot.end.strftime('%H:%M')}"
                if item.matching_slot is not None
                else "Outside current open windows"
            )

            event_cards.append(
                build_card(
                    ft.Column(
                        [
                            ft.Row(badges, wrap=True, spacing=6, run_spacing=6),
                            ft.Text(
                                ev.title,
                                size=14.5,
                                weight=ft.FontWeight.W_800,
                                color=t.text_primary,
                            ),
                            ft.Text(
                                f"{ev.start.strftime('%a, %b %d · %H:%M')}–{ev.end.strftime('%H:%M')} · {ev.location}",
                                size=12.5,
                                color=t.text_secondary,
                            ),
                            ft.Text(
                                f"Perk: {item.perk} · {slot_hint}" if item.perk else slot_hint,
                                size=11.5,
                                weight=ft.FontWeight.W_600,
                                color=t.blue_primary,
                            ),
                        ],
                        spacing=6,
                    ),
                    theme=t,
                    padding=14 if compact else 16,
                    bgcolor=(
                        t.lime_soft
                        if (item.fits_free_slot and item.is_free_pizza)
                        else ("#FFFFFF" if not t.is_dark else t.surface)
                    ),
                    border_color=t.lime if (item.fits_free_slot and item.is_free_pizza) else t.border,
                )
            )

        body_controls.append(ft.Column(event_cards, spacing=10))

    return ft.Column(
        body_controls,
        spacing=14 if compact else 16,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    )
