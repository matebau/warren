"""Security Print host wrapper for the native health screen (Android Health Connect or iOS Apple Health)."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import datetime
from pathlib import Path
from typing import Any

import flet as ft

from calendar_sync import local_tz
from platform_support import health_provider_name
from theme import ThemePalette, build_card, build_pill_button

try:
    from warren_health_connect import HealthConnect, SourceMode
    from warren_health_connect.health_view import FixtureCoverage, HealthPalette, create_health_view
    from warren_health_connect.longitudinal import HistoryRepository, LongitudinalHealth
except ImportError:
    HealthConnect = None  # type: ignore[assignment,misc]
    SourceMode = None  # type: ignore[assignment,misc]
    FixtureCoverage = None  # type: ignore[assignment,misc]
    HealthPalette = None  # type: ignore[assignment,misc]
    create_health_view = None  # type: ignore[assignment]
    HistoryRepository = None  # type: ignore[assignment,misc]
    LongitudinalHealth = None  # type: ignore[assignment,misc]


class HealthHostController:
    """Owns the health service, coordinator, and view lifecycle.

    Android reads the synthetic Demo Seeder source from Health Connect with a fixed
    demo cutoff. iOS reads the user's Apple Health store (``SourceMode.HEALTHKIT``)
    through the same bridge, with its own cache file and no demo fixture.
    """

    def __init__(
        self,
        page: ft.Page,
        storage_root: Path,
        get_palette: Callable[[], ThemePalette],
        *,
        is_android: bool,
        is_ios: bool = False,
        on_back_home: Callable[[], Awaitable[None]],
    ) -> None:
        self._page = page
        self._storage_root = storage_root
        self._get_palette = get_palette
        self._is_android = is_android
        self._is_ios = is_ios and not is_android
        self._on_back_home = on_back_home

        self._connector: Any = None
        self._history: Any = None
        self._mode: Any = None
        self._fixture: Any = None
        self._mounted_view: Any = None

        if (is_android or self._is_ios) and HealthConnect is not None and SourceMode is not None:
            self._connector = HealthConnect()
            self._mode = SourceMode.HEALTHKIT if self._is_ios else SourceMode.DEMO_SEEDER
            repo = HistoryRepository.for_source(storage_root, self._mode)
            self._history = LongitudinalHealth(self._connector, repo, source_mode=self._mode)
            if not self._is_ios:
                # Real Apple Health data has no sample cutoff, so iOS marks no partial day.
                self._fixture = FixtureCoverage(datetime(2026, 12, 5, 19, tzinfo=local_tz()))

        self._body_slot = ft.Column(expand=True, spacing=10, horizontal_alignment=ft.CrossAxisAlignment.STRETCH)
        self.control = ft.Column(
            [self._body_slot],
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
            return "Ready", health_provider_name(ios=self._is_ios)
        return "Phone only", "Open on phone"

    def apply_theme(self) -> None:
        if self._mounted_view is None:
            self._render_fallback()
        else:
            self._mounted_view.apply_theme()

    def _health_palette(self) -> HealthPalette:
        pal = self._get_palette()
        return HealthPalette(
            surface=pal.paper_tint, text=pal.ink, muted=pal.ink_muted, border=pal.line,
            accent=pal.intaglio, on_accent=pal.on_intaglio, error=pal.danger,
        )

    def _render_fallback(self) -> None:
        pal = self._get_palette()

        async def _go_home(_e) -> None:
            await self._on_back_home()

        self._body_slot.controls = [
            ft.ProgressBar() if self.is_native_ready else build_card(
                ft.Column(
                    [
                        ft.Text("Health data is available in the phone app", weight=ft.FontWeight.W_700, color=pal.ink),
                        build_pill_button("Back to Home", pal, variant="subtle", on_click=_go_home),
                    ],
                    spacing=10,
                    tight=True,
                ),
                pal,
            )
        ]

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
                embedded=True,
                get_palette=self._health_palette,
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
