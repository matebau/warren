import asyncio
import runpy
import unittest
from pathlib import Path
from unittest.mock import patch

import flet as ft

from test_contract import page, row, state
from warren_finance_notifications.contract import decode_page, decode_status


with patch("flet.run"):
    HARNESS = runpy.run_path(str(Path(__file__).parents[1] / "app" / "src" / "main.py"))


class TestPage:
    dialog = None

    def show_dialog(self, dialog):
        self.dialog = dialog

    def pop_dialog(self):
        self.dialog = None


class Feed:
    def __init__(self):
        self.consent = False
        self.granted = False
        self.calls = []
        self.after_read = None

    async def status(self):
        self.calls.append("status")
        return decode_status(state(consent=self.consent, granted=self.granted, connected=self.granted,
                                   source_mode="synthetic" if self.consent else "off"))

    async def enable_synthetic(self):
        self.calls.append("enable")
        self.consent = True
        return await self.status()

    async def open_notification_access_settings(self):
        self.calls.append("settings")
        return "ok"

    async def clear_and_disconnect(self):
        self.calls.append("clear")
        self.consent = False
        return await self.status()

    async def read_observations(self, *, before_id=None):
        self.calls.append("read")
        if self.after_read is not None:
            await self.after_read()
        return decode_page(page(row()), limit=20, before_id=before_id)


def text_of(view):
    return "\n".join(control.value for control in view.root.controls if isinstance(control, ft.Text))


class HarnessTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.page = TestPage()
        self.feed = Feed()
        self.view = HARNESS["Diagnostic"](self.page, self.feed)

    async def test_startup_has_no_dialog_and_requires_both_flags(self):
        await self.view.refresh()
        self.assertEqual(self.feed.calls, ["status"])
        self.assertIn("may expose private messages", text_of(self.view))
        await self.view.enable(None)
        self.assertNotIn("read", self.feed.calls)
        await self.view.open_settings(None)
        self.assertIn("settings", self.feed.calls)
        self.feed.granted = True
        await self.view.refresh()
        self.assertIn("Fixture Grocery · 1,250.00 HUF · Provisional", text_of(self.view))
        self.assertIn("2026-12-05 20:30:00.123 CET", text_of(self.view))

    async def test_revocation_after_read_discards_results(self):
        self.feed.consent = self.feed.granted = True

        async def revoke():
            self.feed.granted = False

        self.feed.after_read = revoke
        await self.view.refresh()
        self.assertIn("Android listener grant Off", text_of(self.view))
        self.assertNotIn("Fixture Grocery", text_of(self.view))

    async def test_pause_suppresses_late_response(self):
        self.feed.consent = self.feed.granted = True
        started = asyncio.Event()
        finish = asyncio.Event()

        async def delay():
            started.set()
            await finish.wait()

        self.feed.after_read = delay
        task = asyncio.create_task(self.view.refresh())
        await started.wait()
        self.view.pause()
        finish.set()
        await task
        self.assertNotIn("Fixture Grocery", text_of(self.view))
        self.feed.after_read = None
        await self.view.resume()
        self.assertIn("Fixture Grocery", text_of(self.view))

    async def test_disconnect_requires_confirmation(self):
        self.feed.consent = self.feed.granted = True
        await self.view.refresh()
        self.view.confirm_disconnect(None)
        self.assertNotIn("clear", self.feed.calls)
        await self.page.dialog.actions[-1].on_click(None)
        self.assertIn("clear", self.feed.calls)
        self.assertNotIn("Fixture Grocery", text_of(self.view))
        self.assertIn("App consent Off", text_of(self.view))
        self.assertIn("Android listener grant On", text_of(self.view))
