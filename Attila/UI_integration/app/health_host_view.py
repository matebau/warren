"""Security Print host wrapper for the native Android Health Connect screen."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import datetime
from pathlib import Path
from typing import Any

import flet as ft

from calendar_sync import local_tz
from theme import ThemePalette, build_badge, build_card, build_pill_button

try:
    from warren_health_connect import HealthConnect, SourceMode
    from warren_health_connect.health_view import FixtureCoverage, create_health_view
    from warren_health_connect.longitudinal import HistoryRepository, LongitudinalHealth
except ImportError:
    HealthConnect = None  # type: ignore[assignment,misc]
    SourceMode = None  # type: ignore[assignment,misc]
    FixtureCoverage = None  # type: ignore[assignment,misc]
    create_health_view = None  # type: ignore[assignment]
    HistoryRepository = None  # type: ignore[assignment,misc]
    LongitudinalHealth = None  # type: ignore[assignment,misc]


class HealthHostController:
    """Owns the Health Connect service, coordinator, and view lifecycle."""

    def __init__(
        self,
        page: ft.Page,
        storage_root: Path,
        get_palette: Callable[[], ThemePalette],
        *,
        is_android: bool,
        on_back_home: Callable[[], Awaitable[None]],
    ) -> None:
        self._page = page
        self._storage_root = storage_root
        self._get_palette = get_palette
        self._is_android = is_android
        self._on_back_home = on_back_home

        self._connector: Any = None
        self._history: Any = None
        self._mode: Any = None
        self._fixture: Any = None
        self._mounted_view: Any = None

        if is_android and HealthConnect is not None and SourceMode is not None:
            self._connector = HealthConnect()
            self._mode = SourceMode.DEMO_SEEDER
            repo = HistoryRepository.for_source(storage_root, self._mode)
            self._history = LongitudinalHealth(self._connector, repo, source_mode=self._mode)
            self._fixture = FixtureCoverage(datetime(2026, 12, 5, 19, tzinfo=local_tz()))

        self._header_slot = ft.Container()
        self._body_slot = ft.Column(expand=True, spacing=10)
        self.control = ft.Column(
            [self._header_slot, self._body_slot],
            expand=True,
            spacing=10,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )
        self.apply_theme()

    @property
    def is_native_ready(self) -> bool:
        return self._connector is not None and self._history is not None

    def summary_text(self) -> tuple[str, str]:
        if self.is_native_ready:
            return "Ready", "Health Connect"
        return "Android only", "Connect on phone"

    def apply_theme(self) -> None:
        pal = self._get_palette()
        badge_text = "Health Connect" if self.is_native_ready else "Desktop preview"
        badge_tone = "teal" if self.is_native_ready else "outline"
        self._header_slot.content = build_card(
            ft.Column(
                [
                    ft.Row(
                        [
                            ft.Text("Health Data", size=16, weight=ft.FontWeight.W_800, color=pal.ink, expand=True),
                            build_badge(badge_text, pal, tone=badge_tone),
                        ],
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    ft.Text(
                        "Steps, Sleep sessions, and Exercise from Android Health Connect (read-only, stored locally).",
                        size=12,
                        color=pal.ink_muted,
                    ),
                ],
                spacing=4,
                tight=True,
            ),
            pal,
            padding=14,
            radius=16,
        )
        if self._mounted_view is None:
            self._render_fallback()

    def _render_fallback(self) -> None:
        pal = self._get_palette()

        async def _go_home(_e) -> None:
            await self._on_back_home()

        if self.is_native_ready:
            msg = "Loading Health Connect view..."
        else:
            msg = (
                "Health Connect reads Steps, Sleep, and Exercise directly on Android 9+ phones. "
                "Install the Warren Android APK to grant read-only Health Connect permissions."
            )
        self._body_slot.controls = [
            build_card(
                ft.Column(
                    [
                        ft.Icon(ft.Icons.MONITOR_HEART_OUTLINED, size=36, color=pal.teal),
                        ft.Text("On-Device Health Connect", size=16, weight=ft.FontWeight.W_700, color=pal.ink),
                        ft.Text(msg, size=13, color=pal.ink_muted),
                        ft.Row(
                            [build_pill_button("Back to Home", pal, variant="outline", on_click=_go_home, expand=True)]
                        ),
                    ],
                    spacing=10,
                    tight=True,
                ),
                pal,
            )
        ]

    async def analytics_history(self):
        """Return the same permission-checked projection used by the Health screen."""
        if self._history is not None:
            return await self._history.get_history()
        return None

    async def open_view(self) -> None:
        self.apply_theme()
        if not self.is_native_ready or create_health_view is None:
            return
        if self._mounted_view is None:
            self._mounted_view = create_health_view(
                self._page,
                self._connector,
                self._history,
                source_mode=self._mode,
                fixture=self._fixture,
                on_back=self._on_back_home,
            )
            self._body_slot.controls = [self._mounted_view.control]
            await self._mounted_view.mount()
        else:
            await self._mounted_view.resume()

    async def on_resume(self) -> None:
        if not self.is_native_ready:
            return
        opened = self._mounted_view
        if opened is None:
            await self._history.on_resume()
            return
        await opened.resume()
        if self._mounted_view is opened and not getattr(opened, "operation_pending", False):
            await self._history.on_resume()
            if self._mounted_view is opened:
                await opened.resume()

    def on_pause(self) -> None:
        if self._mounted_view is not None:
            self._mounted_view.pause()
        if self._history is not None:
            self._history.on_pause()

    def close_view(self) -> None:
        if self._mounted_view is not None:
            self._mounted_view.dispose()
            self._mounted_view = None
            self._render_fallback()
