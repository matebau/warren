"""Offline contract, storage and control tests using fictional data."""

import re
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import AsyncMock, patch

from test_contract import page, row, state
from test_harness import HARNESS, TestPage, text_of
from test_store_schema import DDL_SOURCE
from warren_finance_notifications import FinanceNotifications
from warren_finance_notifications.contract import REAL_PACKAGES, REAL_REASONS, decode_page, decode_status


def fictional(source, **changes):
    return row(**{
        "source_package": REAL_PACKAGES[source], "source_mode": "real",
        "merchant": "Example Bakery", **changes,
    })


def pilot_state(source, **changes):
    return state(**{
        "source": source, "source_mode": "real", "consent": True, "granted": True,
        "connected": True, "rejected_by_reason": dict.fromkeys(REAL_REASONS, 0), **changes,
    })


class RealContractTests(unittest.TestCase):
    def test_scoped_pages_keep_equal_payments_independent(self):
        def read(source, identifier):
            rows = page(fictional(source, observation_id=identifier))
            return decode_page(rows, limit=20, before_id=None, source=source).observations[0]

        wallet = read("wallet", "a" * 64)
        revolut = read("revolut", "b" * 64)
        self.assertEqual(wallet.amount_minor, revolut.amount_minor)
        self.assertNotEqual(wallet.observation_id, revolut.observation_id)
        self.assertNotEqual(wallet.source_package, revolut.source_package)

    def test_wrong_source_and_sensitive_fields_fail_decoding(self):
        for source, sample in [
            ("wallet", fictional("revolut")),
            ("wallet", row()),
            (None, fictional("wallet")),
            ("wallet", fictional("wallet", merchant="Card 1234567890123456")),
            ("wallet", fictional("wallet", card_last4="1234")),
            ("wallet", fictional("wallet", raw_title="private")),
        ]:
            with self.subTest(source=source):
                with self.assertRaises(ValueError):
                    decode_page(page(sample), limit=20, before_id=None, source=source)

    def test_scope_and_revocation_omit_diagnostics(self):
        with self.assertRaises(ValueError):
            decode_status(pilot_state("wallet"), source="revolut")
        with self.assertRaises(ValueError):
            decode_status(pilot_state("wallet", granted=False, accepted=1), source="wallet")
        with self.assertRaises(ValueError):
            decode_page(
                {"schema_version": 1, "status": "denied", "observations": [fictional("wallet")]},
                limit=20, before_id=None, source="wallet",
            )

    def test_source_pagination_cursor_must_descend(self):
        payload = page(fictional("wallet"), cursor=7)
        self.assertEqual(decode_page(payload, limit=1, before_id=8, source="wallet").next_before_id, 7)
        with self.assertRaises(ValueError):
            decode_page(payload, limit=1, before_id=7, source="wallet")


class RealControlsTests(unittest.IsolatedAsyncioTestCase):
    async def test_pilot_control_calls_need_explicit_scopes(self):
        connector = FinanceNotifications()
        invoke = AsyncMock(return_value={"schema_version": 1, "status": "ok"})
        with patch.object(FinanceNotifications, "_invoke_method", invoke):
            for sources in [(), ("wallet", "wallet"), ("bank",)]:
                with self.assertRaises(ValueError):
                    await connector.start_pilot(*sources)
            invoke.assert_not_awaited()
            self.assertEqual(await connector.start_pilot("wallet", "revolut"), "ok")
            invoke.assert_awaited_with("startPilot", {"sources": ["wallet", "revolut"]}, timeout=15)
            self.assertEqual(await connector.stop_pilot("wallet", clear=True), "ok")
            invoke.assert_awaited_with("clearPilot", {"source": "wallet"}, timeout=15)
            self.assertEqual(await connector.stop_pilot(), "ok")
            invoke.assert_awaited_with("stopPilot", {"source": None}, timeout=15)


class PilotViewTests(unittest.IsolatedAsyncioTestCase):
    async def test_source_selection_and_clear_require_user_actions(self):
        connector = FinanceNotifications()
        async def bridge(method, args, **_):
            if method == "realStatus":
                return pilot_state(args["source"], consent=False, source_mode="off")
            return {"schema_version": 1, "status": "ok"}

        invoke = AsyncMock(side_effect=bridge)
        host = TestPage()
        view = HARNESS["PilotDiagnostic"](host, connector)
        with patch.object(FinanceNotifications, "_invoke_method", invoke):
            await view.resume()
            self.assertFalse(any(checkbox.value for checkbox in view.selected.values()))
            await view.start(None)
            self.assertNotIn("startPilot", [call.args[0] for call in invoke.await_args_list])
            view.selected["wallet"].value = True
            await view.start(None)
            self.assertIn(
                ("startPilot", {"sources": ["wallet"]}),
                [call.args for call in invoke.await_args_list],
            )
            view.confirm_clear("wallet")
            self.assertNotIn("clearPilot", [call.args[0] for call in invoke.await_args_list])
            await host.dialog.actions[-1].on_click(None)
            self.assertIn(("clearPilot", {"source": "wallet"}), [call.args for call in invoke.await_args_list])

    async def test_state_change_after_native_read_hides_rows(self):
        connector = FinanceNotifications()
        wallet_replies = iter([
            pilot_state("wallet"),
            pilot_state("wallet", consent=False, source_mode="off", granted=False),
        ])

        async def bridge(method, args, **_):
            if method == "readRealObservations":
                return page(fictional("wallet"))
            if args["source"] == "wallet":
                return next(wallet_replies)
            return pilot_state("revolut", consent=False, source_mode="off")

        view = HARNESS["PilotDiagnostic"](TestPage(), connector)
        with patch.object(FinanceNotifications, "_invoke_method", side_effect=bridge):
            await view.resume()
            self.assertNotIn("Example Bakery", text_of(view))
            self.assertIn("Android grant Off", text_of(view))


class IsolatedStoreTests(unittest.TestCase):
    def test_per_source_schema_identity_generation_and_keyset(self):
        kotlin = DDL_SOURCE.read_text(encoding="utf-8")
        schema = re.findall(r'"""(CREATE TABLE \w+ \(.*?\))"""', kotlin, re.S)
        with tempfile.TemporaryDirectory() as temp:
            files = [Path(temp) / f"{source}.db" for source in REAL_PACKAGES]
            for file in files:
                with closing(sqlite3.connect(file)) as db, db:
                    for command in schema:
                        db.execute(command)
                    fields = (1, "a" * 64, "b" * 64, 10, 11, "EUR", 100, "Example Bakery", 1)
                    insert = "INSERT INTO observation VALUES (NULL,?,?,?,?,?,?,?,?,?)"
                    db.execute(insert, fields)
                    with self.assertRaises(sqlite3.IntegrityError):
                        db.execute(insert, fields)
                    db.execute(insert, (1, "c" * 64, "d" * 64, *fields[3:]))
                    db.execute(insert, (2, *fields[1:]))
                    self.assertEqual(db.execute(
                        "SELECT _id FROM observation WHERE generation=1 AND _id<2 ORDER BY _id DESC"
                    ).fetchall(), [(1,)])
                    self.assertEqual(db.execute("SELECT COUNT(*) FROM observation WHERE generation=3").fetchone(), (0,))
            with closing(sqlite3.connect(files[0])) as db, db:
                db.execute("DELETE FROM observation")
            with closing(sqlite3.connect(files[1])) as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM observation").fetchone(), (3,))

if __name__ == "__main__":
    unittest.main()
