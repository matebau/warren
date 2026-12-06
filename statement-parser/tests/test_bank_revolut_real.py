"""Structural checks of the Revolut adapter against a real statement.

Skipped unless WARREN_REAL_REVOLUT_PDF points to a file. No value of the real document is
hard-coded: everything is read back from the PDF at runtime.
"""

import os
import re
from datetime import date
from decimal import Decimal
from pathlib import Path

import pdfplumber
import pytest

from warren_statements.banks.revolut import RevolutAdapter
from warren_statements.extract import extract_pdf
from warren_statements.parsing import parse_date

PATH = os.environ.get("WARREN_REAL_REVOLUT_PDF")
pytestmark = pytest.mark.skipif(not PATH or not Path(PATH).is_file(), reason="WARREN_REAL_REVOLUT_PDF not set")

_AMT = r"(-?[\d,]+\.\d{2})"
_DATE_ROW = re.compile(r"^[A-Z][a-z]{2} \d{1,2}, \d{4}\b")


@pytest.fixture(scope="module")
def result():
    doc = extract_pdf(PATH)
    ctx, txs = RevolutAdapter().parse(doc)
    return doc, ctx, txs


def _section_rows(doc):
    """Count dated rows per section by scanning lines (independent of the adapter)."""
    counts = {"account": 0, "reverted": 0, "other": 0}
    section = "account"
    for ln in doc.lines:
        if ln.startswith("Account transactions"):
            section = "account"
        elif ln.startswith("Reverted"):
            section = "reverted"
        elif re.match(r"^(Personal and Group Pockets|Deposit) transactions", ln):
            section = "other"
        elif _DATE_ROW.match(ln) and section in counts and re.search(r"[\d,]+\.\d{2}", ln):
            counts[section] += 1
    return counts


def test_totals_match_balance_summary(result):
    doc, _, txs = result
    text = "\n".join(doc.pages[0].lines)
    m = re.search(rf"^Account \(Current Account\) {_AMT} \w{{3}} {_AMT} \w{{3}} {_AMT} \w{{3}}", text, re.M)
    assert m, "balance summary row not found"
    money_out, money_in = Decimal(m.group(2).replace(",", "")), Decimal(m.group(3).replace(",", ""))
    rows = [t for t in txs if t.kind != "interest"]
    assert -sum((t.amount for t in rows if t.amount < 0), Decimal(0)) == money_out
    assert sum((t.amount for t in rows if t.amount > 0), Decimal(0)) == money_in


def test_dates_inside_statement_period(result):
    doc, _, txs = result
    m = re.search(r"Account transactions from (.+?) to (.+?)$", doc.full_text, re.M)
    assert m
    start, end = parse_date(m.group(1)), parse_date(m.group(2))
    assert start and end
    assert txs
    assert all(start <= t.booking_date <= end for t in txs)


def test_reverted_not_emitted(result):
    doc, _, txs = result
    counts = _section_rows(doc)
    assert len([t for t in txs if t.kind != "interest"]) == counts["account"]
    if counts["reverted"]:
        assert counts["account"] > 0


def test_no_rate_or_footer_text(result):
    _, _, txs = result
    for t in txs:
        d = t.description
        assert "€1.00 =" not in d and not re.search(r"[€$£][\d.,]+ =", d)
        low = d.lower()
        for bad in ("report lost", "get help directly", "scan the qr", "page ", "©", "registered"):
            assert bad not in low


def test_every_row_has_kind_and_currency(result):
    _, ctx, txs = result
    assert all(t.currency == ctx.default_currency for t in txs)
    assert all(isinstance(t.booking_date, date) and t.kind for t in txs)
