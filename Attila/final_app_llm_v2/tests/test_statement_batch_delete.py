"""Verify that deleting a CSV import keeps rows shared by the remaining files."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from statement_import import Scope, StatementError, StatementStore


HEADER = "Type,Product,Started Date,Completed Date,Description,Amount,Fee,Currency,State,Balance\n"
FIRST = "Card Payment,Current,2026-01-01 09:00:00,2026-01-01 09:00:02,Cafe,-100,0,HUF,COMPLETED,1000\n"
SHARED = "Card Payment,Current,2026-01-02 09:00:00,2026-01-02 09:00:02,Lidl,-300,0,HUF,COMPLETED,700\n"
LAST = "Card Payment,Current,2026-01-03 09:00:00,2026-01-03 09:00:02,Train,-200,0,HUF,COMPLETED,500\n"


class DeleteStatementBatchTests(unittest.TestCase):
    def test_delete_older_import_preserves_shared_rows_and_their_remaining_provenance(self):
        with TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            store = StatementStore(root / "statements")
            file = root / "export.csv"
            scope = Scope("personal", "personal-revolut")
            other_scope = Scope("personal", "another-account")

            def import_csv(csv_rows, account=scope, timezone="Europe/Budapest"):
                file.write_text(HEADER + csv_rows, encoding="utf-8")
                preview = store.preview_statement(file, timezone=timezone, scope=account, personal_consent=True)
                return store.commit_import(preview, confirmed=True)

            first = import_csv(FIRST + SHARED)
            latest = import_csv(SHARED + LAST)
            unrelated = import_csv(FIRST, account=other_scope)
            self.assertEqual(latest.matched_rows, 1)
            shared_source = store.read_batch_rows(scope, latest.batch_id)[0]

            with self.assertRaisesRegex(StatementError, "delete_confirmation_required"):
                store.delete_import_batch(scope, first.batch_id)
            self.assertFalse(store.delete_import_batch(other_scope, first.batch_id, confirmed=True))
            self.assertEqual(len(store.list_import_batches(scope)), 2)

            self.assertTrue(store.delete_import_batch(scope, first.batch_id, confirmed=True))
            self.assertFalse(store.delete_import_batch(scope, first.batch_id, confirmed=True))
            by_merchant = {observation.row.description: observation for observation in
                           store.read_statement_observations(scope).observations}
            self.assertEqual(set(by_merchant), {"Lidl", "Train"})
            self.assertEqual(by_merchant["Lidl"].observation_id, shared_source.observation_id)
            self.assertEqual(by_merchant["Lidl"].batch_id, latest.batch_id)
            self.assertEqual(by_merchant["Lidl"].row.position, shared_source.position)
            self.assertEqual(store.read_batch_rows(scope, latest.batch_id)[0], shared_source)
            self.assertEqual(store.list_import_batches(other_scope)[0].batch_id, unrelated.batch_id)

            self.assertTrue(store.delete_import_batch(scope, latest.batch_id, confirmed=True))
            self.assertFalse(store.list_import_batches(scope))
            self.assertFalse(store.read_statement_observations(scope).observations)
            self.assertEqual(import_csv(FIRST, timezone="UTC").inserted_rows, 1)
