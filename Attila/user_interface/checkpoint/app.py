"""Warren Flet 1.1.4 Application entry point (v004 — Webpage Brand, PNG Charts, Profile, Planner).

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
from .theme import build_badge, build_brand_logo
from .views import (
    build_coach_view,
    build_dashboard_view,
    build_profile_view,
    build_schedule_view,
    build_settings_view,
    build_spending_deals_view,
)

PHONE_WIDTH = 412
PHONE_HEIGHT = 860
LAPTOP_WIDTH = 1240
LAPTOP_HEIGHT = 820


def _build_rail_logo(state: AppState) -> ft.Container:
    """Exact Warren 'W' logo + wordmark for Laptop NavigationRail."""
    return ft.Container(
        content=ft.Column(
            [
                build_brand_logo(size=42),
                ft.Text(
                    "WARREN",
                    size=11,
                    weight=ft.FontWeight.W_900,
                    color=state.theme.text_primary,
                ),
            ],
            spacing=5,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        padding=ft.Padding.symmetric(vertical=10),
    )


def build_view_for_index(
    index: int,
    state: AppState,
    refresh_cb,
) -> ft.Control:
    """Return the Flet view tree corresponding to nav index 0..4 (or Profile overlay)."""
    if state.show_profile_view:
        return build_profile_view(state, refresh_cb)
    if index == 0:
        return build_dashboard_view(state, refresh_cb)
    if index == 1:
        return build_schedule_view(state, refresh_cb)
    if index == 2:
        return build_spending_deals_view(state, refresh_cb)
    if index == 3:
        return build_coach_view(state, refresh_cb)
    return build_settings_view(state, refresh_cb)


def _build_profile_top_button(
    state: AppState,
    on_click,
) -> ft.Control:
    """Top-bar Profile icon button: outline icon in Guest Mode, initials + green dot when signed in."""
    t = state.theme
    profile = state.current_profile
    if profile.is_guest:
        return ft.IconButton(
            icon=ft.Icons.ACCOUNT_CIRCLE_OUTLINED,
            icon_color=t.blue_primary if state.show_profile_view else t.text_primary,
            icon_size=22,
            tooltip="Profile (Guest Mode)",
            on_click=on_click,
        )

    return ft.Container(
        content=ft.Row(
            [
                ft.Container(
                    width=7,
                    height=7,
                    border_radius=ft.BorderRadius.all(999),
                    bgcolor=t.stress_low,
                ),
                ft.Text(
                    profile.initials,
                    size=11.5,
                    weight=ft.FontWeight.W_800,
                    color="#FFFFFF" if not t.is_dark else "#070F26",
                ),
            ],
            spacing=4,
            tight=True,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        bgcolor=t.navy if not t.is_dark else t.blue_primary,
        border_radius=ft.BorderRadius.all(999),
        padding=ft.Padding.symmetric(horizontal=9, vertical=5),
        tooltip=f"Profile ({profile.name})",
        ink=True,
        on_click=on_click,
    )


def main(page: ft.Page) -> None:
    """Flet 1.1.4 application main entry point (defaults to Standing Phone Mode)."""
    state = AppState()

    # Auto-connect to Live Google Calendar when local OAuth credentials & token are present
    if (
        state.calendar_adapter.credentials_path.exists()
        and state.calendar_adapter.token_path.exists()
    ):
        state.calendar_mode = "google"
        state.reload_data()

    page.title = "Warren — Everyday Spending & Habit Companion"
    page.window.width = PHONE_WIDTH
    page.window.height = PHONE_HEIGHT
    page.window.min_width = 360
    page.window.min_height = 680
    page.padding = 0

    last_applied_layout = {"mode": state.layout_mode}

    content_host = ft.Container(expand=True)

    def render() -> None:
        t = state.theme
        is_phone = state.is_phone

        # Resize window cleanly whenever layout_mode toggles (top bar or Settings)
        if last_applied_layout["mode"] != state.layout_mode:
            last_applied_layout["mode"] = state.layout_mode
            if is_phone:
                page.window.width = PHONE_WIDTH
                page.window.height = PHONE_HEIGHT
            else:
                page.window.width = LAPTOP_WIDTH
                page.window.height = LAPTOP_HEIGHT

        page.theme_mode = ft.ThemeMode.DARK if t.is_dark else ft.ThemeMode.LIGHT
        page.bgcolor = t.bg

        def _on_nav_change(e: ft.ControlEvent) -> None:
            state.show_profile_view = False
            state.active_nav_index = int(e.control.selected_index or 0)
            render()

        def _on_toggle_theme(_e: ft.ControlEvent) -> None:
            state.toggle_theme()
            render()

        def _on_toggle_layout(_e: ft.ControlEvent) -> None:
            state.toggle_layout_mode()
            render()

        def _on_toggle_profile(_e: ft.ControlEvent) -> None:
            state.show_profile_view = not state.show_profile_view
            state.profile_feedback = ""
            render()

        def _on_refresh_data(_e: ft.ControlEvent) -> None:
            state.reload_data()
            render()

        # Compact Top App Bar (shared across Phone & Laptop)
        brand_row_items: list[ft.Control] = [
            build_brand_logo(size=28 if is_phone else 30),
            ft.Text(
                "WARREN",
                size=14 if is_phone else 15,
                weight=ft.FontWeight.W_900,
                color=t.text_primary,
            ),
        ]
        if not is_phone:
            brand_row_items.append(
                build_badge(
                    "v004 · Laptop Mode",
                    bgcolor=t.surface_alt,
                    text_color=t.text_secondary,
                )
            )

        action_buttons: list[ft.Control] = [
            ft.IconButton(
                icon=ft.Icons.LAPTOP_MAC if is_phone else ft.Icons.SMARTPHONE,
                icon_color=t.blue_primary,
                icon_size=20,
                tooltip="Switch to Laptop Mode" if is_phone else "Switch to Phone Mode",
                on_click=_on_toggle_layout,
            ),
            ft.IconButton(
                icon=ft.Icons.LIGHT_MODE if t.is_dark else ft.Icons.DARK_MODE,
                icon_color=t.lime if t.is_dark else t.navy,
                icon_size=20,
                tooltip="Switch to Light Mode" if t.is_dark else "Switch to Dark Mode",
                on_click=_on_toggle_theme,
            ),
            _build_profile_top_button(state, _on_toggle_profile),
        ]

        top_bar = ft.Container(
            content=ft.Row(
                [
                    ft.Row(
                        brand_row_items,
                        spacing=8,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    ft.Row(
                        action_buttons,
                        spacing=4,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            bgcolor=t.bg,
            border=ft.Border.only(bottom=ft.BorderSide(1, t.border)),
            padding=ft.Padding.symmetric(
                horizontal=14 if is_phone else 22,
                vertical=6 if is_phone else 8,
            ),
        )

        content_host.bgcolor = t.bg
        content_host.padding = (
            ft.Padding.symmetric(horizontal=14, vertical=12)
            if is_phone
            else ft.Padding.all(22)
        )
        content_host.content = build_view_for_index(state.active_nav_index, state, render)

        if is_phone:
            page.navigation_bar = ft.NavigationBar(
                selected_index=state.active_nav_index,
                bgcolor=t.rail_bg,
                indicator_color=t.lime if t.is_dark else t.chip_bg,
                on_change=_on_nav_change,
                destinations=[
                    ft.NavigationBarDestination(
                        icon=ft.Icons.SHOW_CHART,
                        selected_icon=ft.Icons.SHOW_CHART,
                        label="Patterns",
                    ),
                    ft.NavigationBarDestination(
                        icon=ft.Icons.CALENDAR_MONTH,
                        selected_icon=ft.Icons.CALENDAR_MONTH,
                        label="Schedule",
                    ),
                    ft.NavigationBarDestination(
                        icon=ft.Icons.RECEIPT_LONG,
                        selected_icon=ft.Icons.RECEIPT_LONG,
                        label="Spending",
                    ),
                    ft.NavigationBarDestination(
                        icon=ft.Icons.CHAT_BUBBLE_OUTLINE,
                        selected_icon=ft.Icons.CHAT_BUBBLE,
                        label="Coach",
                    ),
                    ft.NavigationBarDestination(
                        icon=ft.Icons.SETTINGS_OUTLINED,
                        selected_icon=ft.Icons.SETTINGS,
                        label="Settings",
                    ),
                ],
            )
            layout: ft.Control = ft.Column(
                [top_bar, content_host],
                spacing=0,
                expand=True,
            )
        else:
            page.navigation_bar = None
            rail = ft.NavigationRail(
                selected_index=state.active_nav_index,
                label_type=ft.NavigationRailLabelType.ALL,
                min_width=90,
                bgcolor=t.rail_bg,
                indicator_color=t.lime if t.is_dark else t.chip_bg,
                leading=_build_rail_logo(state),
                trailing=ft.Column(
                    [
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
                        icon=ft.Icons.CHAT_BUBBLE_OUTLINE,
                        selected_icon=ft.Icons.CHAT_BUBBLE,
                        label="Coach",
                    ),
                    ft.NavigationRailDestination(
                        icon=ft.Icons.SETTINGS_OUTLINED,
                        selected_icon=ft.Icons.SETTINGS,
                        label="Settings",
                    ),
                ],
                on_change=_on_nav_change,
            )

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
