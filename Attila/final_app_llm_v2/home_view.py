"""Security Print 'Home' landing screen for Warren Android."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime

import flet as ft

from calendar_sync import local_tz
from theme import (
    ThemePalette,
    build_badge,
    build_card,
    build_hero_card,
    build_kpi_tile,
    build_pill_button,
)


@dataclass(frozen=True, slots=True)
class HomeSnapshot:
    receipt_count: int
    statement_count: int
    today_events_count: int
    total_calendar_events: int
    best_free_window: str
    health_status: str
    health_subtext: str
    finance_status: str
    finance_subtext: str
    ai_ready: bool
    ai_model_label: str
    spend_7d_text: str = ""
    spend_subtext: str = ""
    pattern_highlight: str = ""


def create_home_view(
    get_palette: Callable[[], ThemePalette],
    get_snapshot: Callable[[], HomeSnapshot],
    on_navigate: Callable[[int], Awaitable[None]],
    *,
    is_android: bool = False,
) -> tuple[ft.Column, Callable[[], None]]:
    """Build Warren's Security Print starting screen ('Today's Pattern')."""
    body = ft.Column(spacing=14, scroll=ft.ScrollMode.AUTO, expand=True)

    async def _go(section_index: int) -> None:
        await on_navigate(section_index)

    def _nav_handler(section_index: int):
        async def _handler(_e) -> None:
            await _go(section_index)

        return _handler

    def rebuild() -> None:
        pal = get_palette()
        snap = get_snapshot()
        today_label = datetime.now(local_tz()).strftime("%A, %b %d")

        if snap.pattern_highlight:
            pattern_line = snap.pattern_highlight
        elif snap.today_events_count > 0:
            pattern_line = (
                f"{snap.today_events_count} event{'s' if snap.today_events_count != 1 else ''} today · "
                f"Best free window: {snap.best_free_window}"
            )
        elif snap.total_calendar_events > 0:
            pattern_line = f"Clear schedule today · {snap.total_calendar_events} synced events on device."
        else:
            pattern_line = (
                "Connect your phone calendar, Health Connect, or import receipts/Revolut CSV to read your daily pattern."
            )

        hero = build_hero_card(
            ft.Column(
                [
                    ft.Row(
                        [
                            build_badge("TODAY'S PATTERN", pal, tone="lime"),
                            ft.Text(today_label, size=12, color=pal.on_intaglio),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    ft.Text(
                        "EVERY DAY LEAVES A PATTERN.\nWARREN READS IT.",
                        size=20,
                        weight=ft.FontWeight.W_800,
                        color=pal.on_intaglio,
                    ),
                    ft.Text(pattern_line, size=13, color=pal.on_intaglio),
                    ft.Row(
                        [
                            build_pill_button(
                                "Open Warren Chat",
                                pal,
                                icon=ft.Icons.AUTO_AWESOME,
                                variant="lime",
                                on_click=_nav_handler(5),
                                expand=True,
                            )
                        ]
                    ),
                ],
                spacing=10,
                tight=True,
            ),
            pal,
        )

        # 2x2 compact KPI grid (real analytics when available, zero stale PDF wording)
        if snap.spend_7d_text:
            spend_label = "7-Day Spend"
            spend_val = snap.spend_7d_text
            spend_sub = snap.spend_subtext or f"{snap.receipt_count} rec · {snap.statement_count} csv"
        else:
            spend_label = "Imports"
            spend_val = f"{snap.receipt_count} rec · {snap.statement_count} csv"
            spend_sub = "Receipts & Revolut"
        cal_val = f"{snap.today_events_count} today" if snap.total_calendar_events else "Not synced"
        cal_sub = snap.best_free_window if snap.total_calendar_events else "Tap to connect"

        kpi_row_1 = ft.Row(
            [
                build_kpi_tile(
                    spend_label,
                    spend_val,
                    spend_sub,
                    pal,
                    accent=pal.intaglio,
                    on_click=_nav_handler(1),
                ),
                build_kpi_tile(
                    "Calendar",
                    cal_val,
                    cal_sub,
                    pal,
                    accent=pal.teal_ink if snap.total_calendar_events else pal.ink_muted,
                    on_click=_nav_handler(3),
                ),
            ],
            spacing=10,
        )
        kpi_row_2 = ft.Row(
            [
                build_kpi_tile(
                    "Health",
                    snap.health_status,
                    snap.health_subtext,
                    pal,
                    accent=pal.teal_ink,
                    on_click=_nav_handler(4),
                ),
                build_kpi_tile(
                    "Finance",
                    snap.finance_status,
                    snap.finance_subtext,
                    pal,
                    accent=pal.intaglio,
                    on_click=_nav_handler(2),
                ),
            ],
            spacing=10,
        )

        quick_actions = build_card(
            ft.Column(
                [
                    ft.Text("QUICK ACTIONS", size=11, weight=ft.FontWeight.W_700, color=pal.ink_muted),
                    ft.Row(
                        [
                            build_pill_button(
                                "Scan receipt" if is_android else "Upload receipt",
                                pal,
                                icon=ft.Icons.CAMERA_ALT_OUTLINED if is_android else ft.Icons.UPLOAD_FILE,
                                variant="primary",
                                height=42,
                                on_click=_nav_handler(1),
                            ),
                            build_pill_button(
                                "Calendar",
                                pal,
                                icon=ft.Icons.CALENDAR_MONTH,
                                variant="outline",
                                height=42,
                                on_click=_nav_handler(3),
                            ),
                            build_pill_button(
                                "Health",
                                pal,
                                icon=ft.Icons.MONITOR_HEART_OUTLINED,
                                variant="outline",
                                height=42,
                                on_click=_nav_handler(4),
                            ),
                            build_pill_button(
                                "Finance",
                                pal,
                                icon=ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED,
                                variant="outline",
                                height=42,
                                on_click=_nav_handler(2),
                            ),
                        ],
                        wrap=True,
                        spacing=8,
                        run_spacing=8,
                    ),
                ],
                spacing=10,
                tight=True,
            ),
            pal,
        )

        ai_badge = build_badge("API Ready" if snap.ai_ready else "Set API Key", pal, tone="teal" if snap.ai_ready else "outline")
        status_card = build_card(
            ft.Row(
                [
                    ft.Column(
                        [
                            ft.Text("AI Engine & Settings", size=14, weight=ft.FontWeight.W_700, color=pal.ink),
                            ft.Text(
                                f"Model: {snap.ai_model_label} · Theme: {pal.mode.title()}",
                                size=12,
                                color=pal.ink_muted,
                                max_lines=1,
                                overflow=ft.TextOverflow.ELLIPSIS,
                            ),
                        ],
                        spacing=2,
                        expand=True,
                    ),
                    ai_badge,
                ],
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            pal,
            padding=14,
            radius=16,
            tinted=False,
        )
        status_card.on_click = _nav_handler(6)

        body.controls = [hero, kpi_row_1, kpi_row_2, quick_actions, status_card]

    rebuild()
    return body, rebuild
