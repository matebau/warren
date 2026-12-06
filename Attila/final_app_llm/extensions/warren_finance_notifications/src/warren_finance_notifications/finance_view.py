"""Host-owned, embeddable Financial Data screen for the synthetic demo."""

import asyncio
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import flet as ft

from financial_ledger import DEMO_SCOPE, FinancialLedger, LedgerView, SourcePermissions
from statement_import import Scope, StatementStore

from . import FinanceNotifications, ListenerStatus
from .finance_import_view import DemoImportControls
from .finance_view_model import DAY, MAX_DAYS, PRESETS, DateRange, format_minor, picker_date, preset_range, project


LIST_STEP = 25
CHART_STEP = 14
ACTIVITIES = {
    "all": "All activity", "purchases": "Card purchases", "provisional": "Provisional",
    "review": "Needs review", "other": "Transfers, credits and other",
}
COVERAGE_LABELS = {
    "ok": "Available", "disabled": "Off", "denied": "Access denied", "expired": "Window expired",
    "disconnected": "Listener disconnected", "unavailable": "Unavailable", "error": "Read failed",
    "partial": "Incomplete read",
}


def create_financial_view(
    page: ft.Page, connector: FinanceNotifications, ledger: FinancialLedger, store: StatementStore, *,
    scope: Scope, storage_root: Path, picker: ft.FilePicker | None = None,
    timezone: str = "Europe/Budapest",
) -> "FinancialView":
    """Create one handle. The host mounts its control and owns its lifecycle."""
    if scope != DEMO_SCOPE or timezone != "Europe/Budapest":
        raise ValueError("unsupported_finance_demo_scope")
    return FinancialView(page, connector, ledger, store, scope, Path(storage_root), picker, ZoneInfo(timezone))


class FinancialView:
    def __init__(self, page, connector, ledger, store, scope, storage_root, picker, zone):
        self.page = page
        self.connector = connector
        self.ledger = ledger
        self.store = store
        self.scope = scope
        self.zone = zone
        self.demo_selected = False
        self.view: LedgerView | None = None
        self.listener = ListenerStatus("unavailable")
        self.last_import = None
        self.active = False
        self.disposed = False
        self._revision = 0
        self._refreshing = False
        self._pending_refresh = False
        self._access_task = None
        self._action_busy = False
        self._note = ""
        self._preset = 7
        self._range = preset_range(self._preset, self.today())
        self._currency = None
        self._activity = "all"
        self._show_sources = True
        self._show_chart = False
        self._chart_offset = 0
        self._list_limit = LIST_STEP
        self._body = ft.Column(spacing=12, expand=True, scroll=ft.ScrollMode.AUTO)
        self.control = ft.Column([ft.Text("Financial Data", size=24, weight=ft.FontWeight.W_700), self._body],
                                 expand=True, spacing=12)
        self._import = DemoImportControls(
            page, store, scope, storage_root, picker if picker is not None else ft.FilePicker(),
            self._source_changed, on_invalidate=self._invalidate_statement,
        )
        self._render()

    def today(self):
        return datetime.now(self.zone).date()

    async def mount(self):
        await self.resume()

    async def resume(self):
        if self.disposed:
            return
        self.active = True
        self._import.resume()
        if self.demo_selected:
            self._start_access_watch()
            await self.refresh()
        else:
            self._render()

    def pause(self):
        if self.disposed:
            return
        self.active = False
        self._pending_refresh = False
        self._revision += 1
        self.ledger.invalidate()
        self.view = None
        self.listener = ListenerStatus("unavailable")
        self.last_import = None
        self._note = ""
        if self._access_task is not None:
            self._access_task.cancel()
            self._access_task = None
        self._import.pause()
        self._render()

    def dispose(self):
        if self.disposed:
            return
        self.pause()
        self.disposed = True
        self._import.dispose()

    async def select_demo(self, _=None):
        if not self.active or self.demo_selected:
            return
        self.demo_selected = True
        self._start_access_watch()
        await self.refresh()

    async def choose_preset(self, days):
        if not self.active:
            return
        self._preset = days
        self._range = preset_range(days, self.today())
        self._reset_display_window()
        await self.refresh()

    def _custom(self, _):
        self._preset = None
        self._render()

    def _pick_date(self, first):
        async def changed(event):
            if not self.active or event.control.value is None:
                return
            selected = picker_date(event.control.value, self.zone)
            start = selected if first else self._range.start
            last = self._range.last if first else selected
            try:
                self._range = DateRange(start, last + DAY)
            except ValueError:
                self._note = f"Choose an ordered range of at most {MAX_DAYS} days."
                self._render()
                return
            self._note = ""
            self._reset_display_window()
            await self.refresh()

        self.page.show_dialog(ft.DatePicker(
            modal=True, first_date=self.today() - 3 * MAX_DAYS * DAY, last_date=self.today(),
            value=self._range.start if first else self._range.last,
            current_date=self.today(), on_change=changed,
            help_text="Choose the first date" if first else "Choose the last date",
        ))

    def _reset_display_window(self):
        self._chart_offset = 0
        self._list_limit = LIST_STEP

    async def refresh(self, _=None):
        """Refresh from current scoped sources and drop superseded results."""
        if not self.active or not self.demo_selected or self.disposed:
            return
        self._revision += 1
        self._pending_refresh = True
        self.view = None
        if self._refreshing:
            self._render()
            return
        self._refreshing = True
        try:
            while self.active and self._pending_refresh:
                self._pending_refresh = False
                revision = self._revision
                if self._preset is not None:
                    self._range = preset_range(self._preset, self.today())
                chosen_range = self._range
                selected_currency = self._currency
                self._render()
                listener = await self._listener_status()
                try:
                    batches = await asyncio.to_thread(self.store.list_import_batches, self.scope)
                    last_import = batches[0].imported_at if batches else None
                except (RuntimeError, ValueError, OSError):
                    last_import = None
                try:
                    result = await self.ledger.read_view(
                        self.scope, start_date=chosen_range.start, end_date=chosen_range.end, timezone=self.zone.key,
                        permissions=SourcePermissions(statement=True, synthetic_notifications=True),
                        currency=selected_currency,
                    )
                except (RuntimeError, ValueError, OSError):
                    result = None
                if self.active and revision == self._revision:
                    self.listener = listener
                    self.last_import = last_import
                    self.view = result
                    if result is None:
                        self._note = "Financial data is temporarily unavailable."
        finally:
            self._refreshing = False
            if self.active:
                self._render()

    async def _listener_status(self):
        try:
            return await self.connector.status()
        except (RuntimeError, ValueError, OSError):
            return ListenerStatus("error")

    def _start_access_watch(self):
        if self._access_task is None:
            self._access_task = asyncio.create_task(self._watch_access())

    async def _watch_access(self):
        while self.active and not self.disposed:
            await asyncio.sleep(2)
            if self._refreshing or self._action_busy or not self.active or not self.demo_selected:
                continue
            revision = self._revision
            status = await self._listener_status()
            if revision != self._revision or not self.active:
                continue
            if self._access_flags(status) != self._access_flags(self.listener):
                self.ledger.invalidate(statement=False)
                await self.refresh()

    @staticmethod
    def _access_flags(listener):
        return listener.status, listener.consent, listener.granted, listener.connected, listener.source_mode

    def _invalidate_statement(self):
        self._revision += 1
        self.ledger.invalidate(notification=False)
        self.view = None
        self._render()

    async def _source_changed(self):
        self._invalidate_statement()
        await self.refresh()

    async def _listener_action(self, action, failure):
        if not self.active or self._action_busy:
            return
        self._action_busy = True
        self._revision += 1
        self.ledger.invalidate(statement=False)
        self.view = None
        self._note = ""
        self._render()
        try:
            result = await action()
            if self.active and getattr(result, "status", result) != "ok":
                self._note = failure
        except (RuntimeError, ValueError, OSError):
            if self.active:
                self._note = failure
        finally:
            self._action_busy = False
            if self.active:
                await self.refresh()

    async def open_settings(self, _=None):
        await self._listener_action(self.connector.open_notification_access_settings,
                                    "Open Notification access in Android Settings.")

    async def enable_live(self, _=None):
        await self._listener_action(self.connector.enable_synthetic,
                                    "Synthetic capture could not start. If a real pilot is open, stop it in diagnostics.")

    def confirm_clear_live(self, _=None):
        async def confirmed(_):
            self.page.pop_dialog()
            await self._listener_action(self.connector.clear_and_disconnect, "Synthetic cache could not be cleared.")

        self.page.show_dialog(ft.AlertDialog(
            title=ft.Text("Clear synthetic notifications?"),
            content=ft.Text("This stops synthetic capture and clears its local observations. "
                            "Imported statements and Android access stay in place."),
            modal=True, actions=[ft.TextButton("Cancel", on_click=lambda _: self.page.pop_dialog()),
                                 ft.Button("Clear synthetic notifications", on_click=confirmed)],
        ))

    async def _currency_selected(self, event):
        self._currency = event.control.value or None
        self._reset_display_window()
        await self.refresh()

    def _activity_selected(self, event):
        self._activity = event.control.value or "all"
        self._list_limit = LIST_STEP
        self._render()

    def _toggle_sources(self, _):
        self._show_sources = not self._show_sources
        self._render()

    def _toggle_chart(self, _):
        self._show_chart = not self._show_chart
        self._render()

    def _chart_step(self, delta):
        self._chart_offset = max(0, self._chart_offset + delta)
        self._render()

    def _show_more(self, _):
        self._list_limit += LIST_STEP
        self._render()

    def _date_controls(self):
        controls = [
            ft.Button(f"Last {days} days", on_click=self._preset_callback(days))
            if self._preset == days else ft.OutlinedButton(f"Last {days} days", on_click=self._preset_callback(days))
            for days in PRESETS
        ]
        controls.append(ft.OutlinedButton("Custom dates", on_click=self._custom))
        result = [ft.Row(controls, wrap=True)]
        if self._preset is None:
            result.append(ft.Row([
                ft.OutlinedButton(f"Start date {self._range.start}", on_click=lambda _: self._pick_date(True)),
                ft.OutlinedButton(f"End date {self._range.last}", on_click=lambda _: self._pick_date(False)),
            ], wrap=True))
        partial = " · Today is partial" if self._range.last == self.today() else ""
        result.append(ft.Text(f"{self._range.start} to {self._range.last}{partial}", size=13))
        return result

    def _preset_callback(self, days):
        async def choose(_):
            await self.choose_preset(days)
        return choose

    def _source_controls(self):
        listener = self.listener
        capture = listener.consent and listener.source_mode == "synthetic"
        summary = [
            ft.Text(f"Android listener grant {'On' if listener.granted else 'Off'} · "
                    f"Listener {'Connected' if listener.connected else 'Disconnected'}"),
            ft.Text(f"Synthetic capture {'On' if capture else 'Off'}"),
        ]
        if self.last_import is not None:
            summary.append(ft.Text("Last statement import " + self.last_import.astimezone(self.zone).strftime("%Y-%m-%d %H:%M")))
        if listener.last_capture_at is not None and self.view is not None and self.view.notification.read_complete:
            summary.append(ft.Text("Last synthetic capture " +
                                   listener.last_capture_at.astimezone(self.zone).strftime("%Y-%m-%d %H:%M:%S")))
        if not self._show_sources:
            return summary
        return [*summary, self._import.control,
                ft.Text("Android notification access is broad. Warren reads only the fictional emitter in this view. "
                        "Local capture is optional and may miss posts when blocked or disconnected.", size=13),
                ft.Row([
                    ft.OutlinedButton("Open notification access settings", on_click=self.open_settings, disabled=self._action_busy),
                    ft.OutlinedButton("Stop and clear synthetic capture", on_click=self.confirm_clear_live,
                                      disabled=self._action_busy)
                    if capture else ft.OutlinedButton("Enable synthetic capture", on_click=self.enable_live,
                                                       disabled=self._action_busy),
                ], wrap=True)]

    def _chart(self, projected):
        last_day = self._range.last - self._chart_offset * DAY
        first_day = max(self._range.start, last_day - (CHART_STEP - 1) * DAY)
        shown = [item for item in projected.days if first_day <= item.day <= last_day]
        peak = {}
        for item in shown:
            peak[item.currency] = max(peak.get(item.currency, 1), item.confirmed_minor or 0)
        rows = [ft.Text("Confirmed daily principal. Blank statement days have unknown coverage.", size=13)]
        for item in shown:
            day = f"{item.day:%b %d}" + (" · partial" if item.partial_today else "")
            amount = "No statement rows" if item.confirmed_minor is None else format_minor(item.confirmed_minor, item.currency)
            if item.confirmed_minor is None and item.currency is not None:
                amount += f" · {item.currency}"
            if item.provisional_minor:
                amount += f" · Provisional {format_minor(item.provisional_minor, item.currency)}"
            rows.append(ft.Text(f"{day} · {amount}", size=13))
            if item.confirmed_minor:
                rows.append(ft.ProgressBar(value=item.confirmed_minor / peak[item.currency], height=4,
                                           color=ft.Colors.TEAL_600, bgcolor=ft.Colors.GREY_200))
        rows.append(ft.Row([
            ft.TextButton("Earlier chart days", on_click=lambda _: self._chart_step(CHART_STEP),
                          disabled=first_day == self._range.start),
            ft.TextButton("Later chart days", on_click=lambda _: self._chart_step(-CHART_STEP),
                          disabled=self._chart_offset == 0),
        ], wrap=True))
        return rows

    def _transaction(self, item):
        if item.initiated_at is not None:
            stamp = "Initiated " + item.initiated_at.astimezone(self.zone).strftime("%Y-%m-%d %H:%M:%S")
        elif item.observed_at is not None:
            stamp = "Observed " + item.observed_at.astimezone(self.zone).strftime("%Y-%m-%d %H:%M:%S")
        else:
            stamp = f"{item.local_date} · Time unresolved"
        sources = ", ".join(sorted({"Statement" if ref.source == "statement" else "Synthetic notification"
                                    for ref in item.observation_refs}))
        label = "Needs review" if item.confidence == "ambiguous" else item.confidence.capitalize()
        if item.confidence == "other":
            label = item.status.capitalize()
        kind = item.classification.replace("_", " ").capitalize()
        return ft.Column([
            ft.Text(item.description, weight=ft.FontWeight.W_600),
            ft.Text(f"{format_minor(item.amount_minor, item.currency)} · {kind} · {label}", size=14),
            ft.Text(f"{stamp} · {sources}", size=12),
        ], spacing=2)

    def _dashboard(self, view):
        projected = project(view, today=self.today(), activity=self._activity, selected_currency=self._currency)
        rows = [ft.Text(f"Statement query {COVERAGE_LABELS[view.statement.status]} · "
                        f"Synthetic feed {COVERAGE_LABELS[view.notification.status]}", size=13)]
        if not projected.totals:
            rows.append(ft.Text("No transaction observations in this selection."))
        for total in projected.totals:
            rows.extend([
                ft.Text(f"Confirmed purchases {format_minor(total.confirmed_minor, total.currency)}", size=21,
                        weight=ft.FontWeight.W_700),
                ft.Text(f"{total.confirmed_count if total.confirmed_count is not None else 'Unavailable'} completed card purchases"
                        f" · Fees {format_minor(total.confirmed_fees_minor, total.currency)}"),
                ft.Text(f"Provisional {format_minor(total.provisional_minor, total.currency)}"
                        f" · Review groups {total.review_count}"),
            ])
            if total.refund_credit_minor:
                rows.append(ft.Text(f"Refunds and card credits {format_minor(total.refund_credit_minor, total.currency)}"))
        rows.extend([
            ft.Text("Totals describe available observations in the selected range. Statement coverage can have gaps.", size=13),
            ft.TextButton("Hide daily chart" if self._show_chart else "Show daily chart", on_click=self._toggle_chart),
        ])
        if self._show_chart:
            rows.extend(self._chart(projected))
        rows.append(ft.Text("Recent transactions", size=18, weight=ft.FontWeight.W_700))
        rows.extend(self._transaction(item) for item in projected.transactions[:self._list_limit])
        if not projected.transactions:
            rows.append(ft.Text("No transactions match the filters."))
        if len(projected.transactions) > self._list_limit:
            rows.append(ft.TextButton("Show more transactions", on_click=self._show_more))
        return rows

    def _render(self):
        if not self.active:
            controls = []
        elif not self.demo_selected:
            controls = [
                ft.Text("Import the fictional statement for purchase history. You can separately enable monitoring "
                        "for the synthetic notification emitter."),
                ft.Button("Select fictional demo", on_click=self.select_demo),
            ]
        else:
            controls = [*self._date_controls(), ft.Row([
                ft.OutlinedButton("Refresh financial data", on_click=self.refresh, disabled=self._refreshing),
                ft.TextButton("Hide import and access" if self._show_sources else "Import and access",
                              on_click=self._toggle_sources),
            ], wrap=True)]
            if self._note:
                controls.append(ft.Text(self._note))
            controls.extend(self._source_controls())
            controls.append(ft.Row([
                ft.Dropdown(label="Currency", width=140, value=self._currency or "",
                            options=[ft.DropdownOption(key="", text="All currencies"),
                                     *(ft.DropdownOption(key=code) for code in ("HUF", "EUR", "USD"))],
                            on_select=self._currency_selected),
                ft.Dropdown(label="Activity", width=220, value=self._activity,
                            options=[ft.DropdownOption(key=key, text=text) for key, text in ACTIVITIES.items()],
                            on_select=self._activity_selected),
            ], wrap=True))
            if self.view is not None:
                controls.extend(self._dashboard(self.view))
            elif self._refreshing:
                controls.append(ft.Text("Checking local data…"))
        self._body.controls = controls
        try:
            mounted = self.control.page
        except RuntimeError:
            return
        if mounted is self.page:
            self.control.update()
