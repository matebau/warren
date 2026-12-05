"""Synthetic-only Finance Notification Spike diagnostics."""

from datetime import datetime
from zoneinfo import ZoneInfo

import flet as ft

from warren_finance_notifications import FinanceNotifications, ListenerStatus, Observation, ObservationPage


DISCLOSURE = (
    "Android notification access is broad and may expose private messages. "
    "Warren reads content only from the Warren synthetic fixture emitter and keeps "
    "normalized provisional observations on this device. Real Google Wallet capture is disabled."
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


def main(page: ft.Page) -> None:
    page.title = "Warren Finance Notification Spike"
    page.padding = 20
    view = Diagnostic(page, FinanceNotifications())

    async def lifecycle(event):
        if event.state == ft.AppLifecycleState.RESUME:
            await view.resume()
        elif event.state in (ft.AppLifecycleState.HIDE, ft.AppLifecycleState.PAUSE, ft.AppLifecycleState.DETACH):
            view.pause()

    page.on_app_lifecycle_state_change = lifecycle
    page.add(view.root)
    page.run_task(view.refresh)


ft.run(main)
