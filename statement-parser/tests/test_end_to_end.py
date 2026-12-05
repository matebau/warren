"""Full pipeline on every synthetic statement: detection, values, and no personal data out."""

from __future__ import annotations

import importlib
import json
import re
import unicodedata
from pathlib import Path

import pytest

from tests.synth.common import FAKE_PII
from warren_statements import parse_statement
from warren_statements.models import PRIVATE_TRANSFER

FIXTURES = Path(__file__).parent / "fixtures"
BANKS = ["otp", "kh", "erste", "mbh", "revolut", "wise", "generic"]


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[\s\-./]", "", s.casefold())


def _built(bank: str, tmp_path: Path):
    """Regenerate the fixture to a temp file and return (pdf path, expected SynthTx list)."""
    try:
        gen = importlib.import_module(f"tests.synth.{bank}")
    except ModuleNotFoundError:
        pytest.skip(f"no synthetic generator for {bank} yet")
    pdf = tmp_path / f"{bank}.pdf"
    expected = gen.build(pdf)
    return pdf, expected


@pytest.mark.parametrize("bank", BANKS)
def test_committed_fixture_is_detected(bank):
    pdf = FIXTURES / f"{bank}_synthetic.pdf"
    if not pdf.exists():
        pytest.skip("fixture missing")
    assert parse_statement(pdf).bank == bank


@pytest.mark.parametrize("bank", BANKS)
def test_values_match_expected(bank, tmp_path):
    pdf, expected = _built(bank, tmp_path)
    result = parse_statement(pdf)
    got = sorted(result.transactions, key=lambda t: (t.date, t.signed_amount))
    want = sorted(expected, key=lambda s: (s.day, s.amount))
    assert len(got) == len(want)
    for tx, exp in zip(got, want):
        assert tx.date == exp.day
        assert tx.signed_amount == exp.amount
        assert tx.currency == exp.currency
        assert exp.expected_merchant.casefold() in tx.merchant.casefold(), (tx.merchant, exp.expected_merchant)
        if exp.expected_merchant == PRIVATE_TRANSFER:
            assert tx.merchant == PRIVATE_TRANSFER


@pytest.mark.parametrize("bank", BANKS)
def test_no_personal_data_in_output(bank, tmp_path):
    pdf, _ = _built(bank, tmp_path)
    result = parse_statement(pdf)
    out = json.dumps([t.to_dict() for t in result.transactions], ensure_ascii=False)
    flat = _norm(out)
    merchant_digits = [re.sub(r"\D", "", t.merchant) for t in result.transactions]
    for secret in FAKE_PII:
        assert _norm(secret) not in flat, f"leaked a PII item of length {len(secret)}"
        d = re.sub(r"\D", "", secret)
        if len(d) >= 6:
            assert not any(d in m for m in merchant_digits), "leaked a number"
    # Output rows carry exactly the allowlisted fields.
    for row in json.loads(out):
        assert set(row) == {"date", "amount", "currency", "direction", "merchant", "kind"}
