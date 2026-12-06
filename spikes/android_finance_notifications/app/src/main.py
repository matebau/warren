"""Local Finance Notification Spike diagnostics."""

import asyncio
from datetime import datetime, timedelta
from os import environ
from pathlib import Path
from zoneinfo import ZoneInfo

import flet as ft

from financial_ledger import DEMO_SCOPE, FinancialLedger
from statement_import import StatementStore
from warren_finance_notifications import FinanceNotifications, ListenerStatus, Observation, ObservationPage
from warren_finance_notifications.finance_view import create_financial_view


DISCLOSURE = (
    "Android notification access is broad and may expose private messages. "
    "Warren reads content only from the Warren synthetic fixture emitter and keeps "
    "normalized provisional observations on this device in synthetic mode."
)
BUDAPEST = ZoneInfo("Europe/Budapest")


def display_time(value: datetime | None) -> str:
    if value is None:
        return "—"
    local = value.astimezone(BUDAPEST)
    return local.strftime("%Y-%m-%d %H:%M:%S") + f".{local.microsecond // 1000:03d} {local.tzname()}"


def display_observation(item: Observation) -> str:
    major, minor = divmod(item.amount_minor, 100)
    return (
        f"{item.merchant} · {major:,}.{minor:02d} {item.currency} · Provisional\n"
        f"Posted {display_time(item.observed_at)}\nCaptured {display_time(item.capture_at)}"
    )


class Diagnostic:
    def __init__(self, page, connector):
        self.page = page
        self.connector = connector
        self.root = ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=12)
        self.state = ListenerStatus("error")
        self.records = ObservationPage("denied")
        self.busy = False
        self.foreground = True
        self.generation = 0
        self.reload = False
        self.note = ""
        self.render()

    async def open_settings(self, _):
        async def open_manually():
            result = await self.connector.open_notification_access_settings()
            if result != "ok":
                self.note = "Could not open notification access settings. Use Android Settings to find Notification access."

        await self.load(open_manually)

    async def enable(self, _):
        async def accept():
            result = await self.connector.enable_synthetic()
            if result.status != "ok":
                self.note = "Local consent could not be saved."

        await self.load(accept)

    def confirm_disconnect(self, _):
        async def confirmed(_):
            self.page.pop_dialog()

            async def clear():
                result = await self.connector.clear_and_disconnect()
                if result.status != "ok":
                    self.note = "Clear could not complete. Check status and retry the local cleanup."

            await self.load(clear)

        self.page.show_dialog(ft.AlertDialog(
            title=ft.Text("Clear local observations and disconnect?"),
            content=ft.Text("This turns off local capture and clears Warren's synthetic staging cache. Android's notification access setting and other apps' notifications stay as they are."),
            modal=True,
            actions=[
                ft.TextButton("Cancel", on_click=lambda _: self.page.pop_dialog()),
                ft.Button("Clear and disconnect", on_click=confirmed),
            ],
        ))

    async def refresh(self, _=None):
        await self.load()

    async def older(self, _):
        cursor = self.records.next_before_id
        if cursor is not None:
            await self.load(before_id=cursor)

    def pause(self):
        self.foreground = False
        self.generation += 1
        self.reload = False
        self.state = ListenerStatus("error")
        self.records = ObservationPage("denied")
        self.note = ""
        self.render()

    async def resume(self):
        self.foreground = True
        if self.busy:
            self.reload = True
        else:
            await self.load()

    async def load(self, action=None, *, before_id=None):
        if self.busy or not self.foreground:
            return
        self.busy = True
        self.note = ""
        self.records = ObservationPage("denied")
        self.state = ListenerStatus("error")
        generation = self.generation
        self.render()
        try:
            if action is not None:
                await action()
            if generation != self.generation:
                return
            state = await self.connector.status()
            records = ObservationPage("denied")
            if state.status == "ok" and state.consent and state.granted:
                records = await self.connector.read_observations(before_id=before_id)
                state = await self.connector.status()
            if generation == self.generation:
                self.state = state
                if state.status == "ok" and state.consent and state.granted:
                    self.records = records
        finally:
            self.busy = False
            if self.foreground:
                if self.reload:
                    self.reload = False
                    await self.resume()
                elif generation == self.generation:
                    self.render()

    def button(self, label, action, primary=False):
        button = ft.Button if primary else ft.OutlinedButton
        return button(label, on_click=action, disabled=self.busy)

    def render(self):
        controls = [ft.Text("Finance notification diagnostics", size=24, weight=ft.FontWeight.W_700), ft.Text(DISCLOSURE)]
        state = self.state
        if not self.foreground:
            controls.append(ft.Text("Paused. Return to this screen to check access."))
        elif self.busy:
            controls.extend((ft.ProgressBar(), ft.Text("Checking local capture…")))
        elif state.status != "ok":
            message = (
                "Notification capture requires the packaged Android app."
                if state.status == "unavailable" else "Listener status could not be verified."
            )
            controls.extend((ft.Text(message), self.button("Refresh", self.refresh)))
        else:
            controls += [
                ft.Text(f"App consent {'On' if state.consent else 'Off'} · Source {state.source_mode}"),
                ft.Text(f"Android listener grant {'On' if state.granted else 'Off'}"),
                ft.Text(f"Listener {'Connected' if state.connected else 'Disconnected'}"),
            ]
            if state.last_connection_at is not None:
                controls.append(ft.Text(f"Last listener connection {display_time(state.last_connection_at)}"))
            actions = [self.button("Refresh", self.refresh), self.button("Open notification access settings", self.open_settings)]
            if state.consent:
                actions.append(self.button("Disconnect local capture", self.confirm_disconnect))
            else:
                actions.insert(0, self.button("Enable synthetic capture", self.enable, primary=True))
            controls.append(ft.Row(actions, wrap=True, spacing=8))
            if state.consent and state.granted:
                controls.extend(self.authorized_controls())
            else:
                controls.append(ft.Text("Observations are hidden until both local consent and the Android grant are on."))
        if self.note and self.foreground and not self.busy:
            controls.append(ft.Text(self.note))
        self.root.controls = controls
        try:
            mounted_page = self.root.page
        except RuntimeError:
            return
        if mounted_page is self.page:
            self.root.update()

    def authorized_controls(self):
        state = self.state
        controls = [
            ft.Text(f"Accepted {state.accepted} · Rejected {state.rejected} · Duplicates {state.duplicates}"),
            ft.Text(f"Ambiguous updates {state.ambiguous_updates} · Dropped {state.dropped} · Failed {state.failed}"),
            ft.Text(
                f"Group summaries {state.rejected_by_reason.get('group_summary', 0)} · "
                f"Unrecognized {state.rejected_by_reason.get('unrecognized_format', 0)} · "
                f"Invalid events {state.rejected_by_reason.get('invalid_event', 0)}"
            ),
            ft.Text(f"Last capture {display_time(state.last_capture_at)}"),
        ]
        if self.records.status == "ok":
            if self.records.observations:
                controls += [ft.Text(display_observation(row)) for row in self.records.observations]
                if self.records.next_before_id is not None:
                    controls.append(self.button("Older observations", self.older))
            else:
                controls.append(ft.Text("No synthetic observations."))
        else:
            controls.append(ft.Text("No authorized observation page is available."))
        return controls


MILLISECOND = timedelta(milliseconds=1)
SOURCE_NAMES = {"wallet": "Google Wallet", "revolut": "Revolut"}


class PilotDiagnostic:
    def __init__(self, page, connector):
        self.page = page
        self.connector = connector
        self.selected = {source: ft.Checkbox(label=name, value=False) for source, name in SOURCE_NAMES.items()}
        self.states = {}
        self.records = {}
        self.foreground = False
        self.busy = False
        self.generation = 0
        self.note = ""
        self.refresh_revision = 0
        self.refresh_button = ft.OutlinedButton("Refresh pilot", on_click=self.refresh)
        self.start_button = ft.Button("Start selected 15-minute pilot", on_click=self.start)
        self.stop_button = ft.Button("Stop pilot", on_click=self.stop)
        self.clear_button = ft.OutlinedButton("Clear both pilot caches", on_click=lambda _: self.confirm_clear())
        self.actions = ft.Column()
        self.source_panels = {source: ft.Column() for source in SOURCE_NAMES}
        self.feedback = ft.Text(visible=False)
        self.root = ft.Column([
            ft.Text("Real purchase pilot", size=24, weight=ft.FontWeight.W_700),
            ft.Text(
                "Android notification access is broad. Select only your own sources to authorize a 15-minute "
                "local window. Warren checks only new posts while connected and only stores recognized purchase "
                "fields in app-private, unencrypted SQLite. Delivery may be incomplete. Use the clear controls "
                "to delete the pilot cache."
            ),
            ft.Text("Wallet and Revolut formats are unverified. Unknown or unverified formats produce only safe counters."),
            self.refresh_button,
            self.feedback,
            self.actions,
            *self.source_panels.values(),
        ], expand=True, scroll=ft.ScrollMode.AUTO, spacing=12, visible=False)

    def active_sources(self):
        return tuple(source for source, state in self.states.items() if state.consent)

    def pause(self):
        self.foreground = False
        self.generation += 1
        self.states = {}
        self.records = {}
        self.render()

    async def resume(self):
        self.foreground = True
        await self.refresh()

    async def refresh(self, _=None, *, action=None, cursor=None):
        if not self.foreground or self.busy:
            return
        self.busy = True
        self.refresh_revision += 1
        generation = self.generation
        self.records = {}
        self.note = ""
        self.render()
        try:
            if action is not None and await action() != "ok":
                self.note = "The action could not complete. Check the listener grant and synthetic mode, then try again."
            states = {}
            records = {}
            for source in SOURCE_NAMES:
                state = await self.connector.real_status(source)
                if state.consent and state.granted and state.connected:
                    before_id = cursor[1] if cursor is not None and cursor[0] == source else None
                    page = await self.connector.read_real_observations(source, before_id=before_id)
                    state = await self.connector.real_status(source)
                    if state.consent and state.granted and state.connected:
                        records[source] = page
                states[source] = state
            if generation == self.generation:
                self.states = states
                self.records = records
                if not self.active_sources():
                    for checkbox in self.selected.values():
                        checkbox.value = False
        finally:
            self.busy = False
            if generation == self.generation and self.foreground:
                self.render()
            elif self.foreground:
                await self.refresh()

    async def watch_access(self):
        while True:
            await asyncio.sleep(2)
            await self.check_access()

    async def check_access(self):
        if not self.foreground or self.busy:
            return
        revision = self.generation, self.refresh_revision
        for source in self.active_sources():
            state = await self.connector.real_status(source)
            if revision != (self.generation, self.refresh_revision):
                return
            if not (state.consent and state.granted and state.connected):
                self.records.pop(source, None)
                self.states[source] = state
                self.render()

    async def start(self, _):
        sources = tuple(source for source, checkbox in self.selected.items() if checkbox.value)
        if not sources:
            self.note = "Select the sources you explicitly consent to before starting."
            self.render()
            return
        await self.refresh(action=lambda: self.connector.start_pilot(*sources))

    async def stop(self, _):
        await self.refresh(action=self.connector.stop_pilot)

    def confirm_clear(self, source=None):
        scope = SOURCE_NAMES[source] if source else "both pilot sources"

        async def confirmed(_):
            self.page.pop_dialog()
            await self.refresh(action=lambda: self.connector.stop_pilot(source, clear=True))

        self.page.show_dialog(ft.AlertDialog(
            title=ft.Text(f"Clear local observations for {scope}?"),
            content=ft.Text("This stops capture for the selected scope and clears its app-private pilot cache."),
            modal=True,
            actions=[
                ft.TextButton("Cancel", on_click=lambda _: self.page.pop_dialog()),
                ft.Button("Clear and disconnect", on_click=confirmed),
            ],
        ))

    def source_controls(self, source):
        status = self.states.get(source, ListenerStatus("error"))
        rows = self.records.get(source, ObservationPage("denied"))
        controls = [ft.Text(SOURCE_NAMES[source], weight=ft.FontWeight.W_700)]
        if self.busy:
            return [*controls, ft.Text("Checking source access?")]
        if status.status != "ok":
            controls.append(ft.Text("Source status unavailable. Refresh to try again."))
        else:
            controls.append(ft.Text(
                f"Local consent {'On' if status.consent else 'Off'} ? "
                f"Android grant {'On' if status.granted else 'Off'} ? "
                f"Listener {'Connected' if status.connected else 'Disconnected'}"
            ))
        if status.status == "ok" and not status.consent:
            controls.append(ft.Text("No active pilot for this source. Counters are available during an authorized window."))
        elif status.status == "ok" and not (status.granted and status.connected):
            controls.append(ft.Text("Listener access is unavailable. Counters and observations are hidden."))
        if status.consent and status.granted and status.connected:
            async def stop_source(_):
                await self.refresh(action=lambda: self.connector.stop_pilot(source))

            async def older(_):
                await self.refresh(cursor=(source, rows.next_before_id))

            reasons = status.rejected_by_reason
            controls += [
                ft.Text(f"Last listener connection {display_time(status.last_connection_at)}"),
                ft.Text(f"Accepted {status.accepted} ? Rejected {status.rejected} ? Duplicates {status.duplicates}"),
                ft.Text(f"Ambiguous {status.ambiguous_updates} ? Dropped {status.dropped} ? Failed {status.failed}"),
                ft.Text(
                    f"Parser ? Unknown {reasons.get('unrecognized_format', 0)} ? "
                    f"Unverified grammar {reasons.get('unverified_format', 0)} ? "
                    f"Title missing or unusable {reasons.get('no_title', 0)} ? "
                    f"Text missing or unusable after title match {reasons.get('no_text', 0)}"
                ),
                ft.OutlinedButton(f"Stop {SOURCE_NAMES[source]}", on_click=stop_source),
            ]
            if rows.status == "ok" and rows.observations:
                for row in rows.observations:
                    delay_ms = (row.capture_at - row.observed_at) // MILLISECOND
                    controls.append(ft.Text(f"{display_observation(row)}\nPost to capture {delay_ms} ms"))
                if rows.next_before_id is not None:
                    controls.append(ft.OutlinedButton(f"Older {SOURCE_NAMES[source]} observations", on_click=older))
            elif rows.status == "ok":
                controls.append(ft.Text("No purchase observations in this window."))
            else:
                controls.append(ft.Text("Observation page unavailable. Refresh to try again."))
        controls.append(ft.OutlinedButton(
            f"Clear {SOURCE_NAMES[source]} cache", on_click=lambda _: self.confirm_clear(source),
        ))
        return controls

    def render(self):
        self.root.visible = self.foreground
        for button in (self.refresh_button, self.start_button, self.stop_button, self.clear_button):
            button.disabled = self.busy
        for checkbox in self.selected.values():
            checkbox.disabled = self.busy
        self.actions.controls = [self.stop_button] if self.active_sources() else [
            *self.selected.values(), self.start_button,
        ]
        self.actions.controls.append(self.clear_button)
        self.feedback.value = "Refreshing pilot status?" if self.busy else self.note
        self.feedback.visible = bool(self.feedback.value)
        for source, panel in self.source_panels.items():
            panel.controls = self.source_controls(source) if self.foreground else []
        try:
            mounted_page = self.root.page
        except RuntimeError:
            return
        if mounted_page is self.page:
            self.root.update()


def main(page: ft.Page) -> None:
    page.title = "Warren Finance Notification Spike"
    page.padding = 20
    connector = FinanceNotifications()
    synthetic = Diagnostic(page, connector)
    pilot = PilotDiagnostic(page, connector)
    current = synthetic
    content = ft.Column([synthetic.root], expand=True)
    file_picker = ft.FilePicker()
    finance = None

    async def show_finance(_):
        nonlocal finance, current
        if current is finance:
            return
        if finance is None:
            storage = environ.get("FLET_APP_STORAGE_DATA")
            if not storage and page.platform == ft.PagePlatform.ANDROID:
                page.show_dialog(ft.AlertDialog(title=ft.Text("Private app storage is unavailable.")))
                return
            root = Path(storage) if storage else Path.home() / ".warren-finance-demo"
            store = StatementStore(root / "finance-statements")
            ledger = FinancialLedger(store, connector)
            finance = create_financial_view(
                page, connector, ledger, store, scope=DEMO_SCOPE, storage_root=root, picker=file_picker,
            )
        current.pause()
        current = finance
        content.controls = [finance.control]
        content.update()
        await finance.mount()

    async def show(target):
        nonlocal current
        if current is target:
            return
        current.pause()
        current = target
        content.controls = [current.root]
        content.update()
        await current.resume()

    async def show_synthetic(_):
        await show(synthetic)

    async def show_pilot(_):
        await show(pilot)

    async def lifecycle(event):
        if event.state == ft.AppLifecycleState.RESUME:
            await current.resume()
        elif event.state == ft.AppLifecycleState.DETACH and current is finance:
            finance.dispose()
        elif event.state in (ft.AppLifecycleState.HIDE, ft.AppLifecycleState.PAUSE, ft.AppLifecycleState.DETACH):
            current.pause()

    page.on_app_lifecycle_state_change = lifecycle
    page.add(ft.Row([
        ft.TextButton("Synthetic fixtures", on_click=show_synthetic),
        ft.TextButton("Real purchase pilot", on_click=show_pilot),
        ft.TextButton("Financial Data", on_click=show_finance),
    ], wrap=True), content)
    page.run_task(synthetic.refresh)
    page.run_task(pilot.watch_access)


ft.run(main)
