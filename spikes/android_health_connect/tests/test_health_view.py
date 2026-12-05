import asyncio
import unittest
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace

import flet as ft

from warren_health_connect.contract import AccessSnapshot, Metric, SourceMode
from warren_health_connect.health_view import FixtureCoverage, create_health_view
from warren_health_connect.longitudinal import CachedDay, CachedSleepDay, HistoryView


MODE = SourceMode.DEMO_SEEDER
TODAY = date(2026, 12, 6)
YESTERDAY = TODAY - timedelta(days=1)
RECENT = YESTERDAY - timedelta(days=1)
TIME = datetime(2026, 12, 6, 10, tzinfo=UTC)
ZONE = "Europe/Budapest"


class HealthScenario:
    source_mode = MODE

    def __init__(self):
        self.connected = False
        self.metrics = {metric: "denied" for metric in Metric}
        self.history = "denied"
        self.status = "ok"
        self.calls = []
        self.started = asyncio.Event()
        self.unblock = None

    async def access_snapshot(self):
        return AccessSnapshot(self.status, self.history, ZONE, TODAY, TODAY - timedelta(days=29), self.metrics.copy())

    async def request_permissions(self, metrics):
        self.calls.append(("basic", metrics))
        for metric in metrics:
            self.metrics[metric] = "ready"

    async def request_history_permission(self):
        self.calls.append(("older",))
        self.history = "ready"

    async def initialize(self):
        self.calls.append(("initialize",))
        self.connected = True

    async def disconnect(self):
        self.calls.append(("disconnect",))
        self.connected = False

    async def refresh(self):
        self.calls.append(("refresh",))
        self.started.set()
        if self.unblock is not None:
            await self.unblock.wait()

    async def get_history(self):
        self.calls.append(("read",))
        if not self.connected:
            return HistoryView("disconnected")
        access = await self.access_snapshot()
        if access.status != "ok":
            return HistoryView(access.status, access)
        native = tuple(
            CachedDay(metric, RECENT, "ok", value, unit, (MODE.package_name,), TIME)
            for metric, value, unit in ((Metric.STEPS, 50, "steps"), (Metric.SLEEP, 72, "seconds"),
                                        (Metric.EXERCISE, 2400, "seconds"))
            if self.metrics[metric] == "ready"
        )
        sleep = (CachedSleepDay(RECENT, "ok", 7200, 28800, (MODE.package_name,), TIME),)
        return HistoryView(
            "ok", access, ZONE, TODAY - timedelta(days=90), TODAY, native,
            sleep if self.metrics[Metric.SLEEP] == "ready" else (),
        )


class DialogPage:
    def __init__(self):
        self.dialog = None

    def show_dialog(self, dialog):
        self.dialog = dialog

    def pop_dialog(self):
        self.dialog = None


def walk(control):
    yield control
    for child in getattr(control, "controls", ()):
        yield from walk(child)
    if isinstance(getattr(control, "content", None), ft.Control):
        yield from walk(control.content)


def content(view):
    return "\n".join(
        str(ctrl.value if isinstance(ctrl, ft.Text) else ctrl.content)
        for ctrl in walk(view.control)
        if isinstance(ctrl, (ft.Text, ft.Button, ft.OutlinedButton))
    )


class HealthViewTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.fake = HealthScenario()
        self.page = DialogPage()
        self.view = create_health_view(
            self.page, self.fake, self.fake, source_mode=MODE,
            fixture=FixtureCoverage(datetime.fromisoformat("2026-12-05T19:00+01:00")),
        )

    async def make_connected(self):
        self.fake.connected = True
        self.fake.metrics = dict.fromkeys(Metric, "ready")
        await self.view.mount()

    async def test_native_permissions_and_local_consent_are_separate_actions(self):
        await self.view.mount()
        self.assertIn("Permission needed", content(self.view))
        self.assertEqual(self.fake.calls, [("read",)])
        self.view._selected_metrics.remove(Metric.EXERCISE)
        await self.view._grant_basic(None)
        self.assertIn(("basic", (Metric.STEPS, Metric.SLEEP)), self.fake.calls)
        self.assertFalse(self.fake.connected)
        await self.view._enable_cache(None)
        self.assertIn(("initialize",), self.fake.calls)
        self.assertIn("Connected · 2 of 3 metrics allowed", content(self.view))
        self.assertIn("Access denied", content(self.view))
        self.assertNotIn(("older",), self.fake.calls)
        await self.view._grant_history(None)
        self.assertIn(("older",), self.fake.calls)

    async def test_filters_use_derived_sleep_and_do_not_trigger_provider_imports(self):
        await self.make_connected()
        await self.view._select_metric(Metric.SLEEP)(None)
        await self.view._select_days(90)(None)
        shown = content(self.view)
        self.assertIn("8h 00m elapsed average", shown)
        self.assertIn("1 observed / 90 dates", shown)
        self.assertIn("Partial fixture date", shown)
        self.assertNotIn("0h 01m elapsed average", shown)
        self.assertTrue(all(call == ("read",) for call in self.fake.calls))

    async def test_date_pickers_convert_inclusive_date_and_reject_reverse(self):
        await self.make_connected()
        self.view._show_custom(None)
        self.view._date_picker(True)(None)
        dialog = self.page.dialog
        self.assertIsInstance(dialog, ft.DatePicker)
        # Android sends local midnight serialized as a UTC instant the previous evening.
        dialog.value = datetime(2026, 12, 4, 23, tzinfo=UTC)
        dialog.on_change(SimpleNamespace(control=dialog))
        self.view._custom_end = date(2026, 12, 3)
        await self.view._apply_custom(None)
        self.assertIn("Choose dates in order", content(self.view))
        self.view._custom_end = YESTERDAY
        await self.view._apply_custom(None)
        self.assertEqual(self.view._custom.end_date, TODAY)
        self.assertIn("Dec 05, 2026 – Dec 05, 2026", content(self.view))

    async def test_pause_resume_revocation_clears_rendered_sleep(self):
        await self.make_connected()
        self.assertIn("8h 00m", content(self.view))
        self.view.pause()
        self.assertNotIn("8h 00m", content(self.view))
        self.fake.metrics[Metric.SLEEP] = "denied"
        await self.view.resume()
        self.assertIn("Connected · 2 of 3 metrics allowed", content(self.view))
        self.assertNotIn("8h 00m", content(self.view))
        self.assertIn("Access denied", content(self.view))

    async def test_refresh_coalesces_and_dispose_suppresses_late_response(self):
        await self.make_connected()
        self.fake.unblock = asyncio.Event()
        first = asyncio.create_task(self.view._refresh(None))
        await self.fake.started.wait()
        await self.view._refresh(None)
        self.assertEqual(self.fake.calls.count(("refresh",)), 1)
        self.view.dispose()
        self.fake.unblock.set()
        await first
        self.assertEqual(self.view.control.controls, [])
        self.assertIsNone(self.view._view)

    async def test_resume_while_refresh_is_pending_uses_new_permissions(self):
        await self.make_connected()
        self.fake.unblock = asyncio.Event()
        in_flight = asyncio.create_task(self.view._refresh(None))
        await self.fake.started.wait()
        self.view.pause()
        self.fake.metrics[Metric.SLEEP] = "denied"
        await self.view.resume()
        self.assertNotIn("8h 00m", content(self.view))
        self.fake.unblock.set()
        await in_flight
        self.assertIn("Connected · 2 of 3 metrics allowed", content(self.view))
        self.assertNotIn("8h 00m", content(self.view))
        self.assertEqual(self.fake.calls.count(("refresh",)), 1)

    async def test_confirmation_then_disconnect_and_source_guard(self):
        await self.make_connected()
        self.view._confirm_disconnect(None)
        self.assertTrue(self.fake.connected)
        self.assertIsInstance(self.page.dialog, ft.AlertDialog)
        await self.page.dialog.actions[-1].on_click(None)
        self.assertFalse(self.fake.connected)
        self.assertIn("Enable local synthetic cache", content(self.view))
        with self.assertRaises(ValueError):
            create_health_view(self.page, self.fake, self.fake, source_mode=SourceMode.TOOLBOX)

    async def test_unavailable_state_exposes_no_values_or_grant_dialog(self):
        await self.make_connected()
        self.fake.status = "update_required"
        await self.view.resume()
        self.assertIn("Install or update Health Connect", content(self.view))
        self.assertNotIn("Request basic access", content(self.view))
        self.assertNotIn("8h 00m", content(self.view))
