"""Ledger composition against fictional SQLite and the real Python native-wire decoder."""

import asyncio
import csv
import tempfile
import unittest
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock, patch

from financial_ledger import DEMO_SCOPE, FinancialLedger, SourcePermissions
from statement_import import Scope, StatementStore
from test_contract import page, row, state
from test_statement_import import GROCERY, HEADER, revised
from warren_finance_notifications import FinanceNotifications, ObservationPage
from warren_finance_notifications.contract import decode_page, decode_status


PERMISSIONS = SourcePermissions(statement=True, synthetic_notifications=True)
MATCHING = row(
    observed_at="2026-11-03T16:00:25Z", capture_at="2026-11-03T16:00:25.010Z", amount_minor=245000,
)
HUF_PURCHASE = revised(GROCERY, Description="Fixture Grocery", Fee="0.10")


class FixtureFeed:
    def __init__(self):
        self.state = decode_status(state(accepted=1, last_capture_at=MATCHING["capture_at"]))
        self.page = decode_page(page(MATCHING), limit=100, before_id=None)
        self.calls = []

    async def status(self):
        self.calls.append("status")
        return self.state

    async def read_observations(self, *, limit, before_id):
        self.calls.append(("read", limit, before_id))
        return self.page


class LedgerServiceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.store = StatementStore(self.directory / "db")
        self.feed = FixtureFeed()
        self.ledger = FinancialLedger(self.store, self.feed, map_demo_notifications=True)

    def import_rows(self, *rows):
        path = self.directory / "fictional.csv"
        with path.open("w", newline="", encoding="utf-8") as file:
            csv.writer(file).writerows([HEADER, *rows])
        preview = self.store.preview_statement(path, scope=DEMO_SCOPE, timezone="Europe/Budapest")
        self.store.commit_import(preview, confirmed=True)
        return self.store.list_import_batches(DEMO_SCOPE)[0].imported_at

    async def view(self, service=None, **changes):
        args = {
            "start_date": date(2026, 11, 3), "end_date": date(2026, 11, 4),
            "timezone": "Europe/Budapest", "permissions": PERMISSIONS, **changes,
        }
        return await (service or self.ledger).read_view(DEMO_SCOPE, **args)

    async def test_real_wire_envelope_path_and_stable_refresh(self):
        self.import_rows(HUF_PURCHASE)
        bridge = FinanceNotifications()
        async def wire(method, *args, **_):
            if method == "status":
                return state(accepted=1, last_capture_at=MATCHING["capture_at"], dropped=2, failed=1)
            self.assertEqual(method, "readObservations")
            self.assertEqual(args, ({"limit": 100, "before_id": None},))
            return page(MATCHING)

        with patch.object(FinanceNotifications, "_invoke_method", AsyncMock(side_effect=wire)) as invoke:
            ledger = FinancialLedger(self.store, bridge, map_demo_notifications=True)
            first = await self.view(ledger)
            second = await self.view(ledger)
        self.assertEqual([call.args[0] for call in invoke.await_args_list],
                         ["status", "readObservations", "status"] * 2)
        self.assertEqual(first, second)
        self.assertEqual((first.notification.capture_dropped, first.notification.capture_failed), (2, 1))
        purchase, = first.purchase_series()
        self.assertEqual((purchase.confidence, purchase.link_reason), ("confirmed", "statement_heuristic"))
        self.assertEqual({ref.source for ref in purchase.observation_refs}, {"statement", "fixture"})
        summary, = first.spending_summary()
        self.assertEqual((summary.confirmed_principal_minor, summary.confirmed_purchase_fees_minor,
                          summary.provisional_principal_minor), (245000, 10, 0))

    async def test_access_default_off_and_mapping_explicit(self):
        self.import_rows(HUF_PURCHASE)
        view = await self.view(permissions=SourcePermissions())
        self.assertEqual((view.statement.status, view.notification.status), ("disabled", "disabled"))
        self.assertEqual(self.feed.calls, [])
        self.assertFalse(view.transactions)
        view = await self.view(FinancialLedger(self.store, self.feed))
        self.assertEqual(len(view.transactions), 2)
        self.assertTrue(view.review_groups)
        self.assertEqual({item.confidence for item in view.transactions}, {"confirmed", "ambiguous"})

    async def test_no_later_import_or_capture_leaks_into_as_of(self):
        imported = self.import_rows(HUF_PURCHASE)
        capture = self.feed.page.observations[0].capture_at
        before = await self.view(known_by=capture - timedelta(microseconds=1))
        self.assertFalse(before.transactions)
        during = await self.view(known_by=capture)
        note, = during.transactions
        self.assertEqual(note.confidence, "provisional")
        self.assertIsNone(note.initiated_at)
        after = await self.view(known_by=imported)
        self.assertEqual(len(after.transactions[0].observation_refs), 2)
        self.assertNotEqual(note.canonical_id, after.transactions[0].canonical_id)

    async def test_revoke_recomputes_without_any_cached_live_evidence(self):
        self.import_rows(HUF_PURCHASE)
        first = await self.view()
        self.assertEqual(len(first.transactions[0].observations), 2)
        self.feed.state = decode_status(state(granted=False))
        later = await self.view()
        self.assertEqual(later.notification.status, "denied")
        self.assertIsNone(later.notification.capture_dropped)
        self.assertEqual(len(later.transactions[0].observations), 1)
        self.assertIsNone(later.spending_summary()[0].provisional_principal_minor)
        self.assertNotEqual(first.transactions[0].canonical_id, later.transactions[0].canonical_id)

    async def test_inflight_revocation_and_clear_recompute_separate_sources(self):
        self.import_rows(HUF_PURCHASE)
        pending = asyncio.Event()
        release = asyncio.Event()

        async def slow_page(**_):
            pending.set()
            await release.wait()
            return self.feed.page

        self.feed.read_observations = slow_page
        task = asyncio.create_task(self.view())
        try:
            await asyncio.wait_for(pending.wait(), timeout=2)
            self.store.clear_scope(DEMO_SCOPE, confirmed=True)
            self.feed.state = decode_status(state(granted=False))
            self.ledger.invalidate(notification=True, statement=False)
        finally:
            release.set()
        result = await task
        self.assertEqual(result.statement.status, "partial")
        self.assertEqual(result.notification.reason, "invalidated")
        self.assertFalse(result.transactions)
        self.assertFalse(result.spending_summary())
        result = await self.view()
        self.assertEqual((result.statement.status, result.notification.status), ("ok", "denied"))

    async def test_expired_or_disconnected_feed_never_reads_pages(self):
        expired = SourcePermissions(synthetic_notifications=True, live_until=datetime.now(UTC) - timedelta(seconds=1))
        snapshot = await self.view(permissions=expired)
        self.assertEqual(snapshot.notification.status, "expired")
        self.assertEqual(self.feed.calls, [])
        self.feed.state = decode_status(state(connected=False))
        snapshot = await self.view()
        self.assertEqual(snapshot.notification.status, "disconnected")
        self.assertEqual(self.feed.calls, ["status"])

    async def test_page_denied_or_error_has_no_provisional_zero(self):
        self.import_rows(HUF_PURCHASE)
        for status in ("denied", "error"):
            with self.subTest(status=status):
                self.feed.page = ObservationPage(status)
                snapshot = await self.view()
                self.assertEqual(snapshot.notification.status, status)
                self.assertEqual(len(snapshot.transactions), 1)
                self.assertIsNone(snapshot.spending_summary()[0].provisional_principal_minor)

    async def test_cursor_loop_and_source_limit_never_publish_partial_rows(self):
        async def looping(*, limit, before_id):
            base = 1 if before_id is None else 101
            rows = tuple(row(**{**MATCHING, "observation_id": f"{number:064x}"})
                         for number in range(base, base + limit))
            # Make the second cursor deliberately invalid after decoding the rows.
            payload = decode_page(page(*rows), limit=limit, before_id=before_id)
            return replace(payload, next_before_id=100)

        self.feed.read_observations = looping
        for service, reason in ((self.ledger, "invalid_cursor"),
                                (FinancialLedger(self.store, self.feed, max_source_rows=100), "source_limit_reached")):
            snapshot = await self.view(service)
            self.assertEqual((snapshot.notification.status, snapshot.notification.reason), ("partial", reason))
            self.assertFalse(snapshot.transactions)

    async def test_real_rows_and_non_demo_scope_are_rejected(self):
        synthetic = self.feed.page.observations[0]
        self.feed.page = ObservationPage("ok", (replace(
            synthetic, source_mode="real", source_package="com.revolut.revolut",
        ),))
        snapshot = await self.view()
        self.assertEqual(snapshot.notification.status, "error")
        self.assertFalse(snapshot.transactions)
        with self.assertRaisesRegex(ValueError, "unsupported_ledger_scope"):
            await self.ledger.read_view(
                Scope("personal", "demo"), start_date=date(2026, 11, 3), end_date=date(2026, 11, 4),
                timezone="Europe/Budapest", permissions=PERMISSIONS,
            )

    async def test_monthly_currency_filter_and_credit_totals_stay_separate(self):
        eur = revised(HUF_PURCHASE, Description="Example EUR purchase", Amount="-7.00", Currency="EUR")
        credit = revised(HUF_PURCHASE, Description="Example EUR card credit", Amount="3.00", Fee="0.00", Currency="EUR")
        self.import_rows(HUF_PURCHASE, eur, credit)
        only_statements = SourcePermissions(statement=True)
        snapshot = await self.view(permissions=only_statements)
        by_currency = {item.currency: item for item in snapshot.spending_summary("month")}
        self.assertEqual(by_currency["EUR"].confirmed_principal_minor, 700)
        self.assertEqual(by_currency["EUR"].refund_credit_minor, 300)
        self.assertEqual(by_currency["HUF"].confirmed_principal_minor, 245000)
        self.assertIsNone(by_currency["HUF"].provisional_principal_minor)
        filtered = await self.view(permissions=only_statements, currency="EUR")
        self.assertEqual({item.currency for item in filtered.transactions}, {"EUR"})
        different_zone = await self.view(permissions=only_statements, timezone="UTC")
        self.assertEqual(different_zone.statement.reason, "timezone_mismatch")

    async def test_midnight_match_does_not_double_count_the_following_day(self):
        midnight = revised(HUF_PURCHASE, **{
            "Started Date": "2026-11-03 23:59:40", "Completed Date": "2026-11-04 10:00:00",
        })
        self.import_rows(midnight)
        self.feed.page = decode_page(page(row(
            **{**MATCHING, "observed_at": "2026-11-03T23:00:15Z", "capture_at": "2026-11-03T23:00:15.010Z"},
        )), limit=100, before_id=None)
        earlier = await self.view()
        following = await self.view(start_date=date(2026, 11, 4), end_date=date(2026, 11, 5))
        self.assertEqual(len(earlier.transactions[0].observations), 2)
        self.assertFalse(following.transactions)
