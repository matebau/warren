"""Consumer Finance dashboard for the unified Warren host."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from datetime import date, datetime, timedelta
from inspect import isawaitable
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import flet as ft

from theme import ThemePalette, build_card, build_hero_card, build_pill_button

try:
    from finance_dashboard_model import (
        DEMO_END, DEMO_START, DEMO_TIMEZONE, dashboard_projection, format_money, merchant_category, seed_sample,
    )
    from finance_tracking import PaymentTracking
    from financial_ledger import DEMO_SCOPE, FinancialLedger, LedgerView, SourcePermissions, Transaction
    from revolut_statement_flow import REVOLUT_SCOPE
    from statement_import import StatementStore
    from warren_finance_notifications import FinanceNotifications
    from warren_finance_notifications.finance_view_model import DateRange, MAX_DAYS, picker_date, preset_range
except ImportError:
    FinancialLedger = None  # type: ignore[assignment,misc]
    StatementStore = None  # type: ignore[assignment,misc]


_DAY = timedelta(days=1)
_PAGE_DAYS = 7
_PAGE_TRANSACTIONS = 15


class FinanceHostController:
    """Owns the Finance screen, statement query lifecycle, and a single native service."""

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
        statement_store: StatementStore | None = None,
    ) -> None:
        self._page = page
        self._storage_root = storage_root
        self._get_palette = get_palette
        self._on_open_import = on_open_import
        self._on_open_statements = on_open_statements
        self._service = FinanceNotifications() if is_android and FinancialLedger is not None else None
        self._tracking = PaymentTracking(page, self._service, get_palette) if self._service is not None else None
        self._store = statement_store
        if self._store is None and StatementStore is not None:
            self._store = StatementStore(storage_root / "finance-statements")
        self._ledger = FinancialLedger(self._store) if self._store is not None and FinancialLedger is not None else None
        self._active = False
        self._lifecycle = 0
        self._revision = 0
        self._load_lock = asyncio.Lock()
        self._scope = None
        self._period: int | str = 7
        self._range: DateRange | None = None
        self._view: LedgerView | None = None
        self._currency: str | None = None
        self._chart = "daily"
        self._day_page = 0
        self._transaction_limit = _PAGE_TRANSACTIONS
        self._timezone = "Europe/Budapest"
        self._notice = ""
        self._loading = False
        self.control = ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=12)
        self.apply_theme()

    @property
    def is_native_ready(self) -> bool:
        return self._service is not None

    def summary_text(self) -> tuple[str, str]:
        if self._ledger is None:
            return "Unavailable", "Statement spending"
        return "Available", "Statement spending"

    def apply_theme(self) -> None:
        self._render()
        if self._tracking is not None:
            self._tracking.apply_theme()

    async def open_view(self) -> None:
        await self.on_resume()

    async def on_resume(self) -> None:
        self._active = True
        self._lifecycle += 1
        self._request_view()
        if self._tracking is not None:
            self._page.run_task(self._resume_tracking, self._lifecycle)

    async def _resume_tracking(self, lifecycle: int) -> None:
        if self._active and lifecycle == self._lifecycle and self._tracking is not None:
            await self._tracking.resume()

    def on_pause(self) -> None:
        self._active = False
        self._lifecycle += 1
        self._invalidate()
        if self._tracking is not None:
            self._tracking.pause()
        self._render()

    def close_view(self) -> None:
        self.on_pause()
        if self._tracking is not None:
            self._tracking.dispose()

    def statement_imported(self) -> None:
        """Show the latest saved personal days after a successful import."""
        if self._ledger is not None:
            self._select_scope(REVOLUT_SCOPE, period="latest")

    def _invalidate(self) -> None:
        self._revision += 1
        self._view = None
        self._loading = False
        if self._ledger is not None:
            self._ledger.invalidate(statement=True, notification=False)

    def _request_view(self) -> None:
        self._invalidate()
        self._notice = ""
        if self._active and self._ledger is not None:
            self._loading = True
            self._page.run_task(self._load, self._revision)
        self._render()

    def _current(self, revision: int) -> bool:
        return self._active and revision == self._revision

    def _range_for(self, scope, timezone: str, period: int | str, bounds) -> DateRange:
        today = datetime.now(ZoneInfo(timezone)).date()
        if period == "custom" and self._range is not None:
            return self._range
        if period == "full":
            return DateRange(DEMO_START, DEMO_END)
        if period == "latest" and bounds is not None:
            today = bounds[1]
        elif scope == DEMO_SCOPE and today >= DEMO_END + timedelta(days=6):
            today = DEMO_END - _DAY
        return preset_range(period if isinstance(period, int) else 7, today)

    async def _load(self, revision: int) -> None:
        async with self._load_lock:
            if not self._current(revision):
                return
            try:
                scope = self._scope
                personal_batches = ()
                if scope in (None, REVOLUT_SCOPE):
                    personal_batches = await asyncio.to_thread(self._store.list_import_batches, REVOLUT_SCOPE)
                    if scope is None:
                        scope = REVOLUT_SCOPE if personal_batches else DEMO_SCOPE
                if not self._current(revision):
                    return

                if scope == DEMO_SCOPE:
                    await asyncio.to_thread(seed_sample, self._store, self._storage_root)
                if not self._current(revision):
                    return
                timezone = personal_batches[0].timezone if personal_batches else DEMO_TIMEZONE
                bounds = None
                if scope == REVOLUT_SCOPE and personal_batches:
                    bounds = await asyncio.to_thread(self._store.statement_date_bounds, REVOLUT_SCOPE)
                if not self._current(revision):
                    return
                period = self._period
                today = datetime.now(ZoneInfo(timezone)).date()
                if bounds is not None and period == 7 and self._range is None and bounds[1] < today - 6 * _DAY:
                    period = "latest"
                selected_dates = self._range_for(scope, timezone, period, bounds)
                view = await self._ledger.read_view(
                    scope, start_date=selected_dates.start, end_date=selected_dates.end, timezone=timezone,
                    permissions=SourcePermissions(statement=True, synthetic_notifications=False),
                )
            except (OSError, RuntimeError, ValueError, ZoneInfoNotFoundError):
                if self._current(revision):
                    self._loading = False
                    self._notice = "Could not load spending. Try again."
                    self._render()
                return

            if not self._current(revision):
                return
            self._scope = scope
            self._range = selected_dates
            self._period = period
            self._timezone = timezone
            self._view = view
            self._loading = False
            available = {item.currency for item in view.transactions}
            if available and self._currency not in available:
                self._currency = "HUF" if "HUF" in available else min(available)
            self._render()

    def _select_scope(self, scope, *, period: int | str = 7) -> None:
        self._scope = scope
        self._period = period
        self._range = None
        self._currency = None
        self._day_page = 0
        self._transaction_limit = _PAGE_TRANSACTIONS
        self._request_view()

    def _select_period(self, period: int | str) -> None:
        self._period = period
        self._day_page = 0
        self._transaction_limit = _PAGE_TRANSACTIONS
        if period == "custom":
            self._render()
        else:
            self._request_view()

    def _select_currency(self, currency: str) -> None:
        self._currency = currency
        self._day_page = 0
        self._transaction_limit = _PAGE_TRANSACTIONS
        self._render()

    def _pick_date(self, *, first: bool) -> None:
        if self._range is None:
            return
        scope, zone = self._scope, ZoneInfo(self._timezone)
        selected = self._range.start if first else self._range.last
        today = datetime.now(zone).date()

        async def changed(event) -> None:
            if not self._active or self._scope != scope or self._period != "custom":
                return
            try:
                picked = picker_date(event.control.value, zone)
                start = picked if first else self._range.start
                last = self._range.last if first else picked
                self._range = DateRange(start, last + _DAY)
            except ValueError:
                self._notice = f"Choose a start and end within {MAX_DAYS} days."
                self._render()
                return
            self._select_period("custom")
            self._request_view()

        self._page.show_dialog(ft.DatePicker(
            modal=True, first_date=min(date(2000, 1, 1), self._range.start), last_date=max(today, self._range.last),
            current_date=today, value=selected, on_change=changed,
            help_text="Spending start date" if first else "Spending end date",
        ))

    def _step_chart(self, step: int) -> None:
        self._day_page += step
        self._render()

    def _select_chart(self, chart: str) -> None:
        self._chart = chart
        self._render()

    async def _open_import(self, _event) -> None:
        await self._on_open_import()

    async def _open_saved(self, _event) -> None:
        if self._on_open_statements is not None:
            await self._on_open_statements()

    @staticmethod
    def _row(controls: list[ft.Control]) -> ft.Row:
        return ft.Row(controls, wrap=True, spacing=6, run_spacing=6)

    @staticmethod
    def _action(handler):
        # Flet dispatches synchronous callbacks on worker threads. Keep view-state
        # mutations on the same event loop as the scope and lifecycle checks.
        async def click(event) -> None:
            result = handler(event)
            if isawaitable(result):
                await result

        return click

    def _chip(self, text, palette, handler, *, selected=False) -> ft.Control:
        return build_pill_button(text, palette, variant="primary" if selected else "outline", height=36,
                                 on_click=self._action(handler))

    def _period_controls(self, palette) -> list[ft.Control]:
        buttons = [
            self._chip(label, palette, lambda _e, value=period: self._select_period(value), selected=period == self._period)
            for period, label in ((7, "7 days"), (30, "30 days"), (90, "90 days"), ("custom", "Custom"))
        ]
        if self._scope == DEMO_SCOPE:
            buttons.append(self._chip("Full sample", palette, lambda _: self._select_period("full"), selected=self._period == "full"))
        elif self._scope == REVOLUT_SCOPE:
            buttons.append(self._chip("Latest saved days", palette, lambda _: self._select_period("latest"), selected=self._period == "latest"))
        controls: list[ft.Control] = [self._row(buttons)]
        if self._range is not None:
            if self._period == "custom":
                controls.append(self._row([
                    self._chip(f"Start {self._range.start:%d %b %Y}", palette, lambda _: self._pick_date(first=True)),
                    self._chip(f"End {self._range.last:%d %b %Y}", palette, lambda _: self._pick_date(first=False)),
                ]))
            dates = f"{self._range.start:%d %b %Y} – {self._range.last:%d %b %Y}"
            today = datetime.now(ZoneInfo(self._timezone)).date()
            if self._range.start <= today <= self._range.last:
                dates += " · Today is partial"
            controls.append(ft.Text(dates, color=palette.ink_muted, size=12))
        return controls

    def _hero(self, projection, currency: str, palette) -> ft.Control:
        amount = format_money(projection.confirmed_minor, currency) if projection.confirmed_minor is not None else "Unavailable"
        entries = [
            ft.Text("Total spending", size=13, weight=ft.FontWeight.W_700, color=palette.on_intaglio),
            ft.Text(amount, size=29, weight=ft.FontWeight.W_800, color=palette.on_intaglio),
        ]
        if projection.purchase_count:
            count = projection.purchase_count
            label = "card purchase" if count == 1 else "card purchases"
            entries.append(ft.Text(f"{count} confirmed {label}", color=palette.on_intaglio))
        elif projection.confirmed_minor is not None:
            entries.append(ft.Text("No recorded card spending in this period.", color=palette.on_intaglio))
        elif projection.complete:
            entries.append(ft.Text("No statement rows in this period.", color=palette.on_intaglio))
        for label, amount_minor in (
            ("Fees", projection.fee_minor), ("Refunds", projection.refund_minor), ("Provisional", projection.provisional_minor),
        ):
            if amount_minor:
                entries.append(ft.Text(f"{label} · {format_money(amount_minor, currency)}", color=palette.on_intaglio))
        return build_hero_card(ft.Column(entries, spacing=4, tight=True), palette, padding=16)

    def _daily_chart(self, projection, currency: str, palette) -> list[ft.Control]:
        days = projection.days
        end = len(days) - self._day_page * _PAGE_DAYS
        start = max(0, end - _PAGE_DAYS)
        shown = days[start:end]
        if not shown:
            return [ft.Text("Daily data is unavailable.", size=13, color=palette.ink_muted)]
        top = max((item.confirmed_minor or 0 for item in days), default=0)

        def bar(item):
            amount = item.confirmed_minor
            label = "No statement rows" if amount is None else format_money(amount, currency)
            height = round(76 * amount / top) if amount and top else 2
            color = palette.line if amount is None else palette.teal_ink
            return ft.Column([
                ft.Container(
                    height=78, alignment=ft.Alignment.BOTTOM_CENTER,
                    content=ft.Container(width=14, height=max(2, height), bgcolor=color,
                                         border_radius=3, tooltip=f"{item.day:%d %b %Y} · {label}"),
                ),
                ft.Text(item.day.strftime("%d %b"), size=9, color=palette.ink_muted,
                        text_align=ft.TextAlign.CENTER, max_lines=1),
            ], expand=True, horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=4, tight=True)

        controls: list[ft.Control] = [
            ft.Text(f"Scale · {format_money(0, currency)} to {format_money(top, currency)}",
                    size=11, color=palette.ink_muted),
            ft.Row([bar(item) for item in shown], spacing=4),
            ft.Text("Gray marks days without statement rows.", size=11, color=palette.ink_muted),
        ]
        if len(days) > _PAGE_DAYS:
            controls.append(self._row([
                ft.TextButton("Earlier days", disabled=start == 0, on_click=self._action(lambda _: self._step_chart(1))),
                ft.TextButton("Later days", disabled=self._day_page == 0, on_click=self._action(lambda _: self._step_chart(-1))),
            ]))
        return controls

    def _category_chart(self, projection, currency: str, palette) -> list[ft.Control]:
        if not projection.categories:
            return [ft.Text("No recorded purchase categories in this period.", size=13, color=palette.ink_muted)]
        largest = max(item.amount_minor for item in projection.categories)
        controls: list[ft.Control] = []
        for item in projection.categories:
            controls.extend([
                ft.Row([
                    ft.Text(item.name, expand=True, size=12, color=palette.ink),
                    ft.Text(format_money(item.amount_minor, currency), size=12, color=palette.ink),
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                ft.ProgressBar(value=item.amount_minor / largest, bar_height=6,
                               color=palette.teal_ink, bgcolor=palette.line),
            ])
        controls.append(ft.Text("Categories are estimated from merchant names.", size=11, color=palette.ink_muted))
        return controls

    def _show_more(self, _event) -> None:
        self._transaction_limit += _PAGE_TRANSACTIONS
        self._render()

    def _entry(self, item: Transaction, palette) -> ft.Control:
        category = (merchant_category(item.description) if item.classification == "card_purchase"
                    else item.classification.replace("_", " ").capitalize())
        when = item.initiated_at or item.observed_at
        details = when.astimezone(ZoneInfo(self._timezone)).strftime("%d %b · %H:%M") if when else f"{item.local_date:%d %b}"
        markers = {"provisional": "Provisional", "ambiguous": "Needs review"}
        marker = markers.get(item.confidence)
        if marker is not None:
            details += f" · {marker}"
        return ft.Row([
            ft.Column([
                ft.Text(item.description or "Unknown merchant", size=13, color=palette.ink,
                        weight=ft.FontWeight.W_700, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS),
                ft.Text(f"{category} · {details}", size=11, color=palette.ink_muted),
            ], expand=True, spacing=2, tight=True),
            ft.Text(format_money(item.amount_minor, item.currency), size=12,
                    weight=ft.FontWeight.W_700, color=palette.ink),
        ], vertical_alignment=ft.CrossAxisAlignment.START)

    def _render(self) -> None:
        palette = self._get_palette()
        if self._ledger is None:
            self.control.controls = [
                ft.Text("Spending is unavailable on this installation.", color=palette.ink_muted),
                self._chip("Import statement", palette, self._open_import),
            ]
            self._update()
            return

        scope = self._scope
        controls: list[ft.Control] = [
            self._row([
                self._chip("Sample data", palette, lambda _: self._select_scope(DEMO_SCOPE), selected=scope == DEMO_SCOPE),
                self._chip("My spending", palette, lambda _: self._select_scope(REVOLUT_SCOPE), selected=scope == REVOLUT_SCOPE),
            ]),
            *self._period_controls(palette),
        ]
        if self._notice:
            controls.append(ft.Text(self._notice, color=palette.ink_muted, size=13))
        view = self._view
        if self._loading:
            controls.append(ft.Text("Loading spending…", color=palette.ink_muted, size=13))
        if view is not None:
            currency = self._currency or "HUF"
            currencies = sorted({item.currency for item in view.transactions})
            if len(currencies) > 1:
                controls.append(self._row([
                    self._chip(code, palette, lambda _e, value=code: self._select_currency(value), selected=code == currency)
                    for code in currencies
                ]))
            projection = dashboard_projection(view, currency)
            controls.append(self._hero(projection, currency, palette))
            note = ("Spending is from saved statements. Bank coverage may have gaps."
                    if projection.complete else "Statement data is unavailable for this period.")
            controls.append(ft.Text(note, color=palette.ink_muted, size=11))
            chart_choices = self._row([
                self._chip("Daily", palette, lambda _: self._select_chart("daily"), selected=self._chart == "daily"),
                self._chip("Categories", palette, lambda _: self._select_chart("categories"), selected=self._chart == "categories"),
            ])
            chart = (self._daily_chart(projection, currency, palette) if self._chart == "daily"
                     else self._category_chart(projection, currency, palette))
            controls.append(build_card(ft.Column([chart_choices, *chart], spacing=8, tight=True), palette, padding=12))
            recent = [
                ft.Text("Recent transactions", size=15, color=palette.ink, weight=ft.FontWeight.W_800),
                *(self._entry(item, palette) for item in projection.transactions[:self._transaction_limit]),
            ]
            if not projection.transactions:
                recent.append(ft.Text("No saved transactions in this period.", size=13, color=palette.ink_muted))
            if len(projection.transactions) > self._transaction_limit:
                recent.append(ft.TextButton("Show more transactions", on_click=self._action(self._show_more)))
            controls.append(build_card(ft.Column(recent, spacing=9, tight=True), palette, padding=12))

        actions = [self._chip("Import statement", palette, self._open_import)]
        if self._on_open_statements is not None:
            actions.append(self._chip("Saved statements", palette, self._open_saved))
        actions.append(ft.TextButton("Refresh spending", on_click=self._action(lambda _: self._request_view()), disabled=self._loading))
        controls.append(self._row(actions))
        if self._tracking is not None:
            # Give an active native tracking session an always-visible stop control near the overview.
            tracking_index = next((index + 1 for index, control in enumerate(controls)
                                   if isinstance(control, ft.Container)), len(controls))
            controls.insert(tracking_index, self._tracking.control)
        self.control.controls = controls
        self._update()

    def _update(self) -> None:
        try:
            if self.control.page is self._page:
                self.control.update()
        except RuntimeError:
            pass
