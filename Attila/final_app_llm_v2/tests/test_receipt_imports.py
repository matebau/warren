"""Receipt background work through the app and queue entry points."""

import asyncio
import os
import threading
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import flet as ft

from main import main
from read_receipt import Receipt, iter_saved_receipts
from receipt_imports import ReceiptImports


RECEIPT = Receipt(merchant="Test Market", date=date(2026, 12, 6), items=[], total=1250, currency="HUF")


def descendants(control):
    yield control
    for child in getattr(control, "controls", ()):
        yield from descendants(child)
    if isinstance(control, (ft.Container, ft.SafeArea)) and control.content is not None:
        yield from descendants(control.content)


class TestReceiptImports(unittest.IsolatedAsyncioTestCase):
    async def test_same_photo_queued_twice_scans_and_saves_once(self):
        with TemporaryDirectory() as folder, patch("read_receipt.read_receipt_image", return_value=RECEIPT) as scan:
            output = Path(folder)
            imports = ReceiptImports(output, lambda _job: None)
            first = imports.enqueue("first.jpg", b"same photo", "test-key")
            second = imports.enqueue("second.jpg", b"same photo", "test-key")
            await asyncio.wait_for(asyncio.gather(first.task, second.task), timeout=5)
            self.assertEqual((first.state, second.state), ("saved", "already_saved"))
            self.assertEqual(scan.call_count, 1)
            self.assertEqual(list(iter_saved_receipts(output_dir=output)), [RECEIPT])
            self.assertEqual(first.saved_path, second.saved_path)
            await imports.delete_saved(first.saved_path)
            self.assertEqual(imports.jobs, [])

            rescan = imports.enqueue("first.jpg", b"same photo", "test-key")
            await asyncio.wait_for(rescan.task, timeout=5)
            self.assertEqual(rescan.state, "saved")
            self.assertEqual(scan.call_count, 2)

    async def test_duplicate_review_never_blocks_the_next_import(self):
        other = RECEIPT.model_copy(update={"merchant": "Other market"})
        with TemporaryDirectory() as folder, \
                patch("read_receipt.read_receipt_image", side_effect=[RECEIPT, RECEIPT, other]) as scan:
            imports = ReceiptImports(Path(folder), lambda _job: None)
            first = imports.enqueue("1.jpg", b"first photo", "test-key")
            second = imports.enqueue("2.jpg", b"second photo", "test-key")
            third = imports.enqueue("3.jpg", b"third photo", "test-key")
            await asyncio.wait_for(asyncio.gather(first.task, second.task, third.task), timeout=5)
            self.assertEqual((first.state, second.state, third.state), ("saved", "duplicate", "saved"))
            imports.keep(second)
            await asyncio.wait_for(second.task, timeout=5)
            self.assertEqual(second.state, "saved")
            self.assertEqual(scan.call_count, 3)

    async def test_failed_scan_can_retry_with_a_new_key(self):
        with TemporaryDirectory() as folder, \
                patch("read_receipt.read_receipt_image", side_effect=[ValueError("rejected"), RECEIPT]) as scan:
            imports = ReceiptImports(Path(folder), lambda _job: None)
            job = imports.enqueue("1.jpg", b"photo", "previous-key")
            await asyncio.wait_for(job.task, timeout=5)
            self.assertEqual(job.state, "failed")
            imports.retry(job, "replacement-key")
            await asyncio.wait_for(job.task, timeout=5)
            self.assertEqual(job.state, "saved")
            self.assertEqual(scan.call_args.kwargs["api_key"], "replacement-key")

    async def test_gallery_scan_closes_review_and_allows_navigation_during_gemini_request(self):
        finished_waiting = threading.Event()
        scanning = asyncio.Event()
        loop = asyncio.get_running_loop()

        def delayed_scan(data, name, *, api_key):
            self.assertEqual((data, name, api_key), (b"gallery photo", "receipt.jpg", "test-key"))
            loop.call_soon_threadsafe(scanning.set)
            if not finished_waiting.wait(timeout=5):
                raise TimeoutError("Test did not release scanning thread")
            return RECEIPT

        page = MagicMock(platform=ft.PagePlatform.ANDROID, web=False, views=[ft.View()], close_drawer=AsyncMock())
        storage = MagicMock(get=AsyncMock(side_effect={"gemini_api_key": "test-key"}.get))

        with TemporaryDirectory() as folder:
            photo = Path(folder) / "receipt.jpg"
            photo.write_bytes(b"gallery photo")
            picker = MagicMock(pick_files=AsyncMock(return_value=[SimpleNamespace(name=photo.name, path=str(photo), bytes=None)]))
            with patch.dict(os.environ, {"FLET_APP_STORAGE_DATA": folder}), \
                    patch("main.fss.SecureStorage", return_value=storage), \
                    patch("main.ft.FilePicker", return_value=picker), \
                    patch("main.ReceiptImports", side_effect=ReceiptImports) as imports_factory, \
                    patch("read_receipt.read_receipt_image", side_effect=delayed_scan):
                await main(page)
                root = page.add.call_args.args[0]
                await page.drawer.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=1)))
                import_view = root.content
                upload = next(control for control in descendants(import_view) if getattr(control, "content", None) == "Choose photo")
                await upload.on_click(None)
                self.assertFalse(picker.pick_files.call_args.kwargs["with_data"])
                self.assertEqual(page.views[-1].route, "/review")
                send = next(control for control in descendants(page.views[-1]) if getattr(control, "content", None) == "Send to Gemini")
                await send.on_click(None)
                self.assertEqual(len(page.views), 1)
                try:
                    await asyncio.wait_for(scanning.wait(), timeout=3)
                    self.assertFalse(page.appbar.leading.disabled)
                    await page.drawer.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=5)))
                    self.assertIsNot(root.content, import_view)
                    self.assertEqual(imports_factory.call_count, 1)
                finally:
                    finished_waiting.set()

                async def wait_for_save():
                    while not list(iter_saved_receipts(output_dir=Path(folder) / "receipts")):
                        await asyncio.sleep(0.01)

                await asyncio.wait_for(wait_for_save(), timeout=3)
                await page.drawer.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=1)))
                self.assertTrue(any(getattr(control, "value", "") == "Receipt saved" for control in descendants(root.content)))
                view = next(control for control in descendants(root.content) if getattr(control, "content", None) == "View receipt")
                await view.on_click(None)
                dialog = page.show_dialog.call_args.args[0]
                text = [control.value for control in descendants(dialog.content) if isinstance(control, ft.Text)]
                self.assertIn("Test Market", text)
                self.assertIn("1,250 HUF", text)

    async def test_saved_receipts_delete_requires_confirmation_and_targets_one_file(self):
        page = MagicMock(platform=ft.PagePlatform.ANDROID, web=False, views=[ft.View()], close_drawer=AsyncMock())
        with TemporaryDirectory() as folder, patch.dict(os.environ, {"FLET_APP_STORAGE_DATA": folder}), patch("main.fss", None):
            output = Path(folder) / "receipts"
            output.mkdir()
            older = output / "legacy-receipt.json"
            newer = output / "receipt-recent.json"
            for path in (older, newer):
                path.write_text(RECEIPT.model_dump_json(), encoding="utf-8")

            await main(page)
            await page.drawer.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=1)))
            root = page.add.call_args.args[0]
            saved = next(control for control in descendants(root.content) if getattr(control, "content", None) == "Saved receipts")
            await saved.on_click(None)
            history = page.show_dialog.call_args.args[0]
            tiles = history.content.content
            self.assertEqual(len(tiles.controls), 2)

            await tiles.controls[0].on_click(None)
            details = page.show_dialog.call_args.args[0]
            details.open = True
            await details.actions[0].on_click(None)
            self.assertEqual(details.title.value, "Delete receipt?")
            await details.actions[0].on_click(None)
            self.assertTrue(newer.is_file())
            self.assertEqual(details.title.value, "Receipt details")

            await details.actions[0].on_click(None)
            await details.actions[1].on_click(None)
            page.pop_dialog.assert_called_once()
            self.assertEqual(len(tiles.controls), 1)
            self.assertFalse(newer.exists())
            self.assertTrue(older.is_file())
