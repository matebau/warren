"""Settings view — Layout, Theme, Coach Style, Data Plug-Ins, & Guardrails."""

from __future__ import annotations

from typing import Callable
import flet as ft

from ..state import AppState
from ..theme import build_badge, build_card, build_section_title


def build_settings_view(
    state: AppState,
    refresh_cb: Callable[[], None],
) -> ft.Control:
    """Build the Settings view for Phone & Laptop modes."""
    t = state.theme
    compact = state.is_phone

    header = build_section_title(
        title="Settings",
        subtitle="Switch Phone/Laptop layout, Light/Dark theme, coach style, and data plug-ins.",
        theme=t,
        compact=compact,
    )

    def _pill_btn(
        label: str,
        active: bool,
        on_click: Callable[[ft.ControlEvent], None],
        icon: ft.IconData | None = None,
    ) -> ft.Control:
        row_items: list[ft.Control] = []
        if icon is not None:
            row_items.append(ft.Icon(icon, size=15))
        row_items.append(ft.Text(label, size=12, weight=ft.FontWeight.W_700 if active else ft.FontWeight.W_500))
        content = ft.Row(row_items, spacing=5, tight=True)
        if active:
            return ft.FilledButton(
                content=content,
                on_click=on_click,
                style=ft.ButtonStyle(
                    bgcolor=t.navy if not t.is_dark else t.blue_primary,
                    color="#FFFFFF" if not t.is_dark else "#081126",
                ),
            )
        return ft.OutlinedButton(content=content, on_click=on_click)

    # --- Layout, Theme, Coach Style & Language ---
    def _set_layout(mode: str) -> Callable[[ft.ControlEvent], None]:
        def _handler(_e: ft.ControlEvent) -> None:
            state.layout_mode = "laptop" if mode == "laptop" else "phone"
            refresh_cb()

        return _handler

    def _on_theme_switch(e: ft.ControlEvent) -> None:
        state.theme_mode = "dark" if e.control.value else "light"
        refresh_cb()

    def _on_tone_select(e: ft.ControlEvent) -> None:
        if e.control.value:
            state.coach_tone = str(e.control.value)
            state.reload_data()
            refresh_cb()

    def _set_lang(lang: str) -> Callable[[ft.ControlEvent], None]:
        def _handler(_e: ft.ControlEvent) -> None:
            state.language = lang
            refresh_cb()

        return _handler

    layout_buttons = ft.Row(
        [
            _pill_btn(
                "Phone",
                state.layout_mode == "phone",
                _set_layout("phone"),
                icon=ft.Icons.SMARTPHONE,
            ),
            _pill_btn(
                "Laptop",
                state.layout_mode == "laptop",
                _set_layout("laptop"),
                icon=ft.Icons.LAPTOP_MAC,
            ),
        ],
        wrap=True,
        spacing=6,
        run_spacing=6,
    )
    layout_section: ft.Control = (
        ft.Column(
            [
                ft.Text(
                    "Layout Mode",
                    size=13,
                    weight=ft.FontWeight.W_600,
                    color=t.text_primary,
                ),
                ft.Text(
                    "Standing Phone (412×860) or Laptop (1240×820).",
                    size=11.5,
                    color=t.text_muted,
                ),
                layout_buttons,
            ],
            spacing=6,
        )
        if compact
        else ft.Row(
            [
                ft.Column(
                    [
                        ft.Text(
                            "Layout Mode",
                            size=13,
                            weight=ft.FontWeight.W_600,
                            color=t.text_primary,
                        ),
                        ft.Text(
                            "Standing Phone (412×860) or Laptop (1240×820).",
                            size=11.5,
                            color=t.text_muted,
                        ),
                    ],
                    spacing=2,
                    expand=True,
                ),
                layout_buttons,
            ],
            spacing=8,
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
    )

    coach_dropdown = ft.Dropdown(
        label="Coach Style",
        value=state.coach_tone,
        options=[
            ft.DropdownOption("Friendly Check-In"),
            ft.DropdownOption("Data-Focused"),
            ft.DropdownOption("Minimal Nudges"),
        ],
        on_select=_on_tone_select,
        width=320 if compact else 260,
    )
    language_row = ft.Row(
        [
            ft.Text(
                "Language:",
                size=12.5,
                weight=ft.FontWeight.W_600,
                color=t.text_secondary,
            ),
            _pill_btn("EN", state.language == "EN", _set_lang("EN")),
            _pill_btn("HU", state.language == "HU", _set_lang("HU")),
        ],
        wrap=True,
        spacing=6,
        run_spacing=6,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )
    coach_lang_section: ft.Control = (
        ft.Column(
            [coach_dropdown, language_row],
            spacing=10,
        )
        if compact
        else ft.Row(
            [coach_dropdown, language_row],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=10,
        )
    )

    appearance_card = build_card(
        ft.Column(
            [
                ft.Text(
                    "Layout, Appearance & Coach Style",
                    size=15,
                    weight=ft.FontWeight.W_700,
                    color=t.text_primary,
                ),
                layout_section,
                ft.Row(
                    [
                        ft.Column(
                            [
                                ft.Text(
                                    "Dark Mode (Midnight Navy)",
                                    size=13,
                                    weight=ft.FontWeight.W_600,
                                    color=t.text_primary,
                                ),
                                ft.Text(
                                    "Toggle between crisp White Light Mode and Midnight Dark Mode.",
                                    size=11.5,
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
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
                coach_lang_section,
            ],
            spacing=14,
        ),
        theme=t,
        padding=14 if compact else 18,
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
                            size=13,
                            weight=ft.FontWeight.W_600,
                            color=t.text_primary,
                        ),
                        ft.Text(
                            "Turn ON for live Google Calendar API (falls back to 60-day Mock if credentials.json is absent).",
                            size=11.5,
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
        raw_status = str(item["status"])
        short_status = (
            "LIVE"
            if item["live"]
            else ("MOCK CSV" if "csv" in raw_status.lower() else "MOCK")
        )
        badge = build_badge(
            short_status if compact else raw_status,
            bgcolor=t.stress_low if item["live"] else t.chip_bg,
            text_color="#FFFFFF" if item["live"] else t.blue_primary,
        )
        plugin_content: ft.Control = (
            ft.Column(
                [
                    ft.Row(
                        [
                            ft.Text(
                                str(item["name"]),
                                size=13,
                                weight=ft.FontWeight.W_700,
                                color=t.text_primary,
                                expand=True,
                            ),
                            badge,
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=8,
                    ),
                    ft.Text(
                        f"{item['detail']} · {item['count']}",
                        size=11.5,
                        color=t.text_muted,
                    ),
                ],
                spacing=4,
            )
            if compact
            else ft.Row(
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
                    badge,
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=10,
            )
        )
        plugin_rows.append(
            ft.Container(
                content=plugin_content,
                bgcolor=t.bg if not t.is_dark else t.surface_alt,
                border=ft.Border.all(1, t.border),
                border_radius=ft.BorderRadius.all(10),
                padding=ft.Padding.symmetric(horizontal=12, vertical=9),
            )
        )

    plugins_card = build_card(
        ft.Column(
            [
                ft.Text(
                    "Data Sources Plug-In Board",
                    size=15,
                    weight=ft.FontWeight.W_700,
                    color=t.text_primary,
                ),
                ft.Column(plugin_rows, spacing=8),
            ],
            spacing=10,
        ),
        theme=t,
        padding=14 if compact else 18,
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
                            f"Weekly Budget Goal: {state.weekly_budget_huf:,} Ft",
                            size=12.5,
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
                            f"Weekly Treat Target: {state.treat_cap_huf:,} Ft",
                            size=12.5,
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
                            size=12.5,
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
                            f"Busy-Stretch Sensitivity: {state.stress_sensitivity}/100",
                            size=12.5,
                            weight=ft.FontWeight.W_600,
                            color=t.text_primary,
                        ),
                        ft.Slider(
                            min=35,
                            max=80,
                            divisions=9,
                            value=state.stress_sensitivity,
                            on_change_end=_on_stress_sens,
                            active_color=t.stress_moderate,
                        ),
                    ],
                    spacing=2,
                ),
            ],
            spacing=10,
        ),
        theme=t,
        padding=14 if compact else 18,
    )

    body: list[ft.Control] = [header, appearance_card]
    if compact:
        body.extend([guardrails_card, plugins_card])
    else:
        body.append(
            ft.Row(
                [
                    ft.Container(content=plugins_card, expand=3),
                    ft.Container(content=guardrails_card, expand=2),
                ],
                spacing=16,
                vertical_alignment=ft.CrossAxisAlignment.START,
            )
        )

    return ft.Column(
        body,
        spacing=14 if compact else 16,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    )
