"""Verify the exact sample and personal statements through the dashboard ledger."""

import asyncio
import csv
import tempfile
import threading
import unittest
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import flet as ft

from finance_host_view import FinanceHostController
from theme import palette_for
from finance_dashboard_model import (
    DEMO_END, DEMO_START, DEMO_TIMEZONE, dashboard_projection, merchant_category, seed_sample, transaction_category,
)
from financial_ledger import DEMO_SCOPE, REVOLUT_SCOPE, FinancialLedger, SourceCoverage, SourcePermissions
from revolut_statement_flow import import_revolut_statement
from statement_import import StatementStore
from test_revolut_statement_flow import CARD, HEADER, TRANSFER


class FinanceDashboardTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.store = StatementStore(self.root / "finance-statements")
        self.feed = SimpleNamespace(status=AsyncMock(), read_observations=AsyncMock())
        self.ledger = FinancialLedger(self.store, self.feed)

    async def view(self, scope=DEMO_SCOPE, start=DEMO_START, end=DEMO_END, ledger=None, live=False):
        return await (ledger or self.ledger).read_view(
            scope, start_date=start, end_date=end,
            timezone=DEMO_TIMEZONE if scope == DEMO_SCOPE else "UTC",
            permissions=SourcePermissions(statement=True, synthetic_notifications=live),
        )

    async def test_complete_sample_daily_monthly_and_categories_agree(self):
        seed_sample(self.store, self.root)
        await asyncio.to_thread(seed_sample, self.store, self.root)
        reopened = FinancialLedger(StatementStore(self.store.directory))
        view = await self.view(ledger=reopened)
        result = dashboard_projection(view, "HUF")
        self.assertEqual(len(result.transactions), 225)
        self.assertEqual(sum(tx.classification == "transfer" for tx in result.transactions), 11)
        self.assertEqual((result.purchase_count, result.confirmed_minor, result.fee_minor), (214, 52907000, 0))
        self.assertEqual(sum(cat.amount_minor for cat in result.categories), result.confirmed_minor)
        self.assertEqual(sum(day.confirmed_minor or 0 for day in result.days), result.confirmed_minor)
        self.assertEqual([month.confirmed_principal_minor for month in view.spending_summary("month")],
                         [16378000, 18870000, 13940000, 3719000])
        self.assertEqual(result.days[-1].day, date(2026, 12, 5))
        self.assertIsNone(result.days[-1].confirmed_minor)
        self.assertIsNone(result.provisional_minor)
        self.assertEqual(len(self.store.list_import_batches(DEMO_SCOPE)), 1)

    async def test_sample_presets_on_frozen_december_six(self):
        seed_sample(self.store, self.root)
        frozen_today = date(2026, 12, 6)
        for days, expected in ((7, 4387000), (30, 15179000), (90, 49314000)):
            with self.subTest(days=days):
                view = await self.view(start=frozen_today - timedelta(days=days - 1),
                                       end=frozen_today + timedelta(days=1))
                projection = dashboard_projection(view, "HUF")
                self.assertEqual(projection.confirmed_minor, expected)
                self.assertEqual(projection.days[-1].day, frozen_today)
                self.assertIsNone(projection.days[-1].confirmed_minor)

    async def test_explicit_clear_is_preserved_after_sample_reopen(self):
        seed_sample(self.store, self.root)
        self.assertEqual(self.store.clear_scope(DEMO_SCOPE, confirmed=True), 225)
        reopened = StatementStore(self.store.directory)
        seed_sample(reopened, self.root)
        self.assertFalse(reopened.list_import_batches(DEMO_SCOPE))
        result = dashboard_projection(await self.view(ledger=FinancialLedger(reopened)), "HUF")
        self.assertIsNone(result.confirmed_minor)
        self.assertTrue(result.complete)
        self.assertFalse(result.transactions)

    async def test_personal_import_drives_separate_currency_and_category_dashboard(self):
        seed_sample(self.store, self.root)
        source = self.root / "fictional-personal.csv"
        credit = tuple("5.00" if i == 5 else "Example refund" if i == 4 else value for i, value in enumerate(CARD))
        with source.open("w", encoding="utf-8", newline="") as stream:
            csv.writer(stream).writerows((HEADER, CARD, TRANSFER, credit))
        picker = SimpleNamespace(pick_files=AsyncMock(return_value=[SimpleNamespace(path=str(source))]))
        with patch("revolut_statement_flow.choose_statement_timezone", return_value="UTC"), patch(
            "revolut_statement_flow.confirm_csv_preview", return_value=True,
        ):
            await import_revolut_statement(None, picker, self.store, lambda _message: None)
            repeated = await import_revolut_statement(None, picker, self.store, lambda _message: None)
        self.assertEqual(repeated.inserted_rows, 0)
        self.assertEqual(self.store.statement_date_bounds(REVOLUT_SCOPE), (date(2025, 11, 2), date(2025, 11, 3)))
        personal = await self.view(REVOLUT_SCOPE, date(2025, 11, 1), date(2025, 11, 5), live=True)
        self.assertEqual(personal.notification.status, "disabled")
        self.feed.status.assert_not_awaited()
        self.feed.read_observations.assert_not_awaited()
        eur = dashboard_projection(personal, "EUR")
        self.assertEqual((eur.confirmed_minor, eur.fee_minor, eur.refund_minor), (450, 10, 500))
        self.assertEqual([(cat.name, cat.amount_minor) for cat in eur.categories], [("Uncategorized", 450)])
        huf = dashboard_projection(personal, "HUF")
        self.assertEqual(huf.confirmed_minor, 0)
        self.assertFalse(huf.categories)
        self.assertEqual([day.confirmed_minor for day in huf.days], [None, None, 0, None])
        self.assertEqual(len((await self.view()).transactions), 225)

    async def test_source_error_and_invalidation_hide_derived_statement_total(self):
        seed_sample(self.store, self.root)
        view = await self.view()
        failed = replace(view, statement=SourceCoverage("statement", "error"))
        projection = dashboard_projection(failed, "HUF")
        self.assertIsNone(projection.confirmed_minor)
        self.assertFalse(projection.categories)
        self.assertFalse(projection.complete)

        entered, release = threading.Event(), threading.Event()

        class SlowStore(StatementStore):
            def read_statement_observations(self, *args, **kwargs):
                entered.set()
                if not release.wait(5):
                    raise RuntimeError("test timed out")
                return super().read_statement_observations(*args, **kwargs)

        ledger = FinancialLedger(SlowStore(self.store.directory))
        task = asyncio.create_task(self.view(ledger=ledger))
        try:
            self.assertTrue(await asyncio.to_thread(entered.wait, 2))
            ledger.invalidate()
        finally:
            release.set()
        result = await task
        self.assertEqual(result.statement.reason, "invalidated")
        self.assertFalse(result.transactions)

    async def test_realistic_csv_descriptions_use_the_same_categories_as_transaction_rows(self):
        source = self.root / "merchant-descriptions.csv"
        purchases = (
            ("Card Payment", "Current", "2025-11-02 12:20:30", "2025-11-02 12:21:30",
             "LIDL 0301 Budapest XI. kerület", "-3987.00", "0.00", "HUF", "COMPLETED", "16013.00"),
            ("Card Payment", "Current", "2025-11-02 14:31:30", "2025-11-02 14:32:30",
             "BKK Zrt. Budapest", "-450.00", "0.00", "HUF", "COMPLETED", "15563.00"),
            ("Card Payment", "Current", "2025-11-02 16:43:30", "2025-11-02 16:44:30",
             "Unknown POS Merchant", "-100.00", "0.00", "HUF", "COMPLETED", "15463.00"),
            ("Transfer", "Current", "2025-11-02 17:20:30", "2025-11-02 17:21:30",
             "Lidl 0301 Budapest", "-5000.00", "0.00", "HUF", "COMPLETED", "10463.00"),
        )
        with source.open("w", encoding="utf-8", newline="") as stream:
            csv.writer(stream).writerows((HEADER, *purchases))
        preview = self.store.preview_statement(source, timezone="UTC", scope=REVOLUT_SCOPE, personal_consent=True)
        self.store.commit_import(preview, confirmed=True)
        view = await self.view(REVOLUT_SCOPE, date(2025, 11, 1), date(2025, 11, 3))
        result = dashboard_projection(view, "HUF")
        self.assertEqual([(category.name, category.amount_minor) for category in result.categories],
                         [("Groceries", 398700), ("Transport", 45000), ("Uncategorized", 10000)])
        self.assertEqual(result.confirmed_minor, 453700)
        self.assertEqual([transaction_category(row) for row in result.transactions],
                         ["Transfer", "Uncategorized", "Transport", "Groceries"])

    async def test_host_prefers_latest_personal_dates_and_discards_overtaken_sample(self):
        planned = []
        page = Mock(spec=ft.Page)
        page.run_task.side_effect = lambda callback, *args: planned.append((callback, args))
        mode = "light"

        open_import = AsyncMock()

        host = FinanceHostController(
            page, self.root, Mock(spec=ft.FilePicker), lambda: palette_for(mode),
            is_android=False, on_open_import=open_import, statement_store=self.store,
        )

        def walk(control):
            yield control
            children = (getattr(control, "content", None), getattr(control, "title", None), *getattr(control, "controls", ()))
            for child in children:
                if isinstance(child, ft.Control):
                    yield from walk(child)

        def texts(control):
            for item in walk(control):
                if isinstance(item, ft.Text):
                    yield item.value
                if isinstance(getattr(item, "content", None), str):
                    yield item.content

        initial_started = asyncio.Event()
        release = asyncio.Event()
        read = host._ledger.read_view

        async def delayed_read(scope, **kwargs):
            if scope == DEMO_SCOPE:
                initial_started.set()
                await release.wait()
            return await read(scope, **kwargs)

        with patch.object(host._ledger, "read_view", side_effect=delayed_read):
            await host.open_view()
            callback, args = planned.pop(0)
            await callback(*args)
            self.assertEqual(host._view.scope, REVOLUT_SCOPE)
            initial_text = tuple(texts(host.control))
            self.assertIn("My spending", initial_text)
            self.assertIn("No statements yet", initial_text)
            self.assertIn("Import statement", initial_text)
            self.assertNotIn("Sample data", initial_text)
            import_button = next(item for item in walk(host.control) if isinstance(item, ft.FilledButton))
            await import_button.on_click(None)
            open_import.assert_awaited_once_with()

            sources = host.control.controls[0].controls[0]
            sample = next(item for item in sources.items if item.content == "Sample data")
            await sample.on_click(None)
            self.assertIn("Sample data", tuple(texts(host.control)))
            callback, args = planned.pop(0)
            sample_task = asyncio.create_task(callback(*args))
            try:
                await asyncio.wait_for(initial_started.wait(), timeout=3)
                csv_path = self.root / "older-personal.csv"
                with csv_path.open("w", encoding="utf-8", newline="") as stream:
                    csv.writer(stream).writerows((HEADER, CARD))
                preview = self.store.preview_statement(
                    csv_path, timezone="UTC", scope=REVOLUT_SCOPE, personal_consent=True,
                )
                self.store.commit_import(preview, confirmed=True)
                host.statement_imported()
            finally:
                release.set()
                await sample_task
            self.assertNotIn("529,070 HUF", tuple(texts(host.control)))
            callback, args = planned.pop(0)
            await callback(*args)

        self.assertEqual(host._view.scope, REVOLUT_SCOPE)
        self.assertEqual(host._view.end_date, date(2025, 11, 3))
        personal_text = tuple(texts(host.control))
        self.assertIn("4.50 EUR", personal_text)
        self.assertIn("Sun, 02 Nov", personal_text)
        self.assertLess(personal_text.index("Spending breakdown"), personal_text.index("Data sources"))
        mode = "dark"
        host._select_chart("categories")
        host.apply_theme()
        self.assertIn("Uncategorized", tuple(texts(host.control)))
        host.on_pause()
        self.assertNotIn("4.50 EUR", tuple(texts(host.control)))

    def test_exact_local_category_mapping(self):
        self.assertEqual(merchant_category("  LÍPÓTI   Pékség "), "Coffee & snacks")
        self.assertEqual(merchant_category("university BUFFET"), "Dining & takeaway")
        self.assertEqual(merchant_category("Lidl fuel station"), "Uncategorized")
        self.assertEqual(merchant_category("KIFLI.HU BUDAPEST HUN"), "Groceries")
        self.assertEqual(merchant_category("MÁV-START Zrt."), "Transport")
        self.assertEqual(merchant_category("SQ *McDonald’s #120 Győr"), "Dining & takeaway")
        self.assertEqual(merchant_category("NETFLIX.COM 1200"), "Subscriptions")
