"""PDF in, redacted ``Transaction`` rows out. The single public entry point."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from . import banks
from .extract import extract_pdf
from .models import ExtractedDocument, Transaction
from .redact import assert_no_leaks, redact_transactions


@dataclass
class ParseResult:
    bank: str  # adapter id that parsed the file, e.g. "otp"
    transactions: list[Transaction]


def parse_document(doc: ExtractedDocument, bank: str | None = None) -> ParseResult:
    adapter = banks.get_adapter(bank) if bank else banks.detect(doc)
    ctx, raw = adapter.parse(doc)
    txs = redact_transactions(ctx, raw)
    # Defence in depth: refuse to return anything that still contains header personal data.
    assert_no_leaks(ctx, txs)
    # The context (names, account numbers) and raw rows are dropped here on purpose.
    return ParseResult(bank=adapter.bank_id, transactions=txs)


def parse_statement(path: str | Path, bank: str | None = None, password: str | None = None) -> ParseResult:
    """Parse a statement PDF. ``bank`` forces an adapter id instead of auto-detecting."""
    return parse_document(extract_pdf(path, password=password), bank=bank)
