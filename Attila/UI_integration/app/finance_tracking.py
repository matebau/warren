"""Foreground UI for Warren's existing, process-local payment tracking session."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import TYPE_CHECKING

import flet as ft

from theme import ThemePalette, build_card

if TYPE_CHECKING:
    from warren_finance_notifications import FinanceNotifications, ListenerStatus


_SOURCES = ("wallet", "revolut")
_NAMES = ("Google Wallet", "Revolut")
_NATIVE_ERRORS = (RuntimeError, ValueError, TimeoutError, TypeError, OSError)
_START_DISCLOSURE = (
    "Android notification access covers all app notifications. Warren checks only supported purchase "
    "notifications from Google Wallet and Revolut and processes them on this device. Delivery may be incomplete "
    "and purchase recognition is still being verified. While the listener is running, tracking continues "
    "until you turn it off here or revoke Android access."
)


def _has_consent(state: ListenerStatus | None) -> bool:
    return state is not None and state.status == "ok" and state.source_mode == "real" and state.consent


def _is_tracking(state: ListenerStatus | None) -> bool:
    return _has_consent(state) and state.granted and state.connected


def _update_if_mounted(control: ft.Control) -> None:
    try:
        if control.page is not None:
            control.update()
    except RuntimeError:
        # Navigation can remove a control while the native service is responding.
        pass


class PaymentTracking:
    """Expose live consent without reading or retaining notification observations."""

    def __init__(
        self, page: ft.Page, service: FinanceNotifications | None, get_palette: Callable[[], ThemePalette],
    ) -> None:
        self._page = page
        self._service = service
        self._get_palette = get_palette
        self._visible = False
        self._disposed = False
        self._generation = 0
        self._request = 0
        self._busy = False
        self._status: tuple[ListenerStatus | None, ...] = (None, None)
        self._start_unconfirmed = False
        self._watcher: asyncio.Task | None = None
        self._choice: asyncio.Future[bool] | None = None
        self._dialog: ft.AlertDialog | None = None
        self._message = ""

        self._switch = ft.Switch(label="Automatic payment tracking", value=False, disabled=True, on_change=self._toggle)
        self._subtitle = ft.Text("Google Wallet & Revolut", size=12)
        self._status_text = ft.Text(size=12)
        self._feedback = ft.Text(size=12, visible=False)
        self._stop = ft.TextButton("Stop active tracking", visible=False, on_click=self._stop_partial)
        self.control = build_card(
            ft.Column([self._switch, self._subtitle, self._status_text, self._feedback, self._stop], spacing=4, tight=True),
            get_palette(), padding=14,
        )
        self.apply_theme()

    def apply_theme(self) -> None:
        pal = self._get_palette()
        self.control.bgcolor = pal.paper_tint
        self.control.border = ft.Border.all(1, pal.line)
        self._switch.label_text_style = ft.TextStyle(color=pal.ink, weight=ft.FontWeight.W_700, size=14)
        self._switch.active_track_color = pal.teal
        for line in (self._subtitle, self._status_text, self._feedback):
            line.color = pal.ink_muted
        self._render()

    async def resume(self) -> None:
        if self._disposed:
            return
        self._visible = True
        if self._service is not None and self._watcher is None:
            self._watcher = asyncio.create_task(self._watch())
        await self._refresh()

    def pause(self) -> None:
        self._visible = False
        self._generation += 1
        self._status = (None, None)
        if self._watcher is not None:
            self._watcher.cancel()
            self._watcher = None
        self._dismiss_choice()
        self._render()

    def dispose(self) -> None:
        self._disposed = True
        self.pause()

    async def _watch(self) -> None:
        while self._visible:
            await asyncio.sleep(4)
            await self._refresh()

    def _current(self, generation: int) -> bool:
        return self._visible and not self._disposed and generation == self._generation

    async def _source_status(self, source: str) -> ListenerStatus | None:
        try:
            state = await self._service.real_status(source)
        except _NATIVE_ERRORS:
            return None
        return state if state is not None and state.status == "ok" else None

    async def _read_status(self) -> tuple[ListenerStatus | None, ...]:
        return tuple(await asyncio.gather(*(self._source_status(source) for source in _SOURCES)))

    def _accept_status(self, state: tuple[ListenerStatus | None, ...]) -> None:
        self._status = state
        if all(source is not None and not _has_consent(source) for source in state):
            self._start_unconfirmed = False

    async def _refresh(self) -> None:
        generation = self._generation
        if self._service is None or self._busy or not self._current(generation):
            self._render()
            return
        self._request += 1
        request = self._request
        state = await self._read_status()
        if self._current(generation) and request == self._request and not self._busy:
            self._accept_status(state)
            self._render()

    def _display_on(self) -> bool:
        return not self._start_unconfirmed and all(map(_is_tracking, self._status))

    def _render(self) -> None:
        on = self._visible and self._display_on()
        active = [name for name, state in zip(_NAMES, self._status, strict=True) if _is_tracking(state)]
        has_consent = any(map(_has_consent, self._status))
        unknown = any(state is None for state in self._status)
        can_stop = has_consent or self._start_unconfirmed
        enabled = self._visible and self._service is not None and not self._busy
        self._switch.value = on
        self._switch.disabled = not (enabled and (on or not can_stop))
        self._stop.visible = self._visible and can_stop and not on
        self._stop.disabled = not enabled

        if self._service is None:
            label = "Available on Android."
        elif self._busy:
            label = "Checking tracking…"
        elif on:
            label = "Tracking on"
        elif unknown or self._start_unconfirmed:
            label = "Tracking status unavailable."
        elif active:
            label = f"{active[0]} tracking only. Stop it to start both."
        elif has_consent:
            label = "Tracking unavailable. You can stop this session."
        else:
            label = "Tracking off"
        self._status_text.value = label
        self._feedback.value = self._message
        self._feedback.visible = bool(self._visible and self._message)
        _update_if_mounted(self.control)

    async def _toggle(self, event) -> None:
        wants_on = bool(event.control.value)
        if self._busy or self._service is None or not self._visible:
            self._render()
            return
        if wants_on and (self._start_unconfirmed or any(map(_has_consent, self._status))):
            self._render()
            return
        await self._change(start=wants_on)

    async def _stop_partial(self, _event) -> None:
        await self._change(start=False)

    async def _change(self, *, start: bool) -> None:
        generation = self._generation
        if self._busy or self._service is None or not self._current(generation):
            return
        self._request += 1
        self._busy = True
        self._message = ""
        self._render()
        try:
            if start:
                await self._begin(generation)
            else:
                await self._end(generation)
        finally:
            self._busy = False
            if self._current(generation):
                self._render()
            elif self._visible and not self._disposed:
                await self._refresh()

    async def _confirm(self, title: str, message: str, action: str) -> bool:
        choice = asyncio.get_running_loop().create_future()

        async def answer(approved: bool) -> None:
            if not choice.done():
                choice.set_result(approved)
            dialog.open = False
            _update_if_mounted(dialog)

        async def approve(_event) -> None:
            await answer(True)

        async def cancel(_event) -> None:
            await answer(False)

        def dismissed(_event) -> None:
            if not choice.done():
                choice.set_result(False)

        dialog = ft.AlertDialog(
            title=ft.Text(title), content=ft.Text(message), modal=True,
            actions=[ft.TextButton("Cancel", on_click=cancel), ft.FilledButton(action, on_click=approve)],
            on_dismiss=dismissed,
        )
        self._choice, self._dialog = choice, dialog
        self._page.show_dialog(dialog)
        try:
            return await choice
        finally:
            self._choice = self._dialog = None

    def _dismiss_choice(self) -> None:
        if self._choice is not None and not self._choice.done():
            self._choice.set_result(False)
        if self._dialog is not None and self._dialog.open:
            self._dialog.open = False
            _update_if_mounted(self._dialog)

    async def _begin(self, generation: int) -> None:
        approved = await self._confirm("Allow automatic payment tracking?", _START_DISCLOSURE, "Continue")
        if not approved or not self._current(generation):
            return
        state = await self._read_status()
        if not self._current(generation):
            return
        self._accept_status(state)
        if any(map(_has_consent, state)):
            self._message = "Stop the current session before starting again."
            return
        if any(source is None for source in state):
            self._message = "Could not check notification access. Try again."
            return
        if not all(source.granted for source in state):
            self._message = "Allow Warren in Android settings, then turn tracking on again."
            opened = await self._call(self._service.open_notification_access_settings)
            if self._current(generation) and opened != "ok":
                self._message = "Could not open Android notification settings."
            return
        if not all(source.connected for source in state):
            self._message = "Notification access is not ready yet. Try again."
            return
        if not await self._clear_conflict_if_approved(generation) or not self._current(generation):
            return
        outcome = await self._call(self._service.start_pilot, *_SOURCES)
        # Native status is authoritative even when the start result reports completion.
        state = await self._read_status()
        if self._current(generation):
            self._accept_status(state)
            self._start_unconfirmed = outcome != "ok" and (
                any(source is None for source in state) or any(map(_has_consent, state))
            )
            if outcome != "ok" or not all(map(_is_tracking, state)):
                self._message = "Could not confirm tracking for both apps."
                if outcome == "ok" and any(source is None for source in state):
                    self._start_unconfirmed = True

    async def _clear_conflict_if_approved(self, generation: int) -> bool:
        state = await self._call(self._service.status)
        if not self._current(generation):
            return False
        if getattr(state, "status", None) != "ok":
            self._message = "Could not check tracking readiness. Try again."
            return False
        if not (state.consent and state.source_mode == "synthetic"):
            return True
        approved = await self._confirm(
            "Remove earlier test notifications?",
            "Earlier test tracking is still enabled. Stop it and remove its saved test notifications to continue. "
            "Imported statements are kept.",
            "Remove test notifications",
        )
        if not approved or not self._current(generation):
            return False
        cleared = await self._call(self._service.clear_and_disconnect)
        if getattr(cleared, "status", None) != "ok" or cleared.consent:
            self._message = "Could not remove earlier test notifications."
            return False
        return True

    async def _end(self, generation: int) -> None:
        outcome = await self._call(self._service.stop_pilot)
        state = await self._read_status()
        if self._current(generation):
            self._accept_status(state)
            if any(source is None for source in state):
                self._start_unconfirmed = True
            if outcome != "ok" or self._start_unconfirmed or any(map(_has_consent, state)):
                self._message = "Could not confirm that tracking ended."

    @staticmethod
    async def _call(action, *args):
        try:
            return await action(*args)
        except _NATIVE_ERRORS:
            return None
