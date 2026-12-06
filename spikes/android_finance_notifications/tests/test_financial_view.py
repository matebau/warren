"""F6 projection, pinned-Flet callbacks, and private fictional import tests."""

import asyncio
import inspect
import tempfile
import unittest
from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, Mock
from zoneinfo import ZoneInfo

import flet as ft

from financial_ledger import DEMO_SCOPE, FinancialLedger, LedgerView, NotificationEvidence, SourceCoverage, SourcePermissions
from financial_ledger.models import ReviewGroup, Transaction
from statement_import import StatementStore
from test_contract import page, row, state
from test_ledger_reconcile import statement
from warren_finance_notifications import ListenerStatus
from warren_finance_notifications.contract import decode_page, decode_status
from warren_finance_notifications.finance_import_view import DemoImportControls
from warren_finance_notifications.finance_view import create_financial_view
from warren_finance_notifications.finance_view_model import DateRange, picker_date, preset_range, project


BUDAPEST = ZoneInfo("Europe/Budapest")
START = date(2026, 12, 1)
END = date(2026, 12, 5)
NOW = datetime(2026, 12, 4, 17, tzinfo=UTC)


def transaction(key, day, *, amount=-120_000, fee=0, currency="HUF", confidence="confirmed",
                classification="card_purchase", description="Fictional purchase", evidence=()):
    status = "provisional" if confidence == "provisional" else "completed"
    if not evidence and status == "completed":
        started = datetime.combine(day, time(12), BUDAPEST).astimezone(UTC)
        record = statement(key, start=started, settled=started, amount=amount, fee=fee, classification=classification)
        evidence = (replace(record, row=replace(record.row, currency=currency)),)
    return Transaction(
        canonical_id=key, observations=evidence, amount_minor=amount, fee_minor=fee, currency=currency,
        classification=classification, status=status, confidence=confidence, local_date=day,
        date_basis="notification_proxy" if status == "provisional" else "started_local",
        initiated_at=None, settled_at=None, observed_at=NOW if status == "provisional" else None,
        capture_at=NOW if status == "provisional" else None, known_at=NOW, description=description,
    )


def ledger_view(*transactions, start=START, end=END, statement_status="ok", live_status="ok", review_groups=()):
    return LedgerView(
        DEMO_SCOPE, BUDAPEST.key, start, end, None,
        SourceCoverage("statement", statement_status), SourceCoverage("notification", live_status),
        transactions, review_groups,
    )


class FinancialProjectionTests(unittest.TestCase):
    def test_presets_are_today_inclusive_and_use_exclusive_end(self):
        today = date(2026, 12, 6)
        for days, start in ((7, date(2026, 11, 30)), (30, date(2026, 11, 7)), (90, date(2026, 9, 8))):
            with self.subTest(days=days):
                actual = preset_range(days, today)
                self.assertEqual(actual, DateRange(start, date(2026, 12, 7)))

    def test_picker_translates_utc_instant_to_right_calendar_day(self):
        selected_budapest_midnight = datetime(2026, 11, 30, 23, tzinfo=UTC)
        self.assertEqual(picker_date(selected_budapest_midnight, BUDAPEST), START)
        self.assertEqual(picker_date(datetime(2026, 12, 1, 0), BUDAPEST), START)
        self.assertEqual(picker_date(START, BUDAPEST), START)

    def test_statement_zero_differs_from_missing_and_today_remains_partial(self):
        transfer = transaction("transfer", date(2026, 12, 2), amount=500_000, confidence="other",
                               classification="transfer")
        live_only = transaction("notification", date(2026, 12, 3), confidence="provisional")
        projection = project(
            ledger_view(transaction("statement", START), transfer, live_only),
            today=END - timedelta(days=1), selected_currency="HUF",
        )
        days = {point.day: point for point in projection.days}
        self.assertEqual(days[START].confirmed_minor, 120_000)
        self.assertEqual(days[date(2026, 12, 2)].confirmed_minor, 0)
        self.assertIsNone(days[date(2026, 12, 3)].confirmed_minor)
        self.assertEqual(days[date(2026, 12, 3)].provisional_minor, 120_000)
        self.assertIsNone(days[date(2026, 12, 4)].confirmed_minor)
        self.assertTrue(days[date(2026, 12, 4)].partial_today)
        self.assertFalse(days[date(2026, 12, 3)].partial_today)

    def test_filters_leave_range_totals_intact_and_currency_specific(self):
        note = decode_page(page(row()), limit=100, before_id=None).observations[0]
        observation = NotificationEvidence("fixture", DEMO_SCOPE, note)
        ambiguous = transaction("uncertain", START, amount=-5000, confidence="ambiguous", evidence=(observation,))
        view = ledger_view(
            transaction("huf", START, amount=-10_025, fee=17),
            transaction("eur", START, amount=-999, currency="EUR"),
            transaction("provisional", START, amount=-2500, confidence="provisional"),
            transaction("transfer", START, amount=7_000_000, classification="transfer", confidence="other"),
            ambiguous,
            review_groups=(ReviewGroup((observation.ref,), ("ambiguous",)),),
        )
        expected_ids = {
            "purchases": {"huf", "eur", "provisional", "uncertain"}, "provisional": {"provisional"},
            "review": {"uncertain"}, "other": {"transfer"},
        }
        for activity, expected in expected_ids.items():
            with self.subTest(activity=activity):
                projection = project(view, today=START, activity=activity)
                self.assertEqual({item.canonical_id for item in projection.transactions}, expected)
                totals = {total.currency: total for total in projection.totals}
                self.assertEqual(totals["HUF"].confirmed_minor, 10_025)
                self.assertEqual(totals["HUF"].confirmed_fees_minor, 17)
                self.assertEqual(totals["HUF"].provisional_minor, 2500)
                self.assertEqual(totals["HUF"].review_count, 1)
                self.assertEqual(totals["EUR"].confirmed_minor, 999)
        huf = project(view, today=START, selected_currency="HUF")
        self.assertEqual({total.currency for total in huf.totals}, {"HUF"})
        self.assertNotIn("eur", {item.canonical_id for item in huf.transactions})

    def test_unavailable_source_stays_unknown_in_totals(self):
        view = ledger_view(transaction("statement", START), live_status="denied")
        huf, = project(view, today=START).totals
        self.assertEqual(huf.confirmed_minor, 120_000)
        self.assertIsNone(huf.provisional_minor)


class StubPage:
    dialog = None

    def show_dialog(self, dialog):
        self.dialog = dialog

    def pop_dialog(self):
        self.dialog = None


def descendants(control):
    if not isinstance(control, ft.Control) or control.visible is False:
        return
    yield control
    for child in getattr(control, "controls", ()):
        yield from descendants(child)
    for attribute in ("content", "title"):
        yield from descendants(getattr(control, attribute, None))
    for action in getattr(control, "actions", ()) or ():
        yield from descendants(action)


def button(control, label):
    for child in descendants(control):
        if not isinstance(child, (ft.Button, ft.OutlinedButton, ft.TextButton)):
            continue
        content = child.content
        if (content.value if isinstance(content, ft.Text) else content) == label:
            return child
    raise AssertionError(f"Button missing: {label}")


def displayed_text(control):
    return "\n".join(child.value for child in descendants(control) if isinstance(child, ft.Text) and child.value)


async def tap(control, label):
    target = button(control, label)
    if target.disabled:
        raise AssertionError(f"Button disabled: {label}")
    completion = target.on_click(None)
    if inspect.isawaitable(completion):
        await completion


class FinancialViewLifecycleTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.page = StubPage()
        self.native = Mock(
            status=AsyncMock(return_value=ListenerStatus("ok", granted=True, connected=True, source_mode="off")),
            enable_synthetic=AsyncMock(),
            open_notification_access_settings=AsyncMock(return_value="ok"),
            clear_and_disconnect=AsyncMock(),
        )
        self.store = StatementStore(Path(self.temp.name) / "statements")
        self.ledger = Mock(read_view=AsyncMock(side_effect=self.snapshot))
        self.view = create_financial_view(
            self.page, self.native, self.ledger, self.store, scope=DEMO_SCOPE,
            storage_root=Path(self.temp.name), picker=Mock(),
        )
        self.addCleanup(self.view.dispose)
        await self.view.mount()

    async def snapshot(self, _scope, *, start_date, end_date, **_options):
        return ledger_view(
            transaction("sample", start_date, description="Fixture Camera Shop"),
            start=start_date, end=end_date, live_status="disabled",
        )

    async def test_first_use_and_preset_flet_callbacks_do_not_change_permissions(self):
        self.native.status.assert_not_awaited()
        self.ledger.read_view.assert_not_awaited()
        self.assertIsNone(self.view.view)
        await tap(self.view.control, "Select fictional demo")
        self.assertTrue(self.view.demo_selected)
        self.assertIn("Fixture Camera Shop", displayed_text(self.view.control))
        await tap(self.view.control, "Last 30 days")
        options = self.ledger.read_view.await_args.kwargs
        self.assertEqual(options["end_date"] - options["start_date"], timedelta(days=30))
        self.assertEqual(options["timezone"], BUDAPEST.key)
        self.native.enable_synthetic.assert_not_awaited()
        self.native.open_notification_access_settings.assert_not_awaited()
        self.native.clear_and_disconnect.assert_not_awaited()

    async def test_pause_suppresses_late_results_resume_loads_again(self):
        await self.view.select_demo(None)
        waiting = asyncio.Event()
        release = asyncio.Event()

        async def late(scope, **options):
            waiting.set()
            await release.wait()
            return await self.snapshot(scope, **options)

        self.ledger.read_view.side_effect = late
        pending = asyncio.create_task(self.view.refresh())
        try:
            await asyncio.wait_for(waiting.wait(), timeout=2)
            self.view.pause()
            self.assertIsNone(self.view.view)
            self.assertNotIn("Fixture Camera Shop", displayed_text(self.view.control))
        finally:
            release.set()
            await asyncio.wait_for(pending, timeout=2)
        self.assertIsNone(self.view.view)
        self.ledger.invalidate.assert_called()
        self.ledger.read_view.side_effect = self.snapshot
        await self.view.resume()
        self.assertIn("Fixture Camera Shop", displayed_text(self.view.control))

    async def test_revocation_removes_live_rows_without_hiding_statement(self):
        self.native.status.return_value = decode_status(state(accepted=1))
        async def snapshots(_scope, *, start_date, end_date, **_options):
            historical = transaction("st", start_date, description="Fictional historical row")
            if self.native.status.return_value.granted:
                live = transaction("nt", start_date, description="Fixture live-only row", confidence="provisional")
                return ledger_view(historical, live, start=start_date, end=end_date)
            return ledger_view(historical, start=start_date, end=end_date, live_status="denied")

        self.ledger.read_view.side_effect = snapshots
        await self.view.select_demo(None)
        self.assertIn("Fixture live-only row", displayed_text(self.view.control))
        self.native.status.return_value = decode_status(state(granted=False))
        await self.view.refresh()
        text = displayed_text(self.view.control)
        self.assertIn("Fictional historical row", text)
        self.assertNotIn("Fixture live-only row", text)
        self.assertEqual(self.view.view.notification.status, "denied")

    async def test_dispose_ignores_late_refresh_and_future_calls(self):
        await self.view.select_demo(None)
        waiting = asyncio.Event()
        release = asyncio.Event()

        async def late(scope, **options):
            waiting.set()
            await release.wait()
            return await self.snapshot(scope, **options)

        self.ledger.read_view.side_effect = late
        pending = asyncio.create_task(self.view.refresh())
        try:
            await asyncio.wait_for(waiting.wait(), timeout=2)
            self.view.dispose()
        finally:
            release.set()
            await asyncio.wait_for(pending, timeout=2)
        self.assertIsNone(self.view.view)
        calls = self.ledger.read_view.await_count
        await self.view.resume()
        self.assertEqual(self.ledger.read_view.await_count, calls)


class DemoImportControlTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.page = StubPage()
        self.store = StatementStore(self.root / "statements")
        self.on_change = AsyncMock()
        self.picker = Mock(pick_files=AsyncMock(side_effect=RuntimeError("Fictional private error detail")))
        self.panel = DemoImportControls(self.page, self.store, DEMO_SCOPE, self.root, self.picker, self.on_change)
        self.addCleanup(self.panel.dispose)
        self.panel.resume()

    async def test_demo_preview_is_read_only_then_exact_confirm_and_reimport(self):
        await tap(self.panel.control, "Import demo statement")
        self.assertFalse(self.store.list_import_batches(DEMO_SCOPE))
        self.on_change.assert_not_awaited()
        self.assertIn("225", displayed_text(self.panel.control))
        await tap(self.panel.control, "Confirm statement import")
        self.assertIn("Added 225", displayed_text(self.panel.control))
        self.on_change.assert_awaited_once()
        ledger = FinancialLedger(self.store)
        view = await ledger.read_view(
            DEMO_SCOPE, start_date=date(2026, 9, 1), end_date=date(2026, 12, 6),
            timezone=BUDAPEST.key, permissions=SourcePermissions(statement=True),
        )
        total, = project(view, today=date(2026, 12, 6)).totals
        self.assertEqual(total.confirmed_minor, 52_907_000)
        self.assertEqual(len(view.purchase_series()), 214)
        self.assertEqual(len(view.transactions), 225)
        await tap(self.panel.control, "Import demo statement")
        await tap(self.panel.control, "Confirm statement import")
        self.assertIn("Added 0", displayed_text(self.panel.control))
        self.assertIn("Reused 225", displayed_text(self.panel.control))
        self.assertEqual(len(self.store.list_import_batches(DEMO_SCOPE)), 1)

    async def test_statement_clear_requires_a_separate_confirmation(self):
        await tap(self.panel.control, "Import demo statement")
        await tap(self.panel.control, "Confirm statement import")
        await tap(self.panel.control, "Clear demo statements")
        self.assertEqual(len(self.store.list_import_batches(DEMO_SCOPE)), 1)
        await tap(self.page.dialog or self.panel.control, "Confirm statement clear")
        self.assertFalse(self.store.list_import_batches(DEMO_SCOPE))

    async def test_unavailable_picker_leaves_store_unmodified(self):
        await tap(self.panel.control, "Choose demo CSV")
        self.picker.pick_files.assert_awaited_once()
        self.assertFalse(self.store.list_import_batches(DEMO_SCOPE))
        text = displayed_text(self.panel.control)
        self.assertIn("Local file picker unavailable", text)
        self.assertNotIn("Fictional private error detail", text)
        self.on_change.assert_not_awaited()
