"""Offline regression tests for receipt model selection and duplicate checks."""

import hashlib
import unittest
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from read_receipt import (
    DEFAULT_RECEIPT_MODEL,
    Receipt,
    ReceiptItem,
    find_duplicate_image,
    find_possible_duplicate,
    iter_saved_receipts,
    read_receipt_image,
    save_receipt,
    types,
)


def receipt(*items: str, **fields) -> Receipt:
    data = {
        "merchant": "Élelmiszer Bolt Kft.",
        "date": date(2026, 12, 6),
        "total": 1299.0,
        "currency": "HUF",
    }
    data.update(fields)
    return Receipt(
        **data,
        items=[
            ReceiptItem(name=name, quantity=None, unit=None, unit_price=None, line_total=None)
            for name in items
        ],
    )


class TestReceiptDuplicates(unittest.TestCase):
    def test_exact_image_digest_is_saved_without_changing_receipt_json(self) -> None:
        incomplete = receipt(merchant=None, date=None, total=None)
        digest = hashlib.sha256(b"same image contents under another filename").hexdigest()
        different = hashlib.sha256(b"another image").hexdigest()
        with TemporaryDirectory() as folder:
            output_dir = Path(folder)
            path = save_receipt(incomplete, output_dir=output_dir, image_sha256=digest)
            self.assertEqual(Receipt.model_validate_json(path.read_bytes()), incomplete)
            self.assertEqual(find_duplicate_image(digest, output_dir=output_dir), incomplete)
            self.assertIsNone(find_duplicate_image(different, output_dir=output_dir))

    def test_rescan_matches_legacy_json_with_changed_ocr_formatting(self) -> None:
        saved = receipt("Tejföl, 20%", "Őrölt kávé", "Császárzsemle")
        rescanned = receipt(
            "CSASZARZSEMLE", "Orolt Kave", "tejfol 20",
            merchant="ELELMISZER-BOLT", total=1299.001, currency="Ft.",
        )
        with TemporaryDirectory() as folder:
            output_dir = Path(folder)
            (output_dir / "receipt-old.json").write_text(saved.model_dump_json(), encoding="utf-8")
            self.assertEqual(list(iter_saved_receipts(output_dir=output_dir)), [saved])
            self.assertEqual(find_possible_duplicate(rescanned, output_dir=output_dir), saved)

    def test_equal_totals_do_not_match_different_items_or_currencies(self) -> None:
        saved = receipt("Kenyer", "Tej")
        with TemporaryDirectory() as folder:
            output_dir = Path(folder)
            save_receipt(saved, output_dir=output_dir)
            self.assertIsNone(find_possible_duplicate(receipt("Vaj", "Sajt"), output_dir=output_dir))
            self.assertIsNone(find_possible_duplicate(receipt("Kenyer", "Tej", currency="EUR"), output_dir=output_dir))

    def test_shorter_merchant_name_needs_overlapping_items(self) -> None:
        saved = receipt("Tészta", merchant="Spar Magyarország Kft.")
        with TemporaryDirectory() as folder:
            output_dir = Path(folder)
            save_receipt(saved, output_dir=output_dir)
            self.assertEqual(find_possible_duplicate(receipt("teszta", merchant="SPAR"), output_dir=output_dir), saved)
            self.assertIsNone(find_possible_duplicate(receipt(merchant="SPAR"), output_dir=output_dir))

    @unittest.skipIf(types is None, "google-genai not installed")
    def test_receipt_uses_the_built_in_model_by_default(self) -> None:
        with patch("read_receipt.extract_with_gemini", return_value=receipt()) as extract:
            read_receipt_image(b"test photo", "receipt.jpg", api_key="paid-test-key")
        self.assertEqual(extract.call_args.kwargs["model"], DEFAULT_RECEIPT_MODEL)
