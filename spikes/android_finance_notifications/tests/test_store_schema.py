"""Exercise the native schema SQL with an offline synthetic SQLite database."""

import hashlib
import re
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path


DDL_SOURCE = (
    Path(__file__).parents[1] / "extension" / "src" / "flutter" / "warren_finance_notifications"
    / "android" / "src" / "main" / "kotlin" / "com" / "warren" / "financenotifications" / "ObservationStore.kt"
)


class NativeSchemaSmokeTest(unittest.TestCase):
    def test_scoped_identity_constraints_persistence_and_no_raw_fields(self):
        kotlin = DDL_SOURCE.read_text(encoding="utf-8")
        schema = re.findall(r'"""(CREATE TABLE \w+ \(.*?\))"""', kotlin, re.S)
        self.assertEqual(len(schema), 2)
        insert_keys = set(re.findall(r'put\("(\w+)",', kotlin))
        expected = {
            "generation", "key_hash", "observation_id", "observed_ms", "captured_ms",
            "currency", "amount_minor", "merchant", "parser_version",
        }
        self.assertEqual(insert_keys, expected)
        marker = "fixture-test-raw-key-not-safe-to-keep"
        hashed = hashlib.sha256(marker.encode()).hexdigest()
        fields = (1, hashed, "a" * 64, 10, 11, "HUF", 125000, "Fixture Grocery", 1)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "synthetic-store.sqlite3"
            with closing(sqlite3.connect(path)) as db, db:
                for query in schema:
                    db.execute(query)
                columns = {record[1] for record in db.execute("PRAGMA table_info(observation)")}
                self.assertEqual(columns, expected | {"_id"})
                insert = "INSERT INTO observation VALUES (NULL,?,?,?,?,?,?,?,?,?)"
                db.execute(insert, fields)
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute(insert, fields)
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute(insert, (1, "b" * 64, "b" * 64, 12, 13, "GBP", 50, "Fixture Shop", 1))
            self.assertNotIn(marker.encode(), path.read_bytes())
            with closing(sqlite3.connect(path)) as db, db:
                reread = db.execute("SELECT currency,amount_minor,merchant FROM observation WHERE generation=?", (1,))
                self.assertEqual(reread.fetchall(), [("HUF", 125000, "Fixture Grocery")])
                self.assertEqual(db.execute("SELECT count(*) FROM observation WHERE generation=?", (2,)).fetchone(), (0,))
