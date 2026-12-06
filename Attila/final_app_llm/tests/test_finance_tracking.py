"""Verify the Finance switch against the existing typed native service boundary."""

import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from finance_tracking import PaymentTracking
from theme import LIGHT_PALETTE
from warren_finance_notifications import ListenerStatus


def source(*, active=False, grant=True, connected=True):
    return ListenerStatus(
        "ok", consent=active, granted=grant, connected=connected, source_mode="real" if active else "off",
    )


class Page:
    def __init__(self):
        self.dialogs = []

    def show_dialog(self, dialog):
        dialog.open = True
        self.dialogs.append(dialog)


class FinanceTrackingTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.states = {"wallet": source(), "revolut": source()}
        self.service = SimpleNamespace(
            status=AsyncMock(return_value=ListenerStatus("ok")),
            real_status=AsyncMock(side_effect=lambda name: self.states[name]),
            start_pilot=AsyncMock(side_effect=self.start),
            stop_pilot=AsyncMock(side_effect=self.stop),
            open_notification_access_settings=AsyncMock(return_value="ok"),
            clear_and_disconnect=AsyncMock(return_value=ListenerStatus("ok")),
            enable_synthetic=AsyncMock(),
        )
        self.page = Page()
        self.tracking = PaymentTracking(self.page, self.service, lambda: LIGHT_PALETTE)
        self.switch = self.tracking.control.content.controls[0]
        self.stop_button = self.tracking.control.content.controls[-1]
        await self.tracking.resume()

    async def asyncTearDown(self):
        self.tracking.dispose()
        await asyncio.sleep(0)
        self.service.enable_synthetic.assert_not_called()

    def start(self, *_):
        self.states = {name: source(active=True) for name in self.states}
        return "ok"

    def stop(self):
        self.states = {name: source() for name in self.states}
        return "ok"

    @property
    def status(self):
        return self.tracking.control.content.controls[2].value

    @property
    def feedback(self):
        return self.tracking.control.content.controls[3].value

    async def tap(self, value):
        self.switch.value = value
        await self.switch.on_change(SimpleNamespace(control=self.switch))

    async def until_dialog(self, count):
        for _ in range(25):
            if len(self.page.dialogs) >= count:
                return self.page.dialogs[count - 1]
            await asyncio.sleep(0)
        self.fail("tracking dialog did not open")

    async def start_approved(self):
        count = len(self.page.dialogs) + 1
        pending = asyncio.create_task(self.tap(True))
        dialog = await self.until_dialog(count)
        await dialog.actions[-1].on_click(None)
        await asyncio.wait_for(pending, 2)

    async def test_switch_uses_both_sources_and_off_never_clears(self):
        self.assertFalse(self.switch.value)
        self.assertEqual(self.switch.label, "Automatic payment tracking")
        self.assertEqual(self.service.real_status.await_count, 2)
        self.service.start_pilot.assert_not_called()

        pending = asyncio.create_task(self.tap(True))
        dialog = await self.until_dialog(1)
        self.assertIn("15 minutes", dialog.content.value)
        self.assertFalse(self.switch.value)
        self.assertTrue(self.switch.disabled)
        self.service.start_pilot.assert_not_called()
        await dialog.actions[-1].on_click(None)
        await asyncio.wait_for(pending, 2)

        self.service.start_pilot.assert_awaited_once_with("wallet", "revolut")
        self.assertTrue(self.switch.value)
        self.assertEqual(self.status, "Tracking on · up to 15 min")
        await self.tap(False)
        self.service.stop_pilot.assert_awaited_once_with()
        self.service.clear_and_disconnect.assert_not_called()
        self.assertFalse(self.switch.value)

    async def test_missing_grant_opens_settings_after_consent_and_requires_retry(self):
        self.states = {name: source(grant=False, connected=False) for name in self.states}
        entered = asyncio.Event()
        restore = asyncio.Event()

        async def open_settings():
            entered.set()
            await restore.wait()
            return "ok"

        self.service.open_notification_access_settings.side_effect = open_settings
        pending = asyncio.create_task(self.tap(True))
        dialog = await self.until_dialog(1)
        self.service.open_notification_access_settings.assert_not_called()
        await dialog.actions[-1].on_click(None)
        await asyncio.wait_for(entered.wait(), 2)
        self.tracking.pause()
        self.states = {name: source() for name in self.states}
        await self.tracking.resume()
        restore.set()
        await asyncio.wait_for(pending, 2)

        self.service.open_notification_access_settings.assert_awaited_once_with()
        self.service.start_pilot.assert_not_called()
        self.assertFalse(self.switch.value)
        self.assertIn("turn tracking on again", self.feedback)
        await self.start_approved()
        self.service.start_pilot.assert_awaited_once_with("wallet", "revolut")
        self.assertTrue(self.switch.value)

    async def test_partial_activation_can_be_stopped_even_with_switch_off(self):
        def start_partial(*_):
            self.states["wallet"] = source(active=True)
            return "ok"

        self.service.start_pilot.side_effect = start_partial
        await self.start_approved()
        self.assertFalse(self.switch.value)
        self.assertIn("Google Wallet tracking only", self.status)
        self.assertTrue(self.stop_button.visible)
        await self.stop_button.on_click(None)
        self.service.stop_pilot.assert_awaited_once_with()
        self.assertEqual(self.status, "Tracking off")

    async def test_start_error_is_never_shown_as_confirmed_activation(self):
        def suspect_start(*_):
            self.states = {name: source(active=True) for name in self.states}
            return "error"

        self.service.start_pilot.side_effect = suspect_start
        await self.start_approved()
        await self.tracking.resume()
        self.assertFalse(self.switch.value)
        self.assertEqual(self.status, "Tracking status unavailable.")
        self.assertTrue(self.stop_button.visible)
        self.assertIn("Could not confirm", self.feedback)

    async def test_expiry_revocation_and_disconnection_clear_the_on_state(self):
        for condition in (source(), source(active=True, grant=False), source(active=True, connected=False)):
            self.states = {name: source(active=True) for name in self.states}
            await self.tracking.resume()
            self.assertTrue(self.switch.value)
            self.states = {name: condition for name in self.states}
            await self.tracking.resume()
            self.assertFalse(self.switch.value)
        self.service.start_pilot.assert_not_called()
        self.service.stop_pilot.assert_not_called()

    async def test_pause_resume_rechecks_without_stopping_or_reenabling(self):
        self.states = {name: source(active=True) for name in self.states}
        await self.tracking.resume()
        self.assertTrue(self.switch.value)
        watcher = self.tracking._watcher
        self.tracking.pause()
        self.assertIsNone(self.tracking._watcher)
        self.assertFalse(self.switch.value)
        await asyncio.sleep(0)
        self.assertTrue(watcher.done())
        await self.tracking.resume()
        self.assertTrue(self.switch.value)
        self.service.start_pilot.assert_not_called()
        self.service.stop_pilot.assert_not_called()

    async def test_rapid_taps_and_navigation_cancel_pending_approval(self):
        pending = asyncio.create_task(self.tap(True))
        dialog = await self.until_dialog(1)
        await self.tap(True)
        self.assertEqual(len(self.page.dialogs), 1)
        self.tracking.pause()
        self.assertFalse(dialog.open)
        await self.tracking.resume()
        await dialog.actions[-1].on_click(None)
        await asyncio.wait_for(pending, 2)
        self.service.start_pilot.assert_not_called()
        self.assertFalse(self.switch.value)

    async def test_status_from_a_hidden_view_cannot_overwrite_a_fresh_read(self):
        first_read = asyncio.Event()
        finish_read = asyncio.Event()
        old_calls = 0

        async def late_status(name):
            nonlocal old_calls
            old_calls += 1
            if old_calls <= 2:
                if old_calls == 2:
                    first_read.set()
                await finish_read.wait()
                return source(active=True)
            return self.states[name]

        self.service.real_status.side_effect = late_status
        old = asyncio.create_task(self.tracking.resume())
        await asyncio.wait_for(first_read.wait(), 2)
        self.tracking.pause()
        await self.tracking.resume()
        finish_read.set()
        await asyncio.wait_for(old, 2)
        self.assertFalse(self.switch.value)
        self.assertEqual(self.status, "Tracking off")

    async def test_previous_test_data_requires_a_separate_clear_confirmation(self):
        self.service.status.return_value = ListenerStatus("ok", consent=True, source_mode="synthetic")
        pending = asyncio.create_task(self.tap(True))
        dialog = await self.until_dialog(1)
        await dialog.actions[-1].on_click(None)
        conflict = await self.until_dialog(2)
        self.service.clear_and_disconnect.assert_not_called()
        await conflict.actions[0].on_click(None)
        await asyncio.wait_for(pending, 2)
        self.service.clear_and_disconnect.assert_not_called()
        self.service.start_pilot.assert_not_called()

        pending = asyncio.create_task(self.tap(True))
        dialog = await self.until_dialog(3)
        await dialog.actions[-1].on_click(None)
        conflict = await self.until_dialog(4)
        await conflict.actions[-1].on_click(None)
        await asyncio.wait_for(pending, 2)
        self.service.clear_and_disconnect.assert_awaited_once_with()
        self.service.start_pilot.assert_awaited_once_with("wallet", "revolut")
        self.assertTrue(self.switch.value)
