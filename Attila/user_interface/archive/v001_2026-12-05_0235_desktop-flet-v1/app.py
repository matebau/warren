"""Warren Flet 1.1.4 Desktop Application entry point (v001).

Run directly with:
    python app.py
or from repo root:
    python -m Attila.user_interface.checkpoint.app
"""

from __future__ import annotations

import sys
from pathlib import Path
import flet as ft

# Support running `python app.py` directly as a script as well as package import
if __package__ in (None, ""):
    _this_dir = Path(__file__).resolve().parent
    if str(_this_dir.parent) not in sys.path:
        sys.path.insert(0, str(_this_dir.parent))
    __package__ = _this_dir.name

from ._paths import ensure_attila_on_path

ensure_attila_on_path()

from .state import AppState
from .theme import build_badge
from .views import (
    build_coach_view,
    build_dashboard_view,
    build_schedule_view,
    build_settings_view,
    build_spending_deals_view,
)


def _build_logo_badge(state: AppState) -> ft.Container:
    """Warren electric-blue 'W' monogram badge for the NavigationRail."""
    return ft.Container(
        content=ft.Column(
            [
                ft.Container(
                    content=ft.Text(
                        "W",
                        size=22,
                        weight=ft.FontWeight.W_900,
                        color="#FFFFFF",
                    ),
                    width=44,
                    height=44,
                    alignment=ft.Alignment.CENTER,
                    border_radius=ft.BorderRadius.all(12),
                    gradient=ft.LinearGradient(
                        begin=ft.Alignment.TOP_LEFT,
                        end=ft.Alignment.BOTTOM_RIGHT,
                        colors=["#1366FF", "#29A8FF"],
                    ),
                ),
                ft.Text(
                    "WARREN",
                    size=11,
                    weight=ft.FontWeight.W_900,
                    color=state.theme.text_primary,
                ),
            ],
            spacing=4,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        padding=ft.Padding.symmetric(vertical=10),
    )


def build_view_for_index(
    index: int,
    state: AppState,
    refresh_cb,
) -> ft.Control:
    """Return the Flet view tree corresponding to NavigationRail index 0..4."""
    if index == 0:
        return build_dashboard_view(state, refresh_cb)
    if index == 1:
        return build_schedule_view(state, refresh_cb)
    if index == 2:
        return build_spending_deals_view(state, refresh_cb)
    if index == 3:
        return build_coach_view(state, refresh_cb)
    return build_settings_view(state, refresh_cb)


def main(page: ft.Page) -> None:
    """Flet 1.1.4 desktop application main entry point."""
    state = AppState()

    page.title = "Warren — Behavioral Finance & Habit Pattern Companion"
    page.window.width = 1280
    page.window.height = 820
    page.window.min_width = 960
    page.window.min_height = 660
    page.padding = 0

    content_host = ft.Container(
        expand=True,
        padding=ft.Padding.all(22),
    )

    def render() -> None:
        t = state.theme
        page.theme_mode = ft.ThemeMode.DARK if t.is_dark else ft.ThemeMode.LIGHT
        page.bgcolor = t.bg

        def _on_nav_change(e: ft.ControlEvent) -> None:
            state.active_nav_index = int(e.control.selected_index or 0)
            render()

        def _on_toggle_theme(_e: ft.ControlEvent) -> None:
            state.toggle_theme()
            render()

        def _on_refresh_data(_e: ft.ControlEvent) -> None:
            state.reload_data()
            render()

        rail = ft.NavigationRail(
            selected_index=state.active_nav_index,
            label_type=ft.NavigationRailLabelType.ALL,
            min_width=94,
            bgcolor=t.rail_bg,
            indicator_color=t.lime if t.is_dark else t.chip_bg,
            leading=_build_logo_badge(state),
            trailing=ft.Column(
                [
                    ft.IconButton(
                        icon=ft.Icons.LIGHT_MODE if t.is_dark else ft.Icons.DARK_MODE,
                        icon_color=t.lime if t.is_dark else t.navy,
                        tooltip="Toggle Light / Dark mode",
                        on_click=_on_toggle_theme,
                    ),
                    ft.IconButton(
                        icon=ft.Icons.REFRESH,
                        icon_color=t.text_muted,
                        tooltip="Reload data adapters",
                        on_click=_on_refresh_data,
                    ),
                ],
                spacing=4,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            destinations=[
                ft.NavigationRailDestination(
                    icon=ft.Icons.SHOW_CHART,
                    selected_icon=ft.Icons.SHOW_CHART,
                    label="Patterns",
                ),
                ft.NavigationRailDestination(
                    icon=ft.Icons.CALENDAR_MONTH,
                    selected_icon=ft.Icons.CALENDAR_MONTH,
                    label="Schedule",
                ),
                ft.NavigationRailDestination(
                    icon=ft.Icons.RECEIPT_LONG,
                    selected_icon=ft.Icons.RECEIPT_LONG,
                    label="Spending",
                ),
                ft.NavigationRailDestination(
                    icon=ft.Icons.PSYCHOLOGY,
                    selected_icon=ft.Icons.PSYCHOLOGY,
                    label="Coach",
                ),
                ft.NavigationRailDestination(
                    icon=ft.Icons.SETTINGS,
                    selected_icon=ft.Icons.SETTINGS,
                    label="Settings",
                ),
            ],
            on_change=_on_nav_change,
        )

        top_bar = ft.Container(
            content=ft.Row(
                [
                    ft.Row(
                        [
                            ft.Text(
                                "WARREN",
                                size=14,
                                weight=ft.FontWeight.W_900,
                                color=t.text_primary,
                            ),
                            build_badge(
                                "v001 · ELTE Budapest",
                                bgcolor=t.surface_alt,
                                text_color=t.text_secondary,
                            ),
                        ],
                        spacing=8,
                    ),
                    ft.Row(
                        [
                            build_badge(
                                "DARK MODE" if t.is_dark else "LIGHT MODE",
                                bgcolor=t.lime if t.is_dark else t.chip_bg,
                                text_color=t.lime_text if t.is_dark else t.blue_primary,
                            ),
                            ft.OutlinedButton(
                                content=ft.Row(
                                    [
                                        ft.Icon(
                                            ft.Icons.LIGHT_MODE if t.is_dark else ft.Icons.DARK_MODE,
                                            size=15,
                                        ),
                                        ft.Text(
                                            "Light" if t.is_dark else "Dark",
                                            size=12,
                                        ),
                                    ],
                                    spacing=5,
                                    tight=True,
                                ),
                                on_click=_on_toggle_theme,
                            ),
                        ],
                        spacing=8,
                    ),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            bgcolor=t.bg,
            border=ft.Border.only(bottom=ft.BorderSide(1, t.border)),
            padding=ft.Padding.symmetric(horizontal=22, vertical=10),
        )

        content_host.bgcolor = t.bg
        content_host.content = build_view_for_index(state.active_nav_index, state, render)

        main_column = ft.Column(
            [top_bar, content_host],
            spacing=0,
            expand=True,
        )

        layout = ft.Row(
            [
                rail,
                ft.VerticalDivider(width=1, color=t.border),
                main_column,
            ],
            spacing=0,
            expand=True,
        )

        page.controls.clear()
        page.controls.append(layout)
        page.update()

    render()


if __name__ == "__main__":
    ft.run(main)
