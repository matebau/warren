"""Schedule & Free Windows view — wired live to CalendarService."""

from __future__ import annotations

from datetime import date
from typing import Callable
import flet as ft

from ..state import AppState
from ..theme import build_badge, build_card, build_section_title


def build_schedule_view(
    state: AppState,
    refresh_cb: Callable[[], None],
) -> ft.Control:
    """Build the Schedule & Free Windows Flet control tree."""
    t = state.theme
    cal_res = state.calendar_result
    is_live = bool(cal_res and cal_res.active_mode == "google")

    source_badge = build_badge(
        "LIVE GOOGLE CALENDAR" if is_live else "MOCK 60-DAY (CALENDARSERVICE)",
        bgcolor=t.stress_low if is_live else t.chip_bg,
        text_color="#FFFFFF" if is_live else t.blue_primary,
        icon=ft.Icons.CALENDAR_MONTH,
    )

    header = build_section_title(
        title="Schedule & Free Windows",
        subtitle=(
            cal_res.status_message
            if cal_res
            else "CalendarService stress scores, detected Free Slots, and matching campus events."
        ),
        theme=t,
        trailing=source_badge,
    )

    # 60-day clickable stress heatmap tiles
    def _on_select_day(target_date: date, day_idx: int) -> Callable[[ft.ControlEvent], None]:
        def _handler(_e: ft.ControlEvent) -> None:
            state.selected_date = target_date
            state.selected_week = max(1, min(9, (day_idx // 7) + 1))
            refresh_cb()

        return _handler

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
                            size=10,
                            weight=ft.FontWeight.W_700,
                            color="#FFFFFF",
                        ),
                        ft.Text(
                            str(day_rec.summary.stress_score),
                            size=9,
                            color="#FFFFFF",
                        ),
                    ],
                    spacing=0,
                    alignment=ft.MainAxisAlignment.CENTER,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                width=36,
                height=36,
                bgcolor=tile_color,
                border=ft.Border.all(2.5, t.lime if is_selected else "transparent"),
                border_radius=ft.BorderRadius.all(7),
                tooltip=(
                    f"{day_rec.date.isoformat()} · Stress {day_rec.summary.stress_score}/100 ({lvl}) · "
                    f"{day_rec.summary.total_busy_hours:.1f}h busy · {len(day_rec.summary.free_slots)} free slots"
                ),
                ink=True,
                on_click=_on_select_day(day_rec.date, idx),
            )
        )

    heatmap_card = build_card(
        ft.Column(
            [
                ft.Row(
                    [
                        ft.Text(
                            "60-Day Schedule Stress Heatmap (Click any day to inspect)",
                            size=15,
                            weight=ft.FontWeight.W_700,
                            color=t.text_primary,
                        ),
                        ft.Row(
                            [
                                build_badge("Low", t.stress_low, "#FFFFFF"),
                                build_badge("Moderate", t.stress_moderate, "#FFFFFF"),
                                build_badge("High / Critical", t.stress_high, "#FFFFFF"),
                            ],
                            spacing=6,
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    wrap=True,
                ),
                ft.Row(heatmap_tiles, wrap=True, spacing=5, run_spacing=5),
            ],
            spacing=10,
        ),
        theme=t,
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
                    content=ft.Text(f"W{wk}", size=12, weight=ft.FontWeight.W_700),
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
                    content=ft.Text(f"W{wk}", size=12, color=t.text_secondary),
                    on_click=_select_week(wk),
                )
            )

    week_days = state.get_week_days(state.selected_week)
    week_range_label = (
        f"{week_days[0].date.strftime('%b %d')} – {week_days[-1].date.strftime('%b %d, %Y')}"
        if week_days
        else "Selected Week"
    )

    # Left column: Selected week's events + detected Free Slots
    day_cards: list[ft.Control] = []
    for day_rec in week_days:
        s = day_rec.summary
        is_sel = state.selected_date == day_rec.date
        evt_rows = [
            ft.Row(
                [
                    ft.Text(
                        f"{ev.start.strftime('%H:%M')}–{ev.end.strftime('%H:%M')}",
                        size=11.5,
                        weight=ft.FontWeight.W_600,
                        color=t.blue_primary,
                        width=86,
                    ),
                    ft.Text(
                        ev.title,
                        size=12,
                        color=t.text_primary,
                        expand=True,
                    ),
                    build_badge(
                        ev.category.upper(),
                        bgcolor=t.stress_high if ev.category == "exam" else t.surface_alt,
                        text_color="#FFFFFF" if ev.category == "exam" else t.text_secondary,
                    ),
                ],
                spacing=8,
            )
            for ev in s.events[:5]
        ]
        if not evt_rows:
            evt_rows = [
                ft.Text("No scheduled classes or exams — open day!", size=12, color=t.text_muted)
            ]

        slot_chips = [
            build_badge(
                f"{slot.start.strftime('%H:%M')}–{slot.end.strftime('%H:%M')} ({slot.duration_minutes}m)",
                bgcolor=t.success_bg,
                text_color=t.stress_low,
            )
            for slot in s.free_slots[:4]
        ]

        day_cards.append(
            build_card(
                ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Text(
                                    day_rec.date.strftime("%a, %b %d"),
                                    size=13.5,
                                    weight=ft.FontWeight.W_700,
                                    color=t.text_primary,
                                ),
                                build_badge(
                                    f"Stress {s.stress_score} ({s.stress_level})",
                                    bgcolor=t.stress_color(s.stress_level),
                                    text_color="#FFFFFF",
                                ),
                                ft.Text(
                                    f"{s.total_busy_hours:.1f}h busy",
                                    size=11.5,
                                    color=t.text_muted,
                                ),
                            ],
                            spacing=8,
                            wrap=True,
                        ),
                        ft.Column(evt_rows, spacing=4),
                        ft.Row(
                            [
                                ft.Text(
                                    "Free Slots:",
                                    size=11.5,
                                    weight=ft.FontWeight.W_600,
                                    color=t.text_muted,
                                ),
                                *slot_chips,
                            ],
                            wrap=True,
                            spacing=6,
                        ),
                    ],
                    spacing=8,
                ),
                theme=t,
                padding=14,
                border_color=t.lime if is_sel else t.border,
            )
        )

    week_panel = build_card(
        ft.Column(
            [
                ft.Row(
                    [
                        ft.Text(
                            f"Week {state.selected_week}: {week_range_label}",
                            size=15,
                            weight=ft.FontWeight.W_700,
                            color=t.text_primary,
                        ),
                    ]
                ),
                ft.Row(week_buttons, wrap=True, spacing=6),
                ft.Column(day_cards, spacing=10),
            ],
            spacing=12,
        ),
        theme=t,
        expand=3,
    )

    # Right column: "Fits Your Free Slot" matching public events (highlighting Free Pizza!)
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
                    "FITS YOUR FREE SLOT",
                    bgcolor=t.lime,
                    text_color=t.lime_text,
                    icon=ft.Icons.EVENT_AVAILABLE,
                )
            )
        else:
            badges.append(
                build_badge("CONFLICTS W/ SCHEDULE", bgcolor=t.surface_alt, text_color=t.text_muted)
            )
        if item.is_free_pizza:
            badges.append(
                build_badge("FREE PIZZA", bgcolor=t.stress_high, text_color="#FFFFFF")
            )
        elif ev.is_free:
            badges.append(
                build_badge("FREE (0 Ft)", bgcolor=t.success_bg, text_color=t.stress_low)
            )

        event_cards.append(
            build_card(
                ft.Column(
                    [
                        ft.Row(badges, wrap=True, spacing=6),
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
                padding=14,
                bgcolor=t.lime_soft if (item.fits_free_slot and item.is_free_pizza) else t.surface_alt,
                border_color=t.lime if item.is_free_pizza else t.border,
            )
        )

    events_panel = build_card(
        ft.Column(
            [
                ft.Text(
                    "Fits Your Free Slot",
                    size=15,
                    weight=ft.FontWeight.W_700,
                    color=t.text_primary,
                ),
                ft.Text(
                    "Low-cost & free Budapest / ELTE events cross-checked against CalendarService FreeSlots.",
                    size=12,
                    color=t.text_muted,
                ),
                ft.Column(event_cards, spacing=10),
            ],
            spacing=10,
        ),
        theme=t,
        expand=2,
    )

    return ft.Column(
        [
            header,
            heatmap_card,
            ft.Row(
                [week_panel, events_panel],
                spacing=16,
                vertical_alignment=ft.CrossAxisAlignment.START,
            ),
        ],
        spacing=16,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    )
