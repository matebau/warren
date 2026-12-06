"""Security Print host wrapper for the native Android Finance Notifications & Ledger screen."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

import flet as ft

from theme import ThemePalette, build_badge, build_card, build_pill_button

try:
    from financial_ledger import DEMO_SCOPE, FinancialLedger
    from statement_import import StatementStore
    from warren_finance_notifications import FinanceNotifications
    from warren_finance_notifications.finance_view import create_financial_view
except ImportError:
    DEMO_SCOPE = None  # type: ignore[assignment]
    FinancialLedger = None  # type: ignore[assignment,misc]
    StatementStore = None  # type: ignore[assignment,misc]
    FinanceNotifications = None  # type: ignore[assignment,misc]
    create_financial_view = None  # type: ignore[assignment]


class FinanceHostController:
    """Owns the FinanceNotifications service, ledger, and view lifecycle."""

    def __init__(
        self,
        page: ft.Page,
        storage_root: Path,
        picker: ft.FilePicker,
        get_palette: Callable[[], ThemePalette],
        *,
        is_android: bool,
        on_open_import: Callable[[], Awaitable[None]],
        on_open_statements: Callable[[], Awaitable[None]] | None = None,
    ) -> None:
        self._page = page
        self._storage_root = storage_root
        self._picker = picker
        self._get_palette = get_palette
        self._is_android = is_android
        self._on_open_import = on_open_import
        self._on_open_statements = on_open_statements

        self._service: Any = None
        self._store: Any = None
        self._ledger: Any = None
        self._mounted_view: Any = None

        if (
            is_android
            and FinanceNotifications is not None
            and StatementStore is not None
            and FinancialLedger is not None
        ):
            self._service = FinanceNotifications()
            self._store = StatementStore(storage_root / "finance-statements")
            self._ledger = FinancialLedger(self._store, self._service)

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
        return self._service is not None and self._ledger is not None and self._store is not None

    def summary_text(self) -> tuple[str, str]:
        if self.is_native_ready:
            return "Ready", "Ledger & Alerts"
        return "Available", "Saved Revolut statements"

    def apply_theme(self) -> None:
        pal = self._get_palette()
        badge_text = "Ledger Active" if self.is_native_ready else "Desktop preview"
        badge_tone = "teal" if self.is_native_ready else "outline"
        statement_actions: list[ft.Control] = []
        if self._on_open_statements is not None:
            async def open_statements(_event) -> None:
                await self._on_open_statements()

            statement_actions.append(
                build_pill_button("Saved Revolut statements", pal, variant="outline", on_click=open_statements)
            )
        self._header_slot.content = build_card(
            ft.Column(
                [
                    ft.Row(
                        [
                            ft.Text("Finance Ledger", size=16, weight=ft.FontWeight.W_800, color=pal.ink, expand=True),
                            build_badge(badge_text, pal, tone=badge_tone),
                        ],
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    ft.Text(
                        "Review saved Revolut CSV statements and open the demo ledger.",
                        size=12,
                        color=pal.ink_muted,
                    ),
                    *statement_actions,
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

        async def _go_import(_e) -> None:
            await self._on_open_import()

        msg = (
            "Loading Finance Ledger..."
            if self.is_native_ready
            else (
                "The Android demo ledger runs on a phone. "
                "You can import Revolut CSV statements from Import & Receipts."
            )
        )
        self._body_slot.controls = [
            build_card(
                ft.Column(
                    [
                        ft.Icon(ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED, size=36, color=pal.intaglio),
                        ft.Text("Finance Notifications & Ledger", size=16, weight=ft.FontWeight.W_700, color=pal.ink),
                        ft.Text(msg, size=13, color=pal.ink_muted),
                        ft.Row(
                            [build_pill_button("Open Import & Receipts", pal, variant="primary", on_click=_go_import, expand=True)]
                        ),
                    ],
                    spacing=10,
                    tight=True,
                ),
                pal,
            )
        ]

    async def open_view(self) -> None:
        self.apply_theme()
        if not self.is_native_ready or create_financial_view is None or DEMO_SCOPE is None:
            return
        if self._mounted_view is None:
            self._mounted_view = create_financial_view(
                self._page,
                self._service,
                self._ledger,
                self._store,
                scope=DEMO_SCOPE,
                storage_root=self._storage_root,
                picker=self._picker,
                timezone="Europe/Budapest",
            )
            self._body_slot.controls = [self._mounted_view.control]
            await self._mounted_view.mount()
        else:
            await self._mounted_view.resume()

    async def on_resume(self) -> None:
        if self._mounted_view is not None:
            await self._mounted_view.resume()

    def on_pause(self) -> None:
        if self._mounted_view is not None:
            self._mounted_view.pause()

    def close_view(self) -> None:
        if self._mounted_view is not None:
            self._mounted_view.dispose()
            self._mounted_view = None
            self._render_fallback()
