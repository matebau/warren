"""Fictional, offline checks for the historical Revolut statement boundary."""

import csv
import io
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from statement_import import Scope, StatementError, StatementStore


HEADER = (
    "Type", "Product", "Started Date", "Completed Date", "Description",
    "Amount", "Fee", "Currency", "State", "Balance",
)
CAFE = (
    "Card Payment", "Current", "2026-11-02 12:20:30", "2026-11-03 08:15:00",
    "Example Cafe", "-4.50", "0.10", "EUR", "COMPLETED", "95.40",
)
TRANSFER = (
    "Transfer", "Current", "2026-11-03 09:00:00", "2026-11-03 09:00:08",
    "Example Incoming Transfer", "20.00", "0.00", "EUR", "COMPLETED", "115.40",
)
GROCERY = (
    "Card Payment", "Current", "2026-11-03 17:00:15", "2026-11-04 10:00:00",
    "Example Grocery", "-2450.00", "0.00", "HUF", "COMPLETED", "37550.00",
)
SECOND_GROCERY = (
    "Card Payment", "Current", "2026-11-03 17:01:15", "2026-11-04 10:00:03",
    "Example Grocery", "-2450.00", "0.00", "HUF", "COMPLETED", "35100.00",
)


def revised(row=CAFE, **changes):
    cells = dict(zip(HEADER, row, strict=True))
    cells.update(changes)
    return tuple(cells[column] for column in HEADER)


class StatementImportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.database_dir = self.root / "private"
        self.store = StatementStore(self.database_dir)
        self.scope = Scope("synthetic", "example-a")
        self.sequence = 0

    def file(self, rows, *, header=HEADER, encoding="utf-8", lineterminator="\r\n"):
        self.sequence += 1
        path = self.root / f"fictional-{self.sequence}.csv"
        output = io.StringIO(newline="")
        writer = csv.writer(output, lineterminator=lineterminator)
        writer.writerow(header)
        writer.writerows(rows)
        path.write_bytes(output.getvalue().encode(encoding))
        return path

    def preview(self, rows, *, scope=None, timezone="Europe/Budapest", **kwargs):
        return self.store.preview_statement(
            self.file(rows), timezone=timezone, scope=scope or self.scope, **kwargs,
        )

    def save(self, rows, **kwargs):
        return self.store.commit_import(self.preview(rows, **kwargs), confirmed=True)

    def observations(self, **kwargs):
        return self.store.read_statement_observations(self.scope, **kwargs).observations

    def test_exact_english_schema_bom_crlf_quoting_and_multicurrency_money(self):
        accented = revised(Description="Minta Kávézó, Pékség")
        source = self.file([accented, GROCERY, TRANSFER, SECOND_GROCERY], encoding="utf-8-sig")
        preview = self.store.preview_statement(source, timezone="Europe/Budapest", scope=self.scope)
        self.assertEqual(preview.accepted_rows, 4)
        self.assertEqual(set(preview.currencies), {"EUR", "HUF"})
        self.assertEqual(dict(preview.type_counts), {"Card Payment": 3, "Transfer": 1})
        self.assertEqual(dict(preview.state_counts), {"COMPLETED": 4})
        self.assertEqual((preview.first_date, preview.last_date), (date(2026, 11, 2), date(2026, 11, 3)))
        self.assertFalse(preview.issues)
        self.assertFalse(preview.balance_warnings)
        self.assertFalse(self.observations())
        result = self.store.commit_import(preview, confirmed=True)
        self.assertEqual(result.inserted_rows, 4)

        rows = [item.row for item in self.observations()]
        cafe = next(row for row in rows if row.description == "Minta Kávézó, Pékség")
        self.assertEqual((cafe.amount_minor, cafe.fee_minor, cafe.balance_minor), (-450, 10, 9540))
        self.assertEqual((cafe.classification, cafe.direction, cafe.status), ("card_purchase", "outgoing", "completed"))
        transfer = next(row for row in rows if row.raw_type == "Transfer")
        self.assertEqual((transfer.amount_minor, transfer.direction, transfer.classification), (2000, "incoming", "transfer"))
        grocery = [row for row in rows if row.currency == "HUF"]
        self.assertEqual([row.amount_minor for row in grocery], [-245000, -245000])
        self.assertEqual({row.balance_minor for row in grocery}, {3755000, 3510000})
        self.assertTrue(all(row.currency_exponent == 2 for row in rows))

        purchases = [item.row for item in self.observations(purchases_only=True)]
        eur = [row for row in purchases if row.currency == "EUR"]
        self.assertEqual((sum(-row.amount_minor for row in eur), sum(row.fee_minor for row in eur)), (450, 10))
        self.assertEqual(sum(-row.amount_minor for row in purchases if row.currency == "HUF"), 490000)

    def test_file_order_balance_with_fee_and_local_day_filter(self):
        opening = revised(
            **{"Started Date": "2026-11-04 22:00:00", "Completed Date": "2026-11-04 22:00:10"},
            Description="Example opening", Amount="20.00", Fee="0.00", Balance="100.00",
        )
        preview = self.preview([opening, CAFE, TRANSFER])
        self.assertFalse(preview.balance_warnings)
        wrong_balance_preview = self.preview([opening, revised(Balance="95.50"), TRANSFER])
        self.assertTrue(wrong_balance_preview.balance_warnings)
        self.store.commit_import(preview, confirmed=True)
        selected = self.observations(start_date=date(2026, 11, 2), end_date=date(2026, 11, 3))
        self.assertEqual([item.row.description for item in selected], ["Example Cafe"])

    def test_nonpurchase_variants_and_noncompleted_state_are_excluded(self):
        rows = [
            CAFE,
            revised(Description="Example credit", Amount="4.50"),
            revised(Type="Transfer", Description="Example transfer"),
            revised(Type="Exchange", Description="Example exchange"),
            revised(Type="Topup", Description="Example topup", Amount="5.00"),
            revised(Type="Refund", Description="Example refund", Amount="5.00"),
            revised(Type="Fictional Unknown", Description="Example unknown"),
            revised(State="PENDING", Description="Example pending"),
            revised(State="REVERTED", Description="Example reverted"),
            revised(State="DECLINED", Description="Example declined"),
            revised(State="FAILED", Description="Example failed"),
        ]
        self.assertEqual(self.save(rows).inserted_rows, len(rows))
        recorded = {item.row.description: item.row for item in self.observations()}
        self.assertEqual(recorded["Example credit"].classification, "card_credit")
        self.assertEqual(recorded["Example credit"].direction, "incoming")
        for description, classification in (
            ("Example transfer", "transfer"), ("Example exchange", "exchange"),
            ("Example topup", "top_up"), ("Example refund", "refund"), ("Example unknown", "unknown"),
        ):
            with self.subTest(description=description):
                self.assertEqual(recorded[description].classification, classification)
        for status in ("pending", "reverted", "declined", "failed"):
            self.assertEqual(recorded[f"Example {status}"].status, status)
        self.assertEqual([item.row.description for item in self.observations(purchases_only=True)], ["Example Cafe"])

    def test_timezones_and_dst_round_trip_keep_unresolved_values(self):
        ambiguous = revised(**{
            "Started Date": "2026-10-25 02:35:00", "Completed Date": "2026-10-25 03:15:00",
            "Description": "Example duplicated hour",
        })
        nonexistent = revised(**{
            "Started Date": "2026-03-29 02:35:00", "Completed Date": "2026-03-29 03:15:00",
            "Description": "Example skipped hour",
        })
        self.save([CAFE, ambiguous, nonexistent])
        rows = {item.row.description: item.row for item in self.observations()}
        self.assertEqual(rows["Example Cafe"].started.utc, datetime(2026, 11, 2, 11, 20, 30, tzinfo=UTC))
        self.assertEqual(rows["Example Cafe"].completed.utc, datetime(2026, 11, 3, 7, 15, tzinfo=UTC))
        for description, raw, resolution in (
            ("Example duplicated hour", "2026-10-25 02:35:00", "ambiguous"),
            ("Example skipped hour", "2026-03-29 02:35:00", "nonexistent"),
        ):
            time = rows[description].started
            self.assertEqual((time.raw, time.utc, time.resolution), (raw, None, resolution))
        utc_scope = Scope("synthetic", "example-utc")
        self.save([CAFE], scope=utc_scope, timezone="UTC")
        utc_row = self.store.read_statement_observations(utc_scope).observations[0].row
        self.assertEqual(utc_row.started.utc, datetime(2026, 11, 2, 12, 20, 30, tzinfo=UTC))
        with self.assertRaises(StatementError):
            self.preview([CAFE], timezone="UTC")

    def test_local_calendar_day_is_distinct_from_utc_day(self):
        midnight = revised(**{"Started Date": "2026-11-02 00:01:00"})
        self.save([midnight])
        local_day = self.observations(start_date=date(2026, 11, 2), end_date=date(2026, 11, 3))
        self.assertEqual(len(local_day), 1)
        self.assertEqual(local_day[0].row.started.utc.date(), date(2026, 11, 1))
        self.assertFalse(self.observations(start_date=date(2026, 11, 1), end_date=date(2026, 11, 2)))

    def test_future_and_unconfirmed_timezone_do_not_invent_instants(self):
        future = revised(**{
            "Started Date": "2090-11-02 00:01:00", "Completed Date": "2090-11-02 01:01:00",
        })
        preview = self.preview([CAFE, future], timezone="UTC")
        self.assertEqual(preview.accepted_rows, 1)
        self.assertEqual([(issue.row, issue.reason) for issue in preview.issues], [(3, "future_timestamp")])
        with self.assertRaises(StatementError):
            self.store.commit_import(preview, confirmed=True)
        for timezone in ("", "Etc/DoesNotExist"):
            with self.subTest(timezone=timezone), self.assertRaises(StatementError):
                self.preview([CAFE], timezone=timezone)
        self.assertFalse(self.observations())

    def test_exact_decimal_edge_and_equivalent_presentation_share_identity(self):
        limit_row = revised(Amount="-92233720368547758.07", Fee="0.01", Balance="-92233720368547758.07")
        self.assertEqual(self.save([limit_row]).inserted_rows, 1)
        amount = self.observations()[0].row.amount_minor
        self.assertEqual(amount, -(2**63 - 1))
        overflow = self.preview([revised(Amount="92233720368547758.08")])
        self.assertFalse(overflow.accepted_rows)
        self.assertEqual(len(overflow.issues), 1)
        equivalent = self.save([revised(limit_row, Amount="-092233720368547758.07", Fee="+0.01")])
        self.assertEqual((equivalent.inserted_rows, equivalent.matched_rows), (0, 1))

    def test_as_of_import_filter_uses_ingestion_and_never_treats_settlement_as_known(self):
        self.save([CAFE])
        item = self.observations()[0]
        self.assertIsNotNone(item.imported_at.utcoffset())
        self.assertFalse(self.observations(known_by=item.row.completed.utc))
        self.assertFalse(self.observations(known_by=item.imported_at - timedelta(microseconds=1)))
        self.assertEqual(len(self.observations(known_by=item.imported_at)), 1)

    def test_invalid_values_reject_entire_preview_without_echoing_data(self):
        sentinel = "PRIVATE-FICTIONAL-SENTINEL"
        cases = {
            "missing started": revised(**{"Started Date": "", "Description": sentinel}),
            "missing completed": revised(**{"Completed Date": "", "Description": sentinel}),
            "invalid day": revised(**{"Started Date": "2026-02-30 00:01:00", "Description": sentinel}),
            "reversed dates": revised(**{"Completed Date": "2026-10-01 09:00:00", "Description": sentinel}),
            "unsupported currency": revised(Description=sentinel, Currency="GBP"),
            "extra precision": revised(Description=sentinel, Amount="-0.001"),
            "huge": revised(Description=sentinel, Amount="99999999999999999999999999"),
            "bad decimal syntax": revised(Description=sentinel, Amount="1e3"),
            "decimal comma": revised(Description=sentinel, Amount="1,00"),
            "negative fee": revised(Description=sentinel, Fee="-0.01"),
            "missing balance": revised(Description=sentinel, Balance=""),
            "unsupported product": revised(Description=sentinel, Product="Unverified product"),
            "embedded account number": revised(Description="Example account number 12345678"),
            "embedded credential": revised(Description="Example password: fictional-secret"),
            "embedded long card number": revised(Description="Example 1111-2222-3333-4444"),
            "excessive description": revised(Description=sentinel * 25),
            "extra cells": (*revised(Description=sentinel), "extra"),
            "missing cells": revised(Description=sentinel)[:-1],
        }
        for kind, row in cases.items():
            with self.subTest(kind=kind):
                preview = self.preview([CAFE, row])
                self.assertEqual(preview.accepted_rows, 1)
                self.assertEqual(len(preview.issues), 1)
                self.assertEqual(preview.issues[0].row, 3)
                with self.assertRaises(StatementError) as error:
                    self.store.commit_import(preview, confirmed=True)
                self.assertNotIn(sentinel, str(error.exception))
                self.assertNotIn(sentinel, repr(preview))
        self.assertFalse(self.observations())
        self.assertFalse(self.store.list_import_batches(self.scope))

    def test_headers_malformed_csv_and_decode_errors_have_safe_messages(self):
        wrong_headers = (HEADER[::-1], (*HEADER, "Unexpected"), (*HEADER[:-1], "Amount"))
        files = [self.file([CAFE], header=header) for header in wrong_headers]
        malformed = self.file([])
        malformed.write_bytes(malformed.read_bytes() + b'"Unclosed private fictional field')
        undecodable = self.file([])
        undecodable.write_bytes(undecodable.read_bytes() + b"\xff")
        for path in [*files, malformed, undecodable]:
            with self.subTest(file=path.name):
                with self.assertRaises(StatementError) as error:
                    preview = self.store.preview_statement(path, timezone="UTC", scope=self.scope)
                    self.store.commit_import(preview, confirmed=True)
                self.assertNotIn("Unclosed private", str(error.exception))
                self.assertNotIn(path.name, str(error.exception))
        self.assertFalse(self.observations())

    def test_input_size_and_row_limits_fail_without_partial_storage(self):
        path = self.file([CAFE, GROCERY])
        for setting, limit, reason in (
            ("MAX_BYTES", path.stat().st_size - 1, "file_too_large"),
            ("MAX_ROWS", 1, "too_many_rows"),
        ):
            with self.subTest(setting=setting):
                with patch(f"statement_import.parser.{setting}", limit):
                    with self.assertRaises(StatementError) as error:
                        self.store.preview_statement(path, timezone="UTC", scope=self.scope)
                self.assertEqual(error.exception.reason, reason)
        self.assertFalse(self.observations())
        self.assertFalse(self.store.list_import_batches(self.scope))

    def test_preview_reports_safe_unknown_codes_without_source_values(self):
        preview = self.preview([revised(Type="Fictional Memo", State="FICTIONAL STATE")])
        self.assertEqual(dict(preview.type_counts), {"UNKNOWN": 1})
        self.assertEqual(dict(preview.state_counts), {"UNKNOWN": 1})
        self.assertNotIn("FICTIONAL STATE", repr(preview))

    def test_preview_commit_requires_confirmation_and_a_fresh_preview_on_file_change(self):
        source = self.file([CAFE])
        preview = self.store.preview_statement(source, timezone="UTC", scope=self.scope)
        with self.assertRaises(StatementError):
            self.store.commit_import(preview)
        source.write_bytes(self.file([GROCERY]).read_bytes())
        with self.assertRaises(StatementError):
            self.store.commit_import(preview, confirmed=True)
        self.assertFalse(self.observations())
        self.assertFalse(self.store.list_import_batches(self.scope))

    def test_exact_repeat_partial_overlap_and_reordered_export_preserve_ids(self):
        path = self.file([CAFE, GROCERY])
        original = self.store.preview_statement(path, timezone="UTC", scope=self.scope)
        first = self.store.commit_import(original, confirmed=True)
        old_ids = {item.row.description: item.observation_id for item in self.observations()}
        duplicate = self.store.preview_statement(path, timezone="UTC", scope=self.scope)
        self.assertTrue(duplicate.already_imported)
        duplicate_result = self.store.commit_import(duplicate, confirmed=True)
        self.assertTrue(duplicate_result.already_imported)
        self.assertEqual(duplicate_result.batch_id, first.batch_id)
        self.assertEqual(duplicate_result.inserted_rows, 0)
        overlap = self.preview([GROCERY, SECOND_GROCERY], timezone="UTC")
        self.assertEqual(overlap.duplicate_rows, 1)
        result = self.store.commit_import(overlap, confirmed=True)
        self.assertEqual((result.inserted_rows, result.matched_rows), (1, 1))
        self.assertEqual(len({item.observation_id for item in self.observations()}), 3)
        reorder = self.save([GROCERY, CAFE], timezone="UTC")
        self.assertEqual((reorder.inserted_rows, reorder.matched_rows), (0, 2))
        cafe = next(item for item in self.observations() if item.row.description == "Example Cafe")
        self.assertEqual(cafe.observation_id, old_ids["Example Cafe"])

    def test_exact_identical_rows_preserve_multiplicity_and_flag_overlap(self):
        first = self.save([CAFE, CAFE])
        self.assertEqual(first.inserted_rows, 2)
        original = self.observations()
        self.assertEqual(len({item.observation_id for item in original}), 2)
        self.assertTrue(all(item.requires_review for item in original))
        overlap = self.preview([CAFE, GROCERY])
        self.assertEqual(overlap.duplicate_rows, 1)
        self.assertGreaterEqual(overlap.ambiguous_rows, 1)
        self.store.commit_import(overlap, confirmed=True)
        larger = self.save([CAFE, CAFE, CAFE])
        self.assertEqual((larger.inserted_rows, larger.matched_rows), (1, 2))
        self.assertEqual(sum(item.row.description == "Example Cafe" for item in self.observations()), 3)

    def test_changed_settlement_keeps_both_observations_for_review(self):
        self.save([revised(State="PENDING")])
        settled = revised(**{"Completed Date": "2026-11-04 05:15:00"})
        self.assertEqual(self.save([settled]).inserted_rows, 1)
        rows = self.observations()
        self.assertEqual({item.row.status for item in rows}, {"pending", "completed"})
        self.assertTrue(all(item.requires_review for item in rows))
        self.assertEqual(len({item.observation_id for item in rows}), 2)

    def test_persistence_cursor_account_and_dataset_isolation_and_confirmed_clear(self):
        synthetic_b = Scope("synthetic", "example-b")
        personal = Scope("personal", self.scope.account_scope)
        with self.assertRaises(StatementError):
            self.preview([CAFE], scope=personal)
        self.save([CAFE, GROCERY])
        self.save([CAFE], scope=synthetic_b)
        self.save([revised(Description="Fictional personal marker")], scope=personal, personal_consent=True)
        reopened = StatementStore(self.database_dir)
        self.assertEqual(len(reopened.list_import_batches(self.scope)), 1)
        first = reopened.read_statement_observations(self.scope, limit=1)
        self.assertIsNotNone(first.next_before_id)
        newer = self.save([SECOND_GROCERY])
        self.assertEqual(newer.inserted_rows, 1)
        older = reopened.read_statement_observations(self.scope, limit=1, before_id=first.next_before_id)
        self.assertEqual([item.row.description for item in older.observations], ["Example Cafe"])
        other = reopened.read_statement_observations(synthetic_b).observations
        self.assertEqual(len(other), 1)
        self.assertNotEqual(other[0].observation_id, older.observations[0].observation_id)
        personal_rows = reopened.read_statement_observations(personal).observations
        self.assertEqual([item.row.description for item in personal_rows], ["Fictional personal marker"])
        self.assertNotIn("Fictional personal marker", repr(personal_rows))
        files = list(self.database_dir.iterdir())
        self.assertEqual(sum(b"Fictional personal marker" in path.read_bytes() for path in files if path.is_file()), 1)
        with self.assertRaises(StatementError):
            self.store.clear_scope(self.scope)
        self.assertEqual(self.store.clear_scope(self.scope, confirmed=True), 3)
        self.assertFalse(self.observations())
        self.assertFalse(self.store.list_import_batches(self.scope))
        self.assertEqual(len(reopened.read_statement_observations(synthetic_b).observations), 1)
        self.assertEqual(len(reopened.read_statement_observations(personal).observations), 1)
        self.assertEqual(self.save([CAFE], timezone="UTC").inserted_rows, 1)

    def test_first_failed_write_allows_new_preview_and_retry(self):
        path = self.file([CAFE])
        preview = self.store.preview_statement(path, timezone="UTC", scope=self.scope)
        with patch("statement_import.store._write_plan", side_effect=sqlite3.OperationalError("private")):
            with self.assertRaisesRegex(StatementError, "^storage_unavailable$"):
                self.store.commit_import(preview, confirmed=True)
        self.assertFalse(self.observations())
        retry = self.store.preview_statement(path, timezone="UTC", scope=self.scope)
        self.assertEqual(self.store.commit_import(retry, confirmed=True).inserted_rows, 1)

    def test_concurrent_preview_requires_renewal_if_match_counts_changed(self):
        preview = self.preview([CAFE, GROCERY])
        self.save([CAFE])
        with self.assertRaisesRegex(StatementError, "^scope_changed_after_preview$"):
            self.store.commit_import(preview, confirmed=True)
        self.assertEqual(len(self.observations()), 1)
        other_store = StatementStore(self.root / "other-private-store")
        with self.assertRaisesRegex(StatementError, "^invalid_preview$"):
            other_store.commit_import(preview, confirmed=True)

    def test_batch_provenance_records_overlap_in_export_order(self):
        first = self.save([CAFE, GROCERY])
        second = self.save([GROCERY, SECOND_GROCERY, CAFE])
        original = self.store.read_batch_rows(self.scope, first.batch_id)
        overlap = self.store.read_batch_rows(self.scope, second.batch_id)
        self.assertEqual([row.position for row in overlap], [2, 3, 4])
        self.assertEqual(overlap[0].observation_id, original[1].observation_id)
        self.assertEqual(overlap[2].observation_id, original[0].observation_id)
        self.assertEqual(self.store.read_batch_rows(Scope("synthetic", "other"), second.batch_id), ())

    def test_as_of_read_does_not_expose_a_later_review_flag(self):
        pending = revised(State="PENDING")
        before = datetime(2026, 12, 1, tzinfo=UTC)
        after = datetime(2026, 12, 2, tzinfo=UTC)
        # Supply deterministic local import instants without altering the statement times.
        with patch("statement_import.store.datetime", wraps=datetime) as clock:
            clock.now.return_value = before
            self.save([pending])
            clock.now.return_value = after
            self.save([CAFE])
        latest = self.observations()
        self.assertTrue(all(item.requires_review for item in latest))
        historical = self.observations(known_by=before)
        self.assertEqual(len(historical), 1)
        self.assertFalse(historical[0].requires_review)
        self.assertFalse(self.observations(known_by=before, purchases_only=True))

    def test_sqlite_write_failure_rolls_back_partial_batch(self):
        self.save([CAFE])
        files = list(self.database_dir.iterdir())
        self.assertEqual(len(files), 1)
        with closing(sqlite3.connect(files[0])) as db, db:
            db.execute("""
                CREATE TRIGGER reject_fiction BEFORE INSERT ON statement_observation
                WHEN NEW.description = 'Fictional forced failure'
                BEGIN SELECT RAISE(ABORT, 'database-only private diagnostic'); END
            """)
        bad = revised(SECOND_GROCERY, Description="Fictional forced failure")
        preview = self.preview([GROCERY, bad])
        with self.assertRaises(StatementError) as error:
            self.store.commit_import(preview, confirmed=True)
        self.assertNotIn("database-only private diagnostic", str(error.exception))
        self.assertEqual(len(self.observations()), 1)
        self.assertEqual(len(self.store.list_import_batches(self.scope)), 1)


if __name__ == "__main__":
    unittest.main()
