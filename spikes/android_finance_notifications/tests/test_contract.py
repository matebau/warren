import unittest
from unittest.mock import AsyncMock, patch

from warren_finance_notifications import FinanceNotifications
from warren_finance_notifications.contract import (
    COUNT_FIELDS, REASONS, SYNTHETIC_PACKAGE, decode_page, decode_status,
)


def state(**changes):
    return {
        "schema_version": 1, "status": "ok", "consent": True, "granted": True,
        "connected": True, "source_mode": "synthetic", **dict.fromkeys(COUNT_FIELDS, 0),
        "rejected_by_reason": dict.fromkeys(REASONS, 0), "last_capture_at": None,
        "last_connection_at": "2026-12-05T19:00:00Z", **changes,
    }


def row(**changes):
    return {
        "observation_id": "a" * 64, "source_package": SYNTHETIC_PACKAGE,
        "source_kind": "notification", "source_mode": "synthetic",
        "observed_at": "2026-12-05T19:30:00.123Z", "capture_at": "2026-12-05T19:30:00.147Z",
        "transaction_at": None, "amount_minor": 125000, "currency": "HUF",
        "direction": "outgoing", "merchant": "Fixture Grocery", "card_alias": None,
        "card_last4": None, "status": "provisional", "parser_version": 1,
        "delivery_kind": "live", **changes,
    }


def page(*rows, cursor=None):
    return {"schema_version": 1, "status": "ok", "observations": list(rows), "next_before_id": cursor}


class ContractTests(unittest.TestCase):
    def test_exact_timestamps_units_and_immutable_scope(self):
        item = decode_page(page(row()), limit=10, before_id=None).observations[0]
        self.assertEqual((item.amount_minor, item.currency, item.status), (125000, "HUF", "provisional"))
        self.assertEqual((item.capture_at - item.observed_at).total_seconds(), 0.024)
        self.assertIsNone(item.transaction_at)
        self.assertNotIn("Fixture Grocery", repr(item))
        accented = decode_page(page(row(merchant="Fixture P\u00e9k\u00e1ru")), limit=10, before_id=None)
        self.assertEqual(accented.observations[0].merchant, "Fixture P\u00e9k\u00e1ru")

    def test_rejects_foreign_or_unexpected_private_fields(self):
        cases = [
            {"source_package": "com.google.android.apps.walletnfcrel"}, {"source_mode": "real"},
            {"card_last4": "0000"}, {"transaction_at": "2026-12-05T19:30:00Z"},
            {"raw_body": "fixture raw-only marker"}, {"delivery_kind": "snapshot"},
            {"merchant": "Fixture invalid 123"}, {"merchant": "Fixture Padding "},
            {"status": "settled"}, {"parser_version": True},
        ]
        for change in cases:
            with self.subTest(change=change), self.assertRaises(ValueError):
                decode_page(page(row(**change)), limit=10, before_id=None)

    def test_rejects_non_integer_money_unsupported_currency_and_bad_time(self):
        for change in (
            {"amount_minor": 1.25}, {"amount_minor": True}, {"amount_minor": -5},
            {"amount_minor": 100_000_000_000}, {"currency": "GBP"},
            {"capture_at": "2026-12-05T20:30:00+01:00"}, {"observed_at": "2026-12-05"},
            {"capture_at": "2026-12-05T19:29:59Z"},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                decode_page(page(row(**change)), limit=10, before_id=None)

    def test_cursor_descends_and_page_rejects_duplicate_ids(self):
        self.assertEqual(decode_page(page(row(), cursor=10), limit=1, before_id=12).next_before_id, 10)
        for payload, limit, cursor in (
            (page(row(), cursor=12), 1, 12), (page(row(), cursor=4), 2, None),
            (page(row(), row()), 2, None), (page(row(), row(observation_id="b" * 64)), 1, None),
        ):
            with self.assertRaises(ValueError):
                decode_page(payload, limit=limit, before_id=cursor)

    def test_status_distinguishes_grant_connection_and_local_consent(self):
        granted = decode_status(state(connected=False, consent=False, source_mode="off"))
        self.assertTrue(granted.granted)
        self.assertFalse(granted.consent)
        self.assertFalse(granted.connected)
        with self.assertRaises(ValueError):
            decode_status(state(granted=False, accepted=1))
        with self.assertRaises(ValueError):
            decode_status(state(consent=False, source_mode="synthetic"))

    def test_error_envelope_must_not_include_records(self):
        denied = {"schema_version": 1, "status": "denied"}
        self.assertFalse(decode_page(denied, limit=10, before_id=None).observations)
        with self.assertRaises(ValueError):
            decode_page({**denied, "observations": [row()]}, limit=10, before_id=None)


class BridgeTests(unittest.IsolatedAsyncioTestCase):
    async def test_native_methods_only_on_explicit_calls_and_typed_data(self):
        connector = FinanceNotifications()
        with patch.object(FinanceNotifications, "_invoke_method", AsyncMock(side_effect=[
            state(), state(), {"schema_version": 1, "status": "ok"}, page(row()), state(consent=False, source_mode="off"),
        ])) as invoke:
            await connector.status()
            await connector.enable_synthetic()
            await connector.open_notification_access_settings()
            result = await connector.read_observations(limit=1, before_id=12)
            await connector.clear_and_disconnect()
        self.assertEqual([entry.args[0] for entry in invoke.await_args_list],
                         ["status", "enableSynthetic", "openNotificationAccessSettings", "readObservations", "clearAndDisconnect"])
        self.assertEqual(invoke.await_args_list[3].args[1], {"limit": 1, "before_id": 12})
        self.assertTrue(all(len(item.args) == 1 for index, item in enumerate(invoke.await_args_list) if index != 3))
        self.assertEqual(result.observations[0].merchant, "Fixture Grocery")

    async def test_fails_closed_on_native_error_and_rejects_invalid_input_locally(self):
        connector = FinanceNotifications()
        with patch.object(FinanceNotifications, "_invoke_method", AsyncMock(return_value=page(row(amount_minor=True)))) as invoke:
            with self.assertRaises(ValueError):
                await connector.read_observations(limit=101)
            with self.assertRaises(ValueError):
                await connector.read_observations(before_id=True)
            invoke.assert_not_awaited()
            self.assertEqual((await connector.read_observations()).status, "error")

    async def test_no_settings_success_when_envelope_contains_data(self):
        connector = FinanceNotifications()
        with patch.object(FinanceNotifications, "_invoke_method", AsyncMock(return_value=state())):
            self.assertEqual(await connector.open_notification_access_settings(), "error")
