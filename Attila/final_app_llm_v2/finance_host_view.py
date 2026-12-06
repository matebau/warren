"""Consumer Finance dashboard for the unified Warren host."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from datetime import date, datetime, timedelta
from inspect import isawaitable
from itertools import groupby
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import flet as ft

from theme import ThemePalette, build_card, build_pill_button

try:
    from finance_dashboard_model import (
        DEMO_END, DEMO_START, DEMO_TIMEZONE, DashboardProjection, dashboard_projection, format_money,
        merchant_category, seed_sample,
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


IOS_TRACKING_NOTICE = (
    "Automatic payment capture isn't available on iOS — Apple doesn't let apps read other apps' "
    "notifications. Import your bank statement instead."
)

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
        is_ios: bool = False,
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
        # iOS cannot read other apps' notifications: show the same section, disabled, with a pointer to Import.
        self._ios_notice = is_ios and FinancialLedger is not None
        self._store = statement_store
        if self._store is None and StatementStore is not None:
            self._store = StatementStore(storage_root / "finance-statements")
        self._ledger = FinancialLedger(self._store) if self._store is not None and FinancialLedger is not None else None
        self._active = False
        self._lifecycle = 0
        self._revision = 0
        self._load_lock = asyncio.Lock()
        self._scope = REVOLUT_SCOPE if self._ledger is not None else None
        self._has_statements = False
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
        self._show_details = False
        self.control = ft.Column(
            expand=True, scroll=ft.ScrollMode.AUTO, spacing=16,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )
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
                if scope == REVOLUT_SCOPE:
                    personal_batches = await asyncio.to_thread(self._store.list_import_batches, REVOLUT_SCOPE)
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
                    self._notice = "Could not load spending."
                    self._render()
                return

            if not self._current(revision):
                return
            self._scope = scope
            self._has_statements = bool(personal_batches)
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
        if scope != self._scope:
            self._show_details = False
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

    def _menu(self, label: str, palette: ThemePalette, options, selected, on_select) -> ft.PopupMenuButton:
        return ft.PopupMenuButton(
            content=ft.Container(
                height=44,
                padding=ft.Padding.symmetric(horizontal=8),
                content=ft.Row([
                    ft.Text(label, size=13, weight=ft.FontWeight.W_600, color=palette.ink),
                    ft.Icon(ft.Icons.EXPAND_MORE, size=17, color=palette.ink_muted),
                ], tight=True, spacing=4),
            ),
            items=[
                ft.PopupMenuItem(
                    content=caption, checked=value == selected,
                    on_click=self._action(lambda _event, choice=value: on_select(choice)),
                )
                for value, caption in options
            ],
            bgcolor=palette.paper_tint,
            menu_position=ft.PopupMenuPosition.UNDER,
        )

    def _period_controls(self, palette: ThemePalette) -> list[ft.Control]:
        periods = [(7, "Last 7 days"), (30, "Last 30 days"), (90, "Last 90 days"), ("custom", "Custom range")]
        if self._scope == DEMO_SCOPE:
            periods.append(("full", "Full sample"))
        else:
            periods.append(("latest", "Latest saved days"))
        sources = [(REVOLUT_SCOPE, "My spending"), (DEMO_SCOPE, "Sample data")]
        controls: list[ft.Control] = [
            self._row([
                self._menu(dict(sources)[self._scope], palette, sources, self._scope, self._select_scope),
                self._menu(dict(periods)[self._period], palette, periods, self._period, self._select_period),
            ]),
        ]
        if self._range is not None and self._period == "custom":
            controls.append(self._row([
                ft.TextButton(
                    f"Start {self._range.start:%d %b %Y}",
                    on_click=self._action(lambda _: self._pick_date(first=True)),
                ),
                ft.TextButton(
                    f"End {self._range.last:%d %b %Y}",
                    on_click=self._action(lambda _: self._pick_date(first=False)),
                ),
            ]))
        return controls

    def _summary(
        self, projection: DashboardProjection, currency: str, currencies: list[str], palette: ThemePalette,
    ) -> ft.Control:
        title = ft.Text("Total spending", size=13, weight=ft.FontWeight.W_600, color=palette.ink_muted)
        heading: ft.Control = title
        if len(currencies) > 1:
            title.expand = True
            heading = ft.Row([
                title,
                self._menu(currency, palette, [(code, code) for code in currencies], currency, self._select_currency),
            ])
        entries = [
            heading,
            ft.Text(format_money(projection.confirmed_minor, currency), size=32,
                    weight=ft.FontWeight.W_800, color=palette.ink),
        ]
        summary = []
        if self._range is not None:
            start, end = self._range.start, self._range.last
            start_text = start.strftime("%d %b" if start.year == end.year else "%d %b %Y")
            summary.append(f"{start_text} – {end:%d %b %Y}")
        if projection.purchase_count:
            count = projection.purchase_count
            label = "card purchase" if count == 1 else "card purchases"
            summary.append(f"{count} {label}")
        elif projection.confirmed_minor is None:
            summary.append("No statement data" if projection.complete else "Statement data unavailable")
        if summary:
            entries.append(ft.Text(" · ".join(summary), size=12, color=palette.ink_muted))
        return build_card(ft.Column(entries, spacing=4, tight=True), palette)

    def _daily_chart(self, projection: DashboardProjection, currency: str, palette: ThemePalette) -> list[ft.Control]:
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
                ft.Text(item.day.strftime("%d"), size=11, color=palette.ink_muted,
                        text_align=ft.TextAlign.CENTER, max_lines=1),
            ], expand=True, horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=4, tight=True)

        controls: list[ft.Control] = [
            ft.Text(f"{shown[0].day:%d %b} – {shown[-1].day:%d %b}", size=12, color=palette.ink_muted),
            ft.Row([bar(item) for item in shown], spacing=4),
        ]
        if top:
            controls.append(ft.Text(f"Scale up to {format_money(top, currency)}", size=12, color=palette.ink_muted))
        if len(days) > _PAGE_DAYS:
            controls.append(self._row([
                ft.TextButton("Earlier days", disabled=start == 0, on_click=self._action(lambda _: self._step_chart(1))),
                ft.TextButton("Later days", disabled=self._day_page == 0, on_click=self._action(lambda _: self._step_chart(-1))),
            ]))
        return controls

    def _category_chart(self, projection: DashboardProjection, currency: str, palette: ThemePalette) -> list[ft.Control]:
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
        return controls

    def _show_more(self, _event) -> None:
        self._transaction_limit += _PAGE_TRANSACTIONS
        self._render()

    def _entry(self, item: Transaction, palette: ThemePalette) -> ft.Control:
        category = (merchant_category(item.description) if item.classification == "card_purchase"
                    else item.classification.replace("_", " ").capitalize())
        markers = {"provisional": "Provisional", "ambiguous": "Needs review"}
        marker = markers.get(item.confidence)
        if marker is not None:
            category += f" · {marker}"
        return ft.Row([
            ft.Column([
                ft.Text(item.description or "Unknown merchant", size=14, color=palette.ink,
                        weight=ft.FontWeight.W_600, max_lines=2, overflow=ft.TextOverflow.ELLIPSIS),
                ft.Text(category, size=12, color=palette.ink_muted),
            ], expand=True, spacing=2, tight=True),
            ft.Text(format_money(item.amount_minor, item.currency), size=13,
                    weight=ft.FontWeight.W_700, color=palette.ink),
        ], vertical_alignment=ft.CrossAxisAlignment.START)

    def _transactions(self, projection: DashboardProjection, palette: ThemePalette) -> ft.Control:
        rows: list[ft.Control] = [
            ft.Text("Recent transactions", size=16, color=palette.ink, weight=ft.FontWeight.W_700),
        ]
        for day, entries in groupby(projection.transactions[:self._transaction_limit], key=lambda item: item.local_date):
            rows.append(ft.Container(
                padding=ft.Padding.only(top=6),
                content=ft.Text(f"{day:%a, %d %b}", size=12, color=palette.ink_muted, weight=ft.FontWeight.W_600),
            ))
            rows.extend(self._entry(item, palette) for item in entries)
        if not projection.transactions:
            rows.append(ft.Text("No transactions in this period.", size=13, color=palette.ink_muted))
        if len(projection.transactions) > self._transaction_limit:
            rows.append(ft.TextButton("Show more", on_click=self._action(self._show_more)))
        return build_card(ft.Column(rows, spacing=10, tight=True), palette)

    def _toggle_details(self, _event) -> None:
        self._show_details = not self._show_details
        self._render()

    def _data_details(
        self, palette: ThemePalette, projection: DashboardProjection | None, currency: str, *, empty: bool,
    ) -> list[ft.Control]:
        personal = self._scope == REVOLUT_SCOPE
        label = "Data sources"
        if personal and (self._tracking is not None or self._ios_notice):
            label = "Data sources and tracking"
        elif not personal:
            label = "About sample data"
        icon = ft.Icons.EXPAND_LESS if self._show_details else ft.Icons.EXPAND_MORE
        heading = ft.ListTile(
            title=ft.Text(label, size=14, color=palette.ink, weight=ft.FontWeight.W_600),
            trailing=ft.Icon(icon, color=palette.ink_muted, size=20),
            content_padding=ft.Padding.symmetric(horizontal=14),
            dense=True,
            on_click=self._action(self._toggle_details),
        )
        details: list[ft.Control] = []
        if self._show_details:
            if projection is not None and projection.complete:
                coverage = "Charts use imported statements. Some days may be missing." if personal else "This view uses example transactions."
                details.extend([
                    ft.Text(coverage, color=palette.ink_muted, size=13),
                    ft.Text("Categories are estimated from merchant names.", color=palette.ink_muted, size=13),
                ])
                for name, amount in (
                    ("Purchase fees", projection.fee_minor),
                    ("Refunds", projection.refund_minor),
                    ("Provisional spending", projection.provisional_minor),
                ):
                    if amount:
                        details.append(ft.Row([
                            ft.Text(name, expand=True, size=13, color=palette.ink_muted),
                            ft.Text(format_money(amount, currency), size=13, color=palette.ink),
                        ]))
            if personal:
                actions = []
                if not empty:
                    actions.append(ft.TextButton("Import statement", on_click=self._open_import))
                if self._on_open_statements is not None:
                    actions.append(ft.TextButton("Saved statements", on_click=self._open_saved))
                actions.append(ft.TextButton(
                    "Refresh spending", on_click=self._action(lambda _: self._request_view()), disabled=self._loading,
                ))
                details.append(self._row(actions))
            elif projection is not None and not projection.complete:
                details.append(ft.TextButton("Refresh sample", on_click=self._action(lambda _: self._request_view())))
        panel = [heading]
        if details:
            panel.append(ft.Container(
                padding=ft.Padding.only(left=14, right=14, bottom=12),
                content=ft.Column(details, spacing=6, tight=True),
            ))
        controls: list[ft.Control] = [build_card(ft.Column(panel, spacing=0, tight=True), palette, padding=0)]
        if personal and self._show_details and self._tracking is not None:
            controls.append(self._tracking.control)
        elif personal and self._show_details and self._ios_notice:
            controls.append(self._build_ios_tracking_card(palette))
        return controls

    def _build_ios_tracking_card(self, palette: ThemePalette) -> ft.Control:
        return build_card(
            ft.Column([
                ft.Switch(label="Automatic payment tracking", value=False, disabled=True),
                ft.Text(IOS_TRACKING_NOTICE, size=12, color=palette.ink_muted),
                ft.TextButton("Import bank statement", on_click=self._open_import),
            ], spacing=4, tight=True),
            palette, padding=14,
        )

    def _empty_state(self, palette: ThemePalette) -> ft.Control:
        return build_card(ft.Column([
            ft.Text("No statements yet", size=18, color=palette.ink, weight=ft.FontWeight.W_700),
            ft.Text("Import a Revolut CSV to see your spending.", size=14, color=palette.ink_muted),
            build_pill_button("Import statement", palette, on_click=self._open_import),
        ], spacing=12, tight=True), palette)

    def _render(self) -> None:
        palette = self._get_palette()
        if self._ledger is None:
            self.control.controls = [
                ft.Text("Spending is unavailable on this installation.", color=palette.ink_muted),
                build_pill_button("Import statement", palette, on_click=self._open_import),
            ]
            self._update()
            return

        controls = self._period_controls(palette)
        view = self._view
        if self._notice:
            controls.append(ft.Text(self._notice, color=palette.ink_muted, size=13))
            if view is None and not self._loading:
                controls.append(self._row([
                    ft.TextButton("Try again", on_click=self._action(lambda _: self._request_view())),
                ]))
        if self._loading:
            controls.append(ft.Text("Loading spending…", color=palette.ink_muted, size=13))
        empty = (view is not None and self._scope == REVOLUT_SCOPE
                 and not self._has_statements and view.statement.read_complete)
        if empty:
            controls.append(self._empty_state(palette))
        projection = None
        currency = self._currency or "HUF"
        if view is not None and not empty:
            currencies = sorted({item.currency for item in view.transactions})
            projection = dashboard_projection(view, currency)
            controls.append(self._summary(projection, currency, currencies, palette))
            chart_options = [("daily", "Daily"), ("categories", "Categories")]
            chart_heading = ft.Row([
                ft.Text("Spending breakdown", expand=True, size=16, weight=ft.FontWeight.W_700, color=palette.ink),
                self._menu(dict(chart_options)[self._chart], palette, chart_options, self._chart, self._select_chart),
            ])
            chart = (self._daily_chart(projection, currency, palette) if self._chart == "daily"
                     else self._category_chart(projection, currency, palette))
            controls.append(build_card(ft.Column([chart_heading, *chart], spacing=8, tight=True), palette))
        if self._scope == REVOLUT_SCOPE or projection is not None:
            controls.extend(self._data_details(palette, projection, currency, empty=empty))
        if projection is not None:
            controls.append(self._transactions(projection, palette))
        self.control.controls = controls
        self._update()

    def _update(self) -> None:
        try:
            if self.control.page is self._page:
                self.control.update()
        except RuntimeError:
            pass
