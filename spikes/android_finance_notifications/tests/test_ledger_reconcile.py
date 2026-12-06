"""Fictional, store-independent reconciliation cases for the ledger read model."""

import hashlib
import unittest
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from financial_ledger.models import NotificationEvidence
from financial_ledger.reconcile import reconcile
from statement_import import Scope, StatementObservation, StatementRow, WallTime
from warren_finance_notifications.contract import Observation


ZONE = ZoneInfo("Europe/Budapest")
DEMO = Scope("synthetic", "demo")
OTHER_ACCOUNT = Scope("synthetic", "different")
OTHER_DATASET = Scope("personal", "demo")
START = datetime(2026, 11, 30, 22, 59, 45, tzinfo=UTC)
SETTLED = START + timedelta(days=1, minutes=2)
IMPORTED = SETTLED + timedelta(days=2)
AMOUNT = 42_550
MERCHANT = "Exámple Corner"
SOURCE_PACKAGES = {
    "fixture": "com.warren.financefixture",
    "wallet": "com.google.android.apps.walletnfcrel",
    "revolut": "com.revolut.revolut",
}


def identifier(label):
    return hashlib.sha256(label.encode("utf-8")).hexdigest()


def wall_time(instant):
    return WallTime(instant.astimezone(ZONE).strftime("%Y-%m-%d %H:%M:%S"), instant, "exact")


def statement(
    label="statement",
    *,
    start=START,
    settled=SETTLED,
    scope=DEMO,
    amount=-AMOUNT,
    fee=0,
    classification="card_purchase",
    status="completed",
    review=False,
):
    row = StatementRow(
        position=2,
        product="Current",
        currency="HUF",
        raw_type="Card Payment" if classification.startswith("card_") else classification.title(),
        raw_state=status.upper(),
        classification=classification,
        direction="outgoing" if amount < 0 else "incoming",
        status=status,
        description=MERCHANT,
        amount_minor=amount,
        fee_minor=fee,
        balance_minor=500_000,
        started=wall_time(start),
        completed=wall_time(settled),
    )
    return StatementObservation(identifier(label), scope, 1, IMPORTED, ZONE.key, row, review)


def notification(
    source,
    *,
    label=None,
    observed=START,
    captured=None,
    transaction_at=None,
    scope=DEMO,
    mapped=True,
    merchant=MERCHANT,
    currency="HUF",
    minor=AMOUNT,
    mode="synthetic",
    last4=None,
):
    observation = Observation(
        observation_id=identifier(label or source),
        observed_at=observed,
        capture_at=captured if captured is not None else observed + timedelta(seconds=1),
        transaction_at=transaction_at,
        amount_minor=minor,
        currency=currency,
        merchant=merchant,
        source_package=SOURCE_PACKAGES[source],
        source_mode=mode,
        card_last4=last4,
    )
    return NotificationEvidence(source, scope, observation, mapped)


class ReconciliationTests(unittest.TestCase):
    def reconcile(self, statements=(), notifications=(), **options):
        return reconcile(statements, notifications, zone=ZONE, scope=DEMO, **options)

    def test_exact_principal_normalized_merchant_and_inclusive_window(self):
        record = statement(fee=80)
        event = notification(
            "fixture",
            observed=START + timedelta(seconds=60),
            merchant="  EXA\u0301MPLE\t   CORNER  ",
        )
        result = self.reconcile((record,), (event,))
        self.assertEqual(len(result.transactions), 1)
        item = result.transactions[0]
        self.assertCountEqual(item.observations, (record, event))
        self.assertEqual((item.amount_minor, item.fee_minor, item.currency), (-AMOUNT, 80, "HUF"))
        self.assertEqual(item.confidence, "confirmed")
        self.assertTrue(item.link_reason)
        self.assertEqual(item.initiated_at, START)
        self.assertEqual(item.settled_at, SETTLED)
        self.assertEqual(item.observed_at, event.observation.observed_at)
        self.assertEqual(item.capture_at, event.observation.capture_at)
        self.assertEqual(item.local_date, record.row.started.local_date)
        self.assertEqual(item.date_basis, "started_local")
        self.assertEqual(item.known_at, IMPORTED)

    def test_just_outside_matching_window_retains_reviewable_separate_evidence(self):
        notice = notification("fixture", observed=START + timedelta(seconds=61))
        result = self.reconcile((statement(),), (notice,), match_seconds=60)
        self.assertEqual(len(result.transactions), 2)
        self.assertTrue(result.review_groups)
        self.assertTrue(all(len(item.observations) == 1 for item in result.transactions))

    def test_card_fee_is_not_purchase_principal(self):
        record = statement(fee=80)
        notice = notification("fixture", minor=AMOUNT + 80)
        result = self.reconcile((record,), (notice,))
        self.assertEqual(len(result.transactions), 2)
        self.assertTrue(result.review_groups)
        self.assertTrue(all(len(item.observations) == 1 for item in result.transactions))

    def test_cross_currency_has_no_inferred_exchange_rate(self):
        result = self.reconcile((statement(),), (notification("fixture", currency="EUR", minor=900),))
        self.assertEqual(len(result.transactions), 2)
        self.assertEqual({item.currency for item in result.transactions}, {"EUR", "HUF"})
        self.assertTrue(result.review_groups)

    def test_unrelated_merchants_do_not_receive_a_fuzzy_link(self):
        result = self.reconcile((statement(),), (notification("fixture", merchant="Exámple Corner Two"),))
        self.assertEqual(len(result.transactions), 2)
        self.assertFalse(result.review_groups)

    def test_known_notification_transaction_time_and_observed_time_are_distinct(self):
        notice = notification(
            "fixture",
            observed=START + timedelta(minutes=4),
            transaction_at=START + timedelta(seconds=20),
        )
        result = self.reconcile((statement(),), (notice,))
        self.assertEqual(len(result.transactions), 1)
        item = result.transactions[0]
        self.assertEqual(item.initiated_at, START)
        self.assertEqual(item.observed_at, notice.observation.observed_at)

    def test_settlement_time_never_stands_in_for_statement_initiation(self):
        notice = notification("fixture", observed=SETTLED)
        result = self.reconcile((statement(),), (notice,))
        self.assertEqual(len(result.transactions), 2)
        self.assertTrue(all(len(item.observations) == 1 for item in result.transactions))

    def test_notice_earlier_than_the_statement_start_remains_unlinked(self):
        notice = notification("fixture", observed=START - timedelta(seconds=1))
        result = self.reconcile((statement(),), (notice,))
        self.assertEqual(len(result.transactions), 2)
        self.assertTrue(result.review_groups)

    def test_unresolved_fold_gives_date_and_review_without_inventing_an_instant(self):
        first_fold = datetime(2026, 10, 25, 0, 30, tzinfo=UTC)
        record = statement(start=first_fold, settled=first_fold + timedelta(hours=5))
        record = replace(record, row=replace(
            record.row, started=WallTime("2026-10-25 02:30:00", None, "ambiguous"),
        ))
        notice = notification("fixture", observed=first_fold)
        result = self.reconcile((record,), (notice,))
        self.assertEqual(len(result.transactions), 2)
        self.assertTrue(result.review_groups)
        item = next(item for item in result.transactions if record in item.observations)
        self.assertIsNone(item.initiated_at)
        self.assertEqual(item.date_basis, "started_local")
        self.assertEqual(item.local_date, record.row.started.local_date)

    def test_unmapped_and_live_mode_observations_can_only_be_candidates(self):
        for notice in (
            notification("fixture", mapped=False),
            notification("wallet", scope=None, mapped=False),
            notification("wallet", mode="real"),
        ):
            with self.subTest(source=notice.source, scope=notice.scope):
                result = self.reconcile((statement(),), (notice,))
                self.assertEqual(len(result.transactions), 2)
                self.assertTrue(result.review_groups)

    def test_explicitly_different_accounts_and_datasets_never_join(self):
        for scope in (OTHER_ACCOUNT, OTHER_DATASET):
            with self.subTest(scope=scope):
                result = self.reconcile((statement(),), (notification("fixture", scope=scope),))
                self.assertTrue(all(len(item.observations) == 1 for item in result.transactions))
                self.assertFalse(result.review_groups)

    def test_conflicting_card_identifiers_prevent_pair_join(self):
        wallet = notification("wallet", last4="1200")
        revolut = notification("revolut", last4="2300")
        result = self.reconcile((), (wallet, revolut))
        self.assertEqual(len(result.transactions), 2)
        self.assertTrue(result.review_groups)

    def test_same_source_distinct_equal_purchases_are_preserved(self):
        first = notification("fixture", label="first")
        second = notification("fixture", label="second", observed=START + timedelta(seconds=8))
        result = self.reconcile((), (first, second))
        self.assertEqual(len(result.transactions), 2)
        self.assertEqual(len({item.canonical_id for item in result.transactions}), 2)
        self.assertFalse(result.review_groups)
        for item in result.transactions:
            self.assertEqual(item.confidence, "provisional")
            self.assertEqual(item.amount_minor, -AMOUNT)
            self.assertIsNone(item.fee_minor)
            self.assertIsNone(item.initiated_at)
            self.assertEqual(item.date_basis, "notification_proxy")

    def test_cross_source_two_by_two_ambiguity_is_never_greedily_paired(self):
        wallet1 = notification("wallet", label="wallet1")
        wallet2 = notification("wallet", label="wallet2", observed=START + timedelta(seconds=2))
        revolut1 = notification("revolut", label="revolut1", observed=START + timedelta(seconds=3))
        revolut2 = notification("revolut", label="revolut2", observed=START + timedelta(seconds=5))
        events = (wallet1, wallet2, revolut1, revolut2)
        result = self.reconcile((), events)
        self.assertEqual(len(result.transactions), 4)
        self.assertTrue(all(item.confidence == "ambiguous" for item in result.transactions))
        self.assertEqual(len(result.review_groups), 1)
        self.assertCountEqual(result.review_groups[0].observation_refs, [event.ref for event in events])

    def test_competing_statement_matches_keep_statements_and_notification_apart(self):
        first = statement("first")
        second = statement("second", start=START + timedelta(seconds=8))
        notice = notification("fixture", observed=START + timedelta(seconds=10))
        result = self.reconcile((first, second), (notice,))
        self.assertEqual(len(result.transactions), 3)
        self.assertTrue(all(len(item.observations) == 1 for item in result.transactions))
        self.assertTrue(result.review_groups)

    def test_unique_wallet_revolut_pair_is_provisional_and_stable_across_order(self):
        wallet = notification("wallet")
        revolut = notification("revolut", observed=START + timedelta(seconds=20))
        forward = self.reconcile((), (wallet, revolut))
        backward = self.reconcile((), (revolut, wallet))
        self.assertEqual(forward, backward)
        self.assertEqual(len(forward.transactions), 1)
        item = forward.transactions[0]
        self.assertCountEqual(item.observations, (wallet, revolut))
        self.assertEqual(item.confidence, "provisional")
        self.assertIsNone(item.initiated_at)

    def test_three_way_clique_can_link_but_transitive_chain_cannot(self):
        record = statement()
        wallet = notification("wallet", observed=START + timedelta(seconds=20))
        revolut = notification("revolut", observed=START + timedelta(seconds=40))
        confirmed = self.reconcile((record,), (wallet, revolut))
        self.assertEqual(len(confirmed.transactions), 1)
        self.assertEqual(confirmed.transactions[0].confidence, "confirmed")
        self.assertCountEqual(confirmed.transactions[0].observations, (record, wallet, revolut))

        wallet = notification("wallet", observed=START + timedelta(seconds=50))
        revolut = notification("revolut", observed=START + timedelta(seconds=100))
        chain = self.reconcile((record,), (wallet, revolut))
        self.assertEqual(len(chain.transactions), 3)
        self.assertTrue(chain.review_groups)
        self.assertTrue(all(len(item.observations) == 1 for item in chain.transactions))

    def test_statement_review_rows_are_retained_without_claiming_confirmation(self):
        first = statement("one", review=True)
        second = statement("two", review=True)
        result = self.reconcile((first, second), ())
        self.assertEqual(len(result.transactions), 2)
        self.assertTrue(all(item.confidence == "ambiguous" for item in result.transactions))
        self.assertEqual(len({item.canonical_id for item in result.transactions}), 2)

    def test_credits_refunds_pending_transfer_and_other_entries_are_retained(self):
        rows = (
            statement("credit", classification="card_credit", amount=AMOUNT),
            statement("refund", classification="refund", amount=AMOUNT),
            statement("pending", status="pending"),
            statement("declined", status="declined"),
            statement("transfer", classification="transfer"),
            statement("exchange", classification="exchange"),
            statement("topup", classification="top_up", amount=AMOUNT),
            statement("unknown", classification="unknown"),
        )
        notice = notification("fixture")
        result = self.reconcile(rows, (notice,))
        self.assertEqual(len(result.transactions), len(rows) + 1)
        self.assertFalse(result.review_groups)
        for record in rows:
            item = next(item for item in result.transactions if record in item.observations)
            self.assertEqual((item.classification, item.status), (record.row.classification, record.row.status))
            self.assertNotEqual(item.confidence, "confirmed")
