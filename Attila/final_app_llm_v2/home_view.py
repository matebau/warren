"""Warren home screen."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime

import flet as ft

from calendar_sync import local_tz
from theme import ThemePalette, build_card, build_pill_button


@dataclass(frozen=True, slots=True)
class HomeSnapshot:
    has_calendar: bool = False
    next_event: str = ""
    next_event_time: str = ""
    free_window: str = ""
    spending: str = ""
    health: str = ""
    health_detail: str = ""


def create_home_view(
    get_palette: Callable[[], ThemePalette],
    get_snapshot: Callable[[], HomeSnapshot],
    on_navigate: Callable[[int], Awaitable[None]],
    *,
    is_android: bool = False,
    on_scan: Callable[[object], Awaitable[None]] | None = None,
) -> tuple[ft.Column, Callable[[], None]]:
    body = ft.Column(
        spacing=12, scroll=ft.ScrollMode.AUTO, expand=True,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
    )

    def navigate(section_index: int):
        async def handler(_event) -> None:
            await on_navigate(section_index)

        return handler

    def rebuild() -> None:
        pal = get_palette()
        snap = get_snapshot()
        now = datetime.now(local_tz())
        schedule = []
        if snap.next_event:
            schedule.append(ft.Text(snap.next_event, size=17, weight=ft.FontWeight.W_600, color=pal.ink))
            if snap.next_event_time:
                schedule.append(ft.Text(snap.next_event_time, size=13, color=pal.ink_muted))
        else:
            summary = "No upcoming events today" if snap.has_calendar else "Add a calendar to see your schedule"
            schedule.append(ft.Text(summary, size=14, color=pal.ink_muted))
        if snap.free_window:
            schedule.append(ft.Text(f"Next free window · {snap.free_window}", size=14, color=pal.ink))
        schedule.append(build_pill_button(
            "View calendar" if snap.has_calendar else "Connect calendar", pal,
            variant="subtle", on_click=navigate(3),
        ))

        def metric(label: str, value: str, detail: str, section: int, icon: ft.IconData) -> ft.Container:
            card = build_card(
                ft.Row(
                    [
                        ft.Icon(icon, color=pal.ink_muted, size=20),
                        ft.Column(
                            [
                                ft.Text(label, size=13, color=pal.ink_muted),
                                ft.Text(value, size=16, weight=ft.FontWeight.W_600, color=pal.ink),
                                ft.Text(detail, size=13, color=pal.ink_muted, visible=bool(detail)),
                            ],
                            expand=True,
                            spacing=3,
                        ),
                        ft.Icon(ft.Icons.CHEVRON_RIGHT, color=pal.ink_muted, size=20),
                    ],
                    spacing=12,
                ),
                pal,
            )
            card.on_click = navigate(section)
            return card

        body.controls = [
            build_card(
                ft.Column(
                    [
                        ft.Text("Today", size=22, weight=ft.FontWeight.W_700, color=pal.ink),
                        ft.Text(f"{now:%A}, {now.day} {now:%B}", size=13, color=pal.ink_muted),
                        ft.Divider(height=12, color=pal.line),
                        *schedule,
                    ],
                    spacing=6,
                ),
                pal,
            ),
            ft.Row(
                [
                    build_pill_button(
                        "Scan receipt" if is_android else "Choose photo",
                        pal, icon=ft.Icons.CAMERA_ALT_OUTLINED if is_android else ft.Icons.PHOTO_LIBRARY_OUTLINED,
                        variant="primary", on_click=on_scan or navigate(1),
                    ),
                    build_pill_button(
                        "Ask Warren", pal, icon=ft.Icons.AUTO_AWESOME_OUTLINED,
                        variant="outline", on_click=navigate(5),
                    ),
                ],
                wrap=True,
                spacing=8,
                run_spacing=8,
            ),
            metric("Spending · Last 7 days", snap.spending or "No spending recorded", "", 2,
                   ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED),
            metric("Health", snap.health or "No recent health data", snap.health_detail, 4,
                   ft.Icons.MONITOR_HEART_OUTLINED),
        ]

    rebuild()
    return body, rebuild
