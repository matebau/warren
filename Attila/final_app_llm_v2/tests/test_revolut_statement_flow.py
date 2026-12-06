"""Exercise the unified CSV workflow against the actual local statement store."""

import asyncio
import csv
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

import flet as ft

from revolut_statement_flow import REVOLUT_SCOPE, choose_statement_timezone, confirm_csv_preview, import_revolut_statement
from statement_history_view import open_revolut_history
from statement_import import Scope, StatementStore


HEADER = ("Type", "Product", "Started Date", "Completed Date", "Description",
          "Amount", "Fee", "Currency", "State", "Balance")
CARD = ("Card Payment", "Current", "2025-11-02 12:20:30", "2025-11-03 08:15:00",
        "Example Café, North", "-4.50", "0.10", "EUR", "COMPLETED", "95.40")
TRANSFER = ("Transfer", "Current", "2025-11-03 09:00:00", "2025-11-03 09:00:08",
            "Example transfer", "20000.00", "0.00", "HUF", "COMPLETED", "115400.00")


class RevolutStatementFlowTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.source = self.root / "example.csv"
        self.store = StatementStore(self.root / "finance-statements")
        self.page = Mock(spec=ft.Page)
        self.status = []
        self.picker = SimpleNamespace(pick_files=AsyncMock(return_value=[SimpleNamespace(path=str(self.source))]))
        self.write_rows(HEADER, CARD, TRANSFER)

    def write_rows(self, *rows):
        with self.source.open("w", encoding="utf-8-sig", newline="") as stream:
            csv.writer(stream).writerows(rows)

    async def run_import(self, *, timezone="Europe/Budapest", confirm=True):
        with patch("revolut_statement_flow.choose_statement_timezone", return_value=timezone), patch(
            "revolut_statement_flow.confirm_csv_preview", return_value=confirm,
        ) as review:
            result = await import_revolut_statement(self.page, self.picker, self.store, self.status.append)
        return result, review

    async def test_csv_picker_to_database_then_saved_view_and_repeat(self):
        result, review = await self.run_import()
        self.picker.pick_files.assert_awaited_once_with(
            allow_multiple=False, file_type=ft.FilePickerFileType.CUSTOM,
            allowed_extensions=["csv"], with_data=False,
        )
        self.assertEqual(review.await_args.args[1].currencies, ("EUR", "HUF"))
        self.assertEqual(result.inserted_rows, 2)
        reopened = StatementStore(self.store.directory)
        rows = reopened.read_statement_observations(REVOLUT_SCOPE).observations
        card = next(item.row for item in rows if item.row.classification == "card_purchase")
        self.assertEqual((card.currency, card.amount_minor, card.fee_minor), ("EUR", -450, 10))
        self.assertEqual(card.description, CARD[4])
        self.assertFalse(reopened.read_statement_observations(Scope("synthetic", "demo")).observations)
        open_legacy = AsyncMock()
        await open_revolut_history(self.page, reopened, on_open_legacy=open_legacy)
        dialog = self.page.show_dialog.call_args.args[0]
        self.assertEqual(dialog.title.value, "Saved statements")
        self.assertIn(CARD[4], [tile.title.value for tile in dialog.content.content.controls if isinstance(tile, ft.ListTile)])
        self.assertEqual(dialog.actions[0].content, "Earlier statements")
        await dialog.actions[0].on_click(None)
        open_legacy.assert_awaited_once()
        repeated, _ = await self.run_import()
        self.assertEqual((repeated.inserted_rows, repeated.matched_rows), (0, 2))
        self.assertEqual(len(reopened.list_import_batches(REVOLUT_SCOPE)), 1)

    async def test_cancellation_keeps_database_empty(self):
        result, review = await self.run_import(timezone=None)
        self.assertIsNone(result)
        review.assert_not_called()
        self.picker.pick_files.assert_not_called()
        result, review = await self.run_import(confirm=False)
        self.assertIsNone(result)
        review.assert_awaited_once()
        self.assertFalse(self.store.directory.exists())

    async def test_saved_history_confirm_deletes_only_the_chosen_import(self):
        first, _ = await self.run_import()
        self.write_rows(HEADER, CARD)
        second, _ = await self.run_import()
        on_deleted = Mock()
        await open_revolut_history(self.page, self.store, on_deleted=on_deleted)
        dialog = self.page.show_dialog.call_args.args[0]
        history = dialog.content.content
        latest = history.controls[1]
        self.assertEqual(latest.trailing.content, "Delete")

        await latest.trailing.on_click(None)
        self.assertEqual(dialog.title.value, "Delete statement?")
        await dialog.actions[0].on_click(None)
        self.assertEqual(len(self.store.list_import_batches(REVOLUT_SCOPE)), 2)

        await latest.trailing.on_click(None)
        await dialog.actions[1].on_click(None)
        self.assertEqual(dialog.title.value, "Saved statements")
        self.assertEqual(history.controls[0].value, "1 saved import")
        self.assertEqual([batch.batch_id for batch in self.store.list_import_batches(REVOLUT_SCOPE)], [first.batch_id])
        self.assertNotEqual(first.batch_id, second.batch_id)
        on_deleted.assert_called_once_with()

    async def test_timezone_is_prefilled_and_can_be_confirmed(self):
        for suggested, expected in (("", "Europe/Budapest"), ("UTC", "UTC")):
            with self.subTest(suggested=suggested):
                picker = asyncio.create_task(choose_statement_timezone(self.page, suggested=suggested))
                await asyncio.sleep(0)
                dialog = self.page.show_dialog.call_args.args[0]
                self.assertEqual(dialog.content.controls[1].value, expected)
                await dialog.actions[1].on_click(None)
                self.assertEqual(await picker, expected)

    async def test_pdf_or_unreadable_selection_never_persists(self):
        self.source.write_bytes(b"%PDF-1.6 fictional")
        result, review = await self.run_import()
        self.assertIsNone(result)
        review.assert_not_called()
        self.assertIn("English Revolut", self.status[-1])
        self.picker.pick_files.return_value = [SimpleNamespace(path=None)]
        result, _ = await self.run_import()
        self.assertIsNone(result)
        self.assertIn("read locally", self.status[-1])
        self.assertFalse(self.store.directory.exists())

    async def test_preview_approval_does_not_allow_a_changed_file(self):
        async def edit_after_preview(*_args):
            self.write_rows(HEADER, TRANSFER)
            return True

        with patch("revolut_statement_flow.choose_statement_timezone", return_value="UTC"), patch(
            "revolut_statement_flow.confirm_csv_preview", side_effect=edit_after_preview,
        ):
            result = await import_revolut_statement(self.page, self.picker, self.store, self.status.append)
        self.assertIsNone(result)
        self.assertIn("file changed", self.status[-1])
        self.assertFalse(self.store.directory.exists())

    async def test_invalid_preview_has_no_save_action(self):
        self.write_rows(HEADER, CARD[:-1])
        preview = self.store.preview_statement(
            self.source, timezone="UTC", scope=REVOLUT_SCOPE, personal_consent=True,
        )
        review = asyncio.create_task(confirm_csv_preview(self.page, preview))
        await asyncio.sleep(0)
        dialog = self.page.show_dialog.call_args.args[0]
        self.assertEqual([action.content for action in dialog.actions], ["Close"])
        await dialog.actions[0].on_click(None)
        self.assertFalse(await review)
