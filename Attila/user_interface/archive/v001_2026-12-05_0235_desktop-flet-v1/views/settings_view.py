"""Settings view — Theme toggle, Data Source Plug-In Board, Budget & Guardrails."""

from __future__ import annotations

from typing import Callable
import flet as ft

from ..state import AppState
from ..theme import build_badge, build_card, build_section_title


def build_settings_view(
    state: AppState,
    refresh_cb: Callable[[], None],
) -> ft.Control:
    """Build the Settings Flet control tree."""
    t = state.theme

    header = build_section_title(
        title="Settings & Data Plug-Ins",
        subtitle="Configure Warren's theme, CalendarService mode, budget guardrails, and coach tone.",
        theme=t,
    )

    # --- Appearance & Language Card ---
    def _on_theme_switch(e: ft.ControlEvent) -> None:
        state.theme_mode = "dark" if e.control.value else "light"
        refresh_cb()

    def _on_tone_select(e: ft.ControlEvent) -> None:
        if e.control.value:
            state.coach_tone = str(e.control.value)
            state.reload_data()
            refresh_cb()

    appearance_card = build_card(
        ft.Column(
            [
                ft.Text(
                    "Appearance, Coach Tone & Language",
                    size=15,
                    weight=ft.FontWeight.W_700,
                    color=t.text_primary,
                ),
                ft.Row(
                    [
                        ft.Column(
                            [
                                ft.Text(
                                    "Dark Mode (Midnight Navy)",
                                    size=13.5,
                                    weight=ft.FontWeight.W_600,
                                    color=t.text_primary,
                                ),
                                ft.Text(
                                    "Switch instantly between Warren crisp White Light Mode and Dark Mode.",
                                    size=12,
                                    color=t.text_muted,
                                ),
                            ],
                            spacing=2,
                            expand=True,
                        ),
                        ft.Switch(
                            value=state.theme.is_dark,
                            on_change=_on_theme_switch,
                            active_color=t.lime,
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                ),
                ft.Row(
                    [
                        ft.Dropdown(
                            label="Warren Coach Tone",
                            value=state.coach_tone,
                            options=[
                                ft.DropdownOption("Supportive Buddy"),
                                ft.DropdownOption("Data-Driven Physicist"),
                                ft.DropdownOption("Strict Saver"),
                            ],
                            on_select=_on_tone_select,
                            width=260,
                        ),
                        ft.Row(
                            [
                                ft.Text(
                                    "Language:",
                                    size=13,
                                    weight=ft.FontWeight.W_600,
                                    color=t.text_secondary,
                                ),
                                build_badge(
                                    "EN · Active",
                                    bgcolor=t.navy if not t.is_dark else t.blue_primary,
                                    text_color="#FFFFFF" if not t.is_dark else "#081126",
                                ),
                                build_badge(
                                    "HU · Coming Soon",
                                    bgcolor=t.surface_alt,
                                    text_color=t.text_muted,
                                ),
                            ],
                            spacing=8,
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    wrap=True,
                    spacing=12,
                ),
            ],
            spacing=14,
        ),
        theme=t,
    )

    # --- Data Source Plug-in Status Board ---
    def _on_cal_mode_switch(e: ft.ControlEvent) -> None:
        state.calendar_mode = "google" if e.control.value else "mock"
        state.reload_data()
        refresh_cb()

    plugin_rows: list[ft.Control] = [
        ft.Row(
            [
                ft.Column(
                    [
                        ft.Text(
                            "Google Calendar Live OAuth Mode",
                            size=13.5,
                            weight=ft.FontWeight.W_600,
                            color=t.text_primary,
                        ),
                        ft.Text(
                            "Toggle ON to try live Google Calendar API (gracefully falls back to 60-day Mock if credentials.json is absent).",
                            size=12,
                            color=t.text_muted,
                        ),
                    ],
                    spacing=2,
                    expand=True,
                ),
                ft.Switch(
                    value=(state.calendar_mode == "google"),
                    on_change=_on_cal_mode_switch,
                    active_color=t.blue_primary,
                ),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        )
    ]

    for item in state.get_plugin_statuses():
        plugin_rows.append(
            ft.Container(
                content=ft.Row(
                    [
                        ft.Column(
                            [
                                ft.Text(
                                    str(item["name"]),
                                    size=13,
                                    weight=ft.FontWeight.W_700,
                                    color=t.text_primary,
                                ),
                                ft.Text(
                                    f"{item['detail']} · {item['count']}",
                                    size=11.5,
                                    color=t.text_muted,
                                ),
                            ],
                            spacing=2,
                            expand=True,
                        ),
                        build_badge(
                            str(item["status"]),
                            bgcolor=t.stress_low if item["live"] else t.chip_bg,
                            text_color="#FFFFFF" if item["live"] else t.blue_primary,
                        ),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                bgcolor=t.bg if not t.is_dark else t.surface_alt,
                border=ft.Border.all(1, t.border),
                border_radius=ft.BorderRadius.all(10),
                padding=ft.Padding.symmetric(horizontal=12, vertical=10),
            )
        )

    plugins_card = build_card(
        ft.Column(
            [
                ft.Text(
                    "Data Source Plug-In Status Board",
                    size=15,
                    weight=ft.FontWeight.W_700,
                    color=t.text_primary,
                ),
                ft.Column(plugin_rows, spacing=8),
            ],
            spacing=12,
        ),
        theme=t,
    )

    # --- Budget & Guardrails Sliders ---
    def _on_weekly_budget(e: ft.ControlEvent) -> None:
        state.weekly_budget_huf = int(round(e.control.value))
        refresh_cb()

    def _on_treat_cap(e: ft.ControlEvent) -> None:
        state.treat_cap_huf = int(round(e.control.value))
        refresh_cb()

    def _on_long_day(e: ft.ControlEvent) -> None:
        state.long_day_hours = round(float(e.control.value), 1)
        state.reload_data()
        refresh_cb()

    def _on_stress_sens(e: ft.ControlEvent) -> None:
        state.stress_sensitivity = int(round(e.control.value))
        state.reload_data()
        refresh_cb()

    guardrails_card = build_card(
        ft.Column(
            [
                ft.Text(
                    "Budget & Schedule Guardrails",
                    size=15,
                    weight=ft.FontWeight.W_700,
                    color=t.text_primary,
                ),
                ft.Column(
                    [
                        ft.Text(
                            f"Weekly Budget Target: {state.weekly_budget_huf:,} Ft",
                            size=13,
                            weight=ft.FontWeight.W_600,
                            color=t.text_primary,
                        ),
                        ft.Slider(
                            min=15000,
                            max=80000,
                            divisions=26,
                            value=state.weekly_budget_huf,
                            on_change_end=_on_weekly_budget,
                            active_color=t.blue_primary,
                        ),
                    ],
                    spacing=2,
                ),
                ft.Column(
                    [
                        ft.Text(
                            f"Weekly Treat / Impulse Cap: {state.treat_cap_huf:,} Ft",
                            size=13,
                            weight=ft.FontWeight.W_600,
                            color=t.text_primary,
                        ),
                        ft.Slider(
                            min=2000,
                            max=25000,
                            divisions=23,
                            value=state.treat_cap_huf,
                            on_change_end=_on_treat_cap,
                            active_color=t.stress_moderate,
                        ),
                    ],
                    spacing=2,
                ),
                ft.Column(
                    [
                        ft.Text(
                            f"Long-Day Threshold: {state.long_day_hours:.1f} hours",
                            size=13,
                            weight=ft.FontWeight.W_600,
                            color=t.text_primary,
                        ),
                        ft.Slider(
                            min=5.0,
                            max=12.0,
                            divisions=14,
                            value=state.long_day_hours,
                            on_change_end=_on_long_day,
                            active_color=t.blue_primary,
                        ),
                    ],
                    spacing=2,
                ),
                ft.Column(
                    [
                        ft.Text(
                            f"Stress Alert Sensitivity Threshold: {state.stress_sensitivity}/100",
                            size=13,
                            weight=ft.FontWeight.W_600,
                            color=t.text_primary,
                        ),
                        ft.Slider(
                            min=35,
                            max=80,
                            divisions=9,
                            value=state.stress_sensitivity,
                            on_change_end=_on_stress_sens,
                            active_color=t.stress_high,
                        ),
                    ],
                    spacing=2,
                ),
            ],
            spacing=12,
        ),
        theme=t,
    )

    return ft.Column(
        [
            header,
            appearance_card,
            ft.Row(
                [
                    ft.Container(content=plugins_card, expand=3),
                    ft.Container(content=guardrails_card, expand=2),
                ],
                spacing=16,
                vertical_alignment=ft.CrossAxisAlignment.START,
            ),
        ],
        spacing=16,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    )
