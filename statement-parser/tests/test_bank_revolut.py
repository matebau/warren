from collections import Counter
from decimal import Decimal
from pathlib import Path

import pytest

from tests.synth import common, revolut
from warren_statements.banks.generic import GenericAdapter
from warren_statements.banks.revolut import RevolutAdapter
from warren_statements.banks.wise import WiseAdapter
from warren_statements.extract import extract_pdf

FIXTURE = Path(__file__).parent / "fixtures" / "revolut_synthetic.pdf"


@pytest.fixture(scope="module")
def parsed():
    expected = revolut.build(FIXTURE)
    doc = extract_pdf(FIXTURE)
    ctx, txs = RevolutAdapter().parse(doc)
    return doc, ctx, txs, expected


def test_matches(parsed):
    doc = parsed[0]
    assert RevolutAdapter().matches(doc) >= 0.98
    assert WiseAdapter().matches(doc) < 0.1
    assert GenericAdapter().matches(doc) <= 0.05


def test_rows_dates_amounts_currencies(parsed):
    _, _, txs, expected = parsed
    assert len(txs) == len(expected)
    got = Counter((t.booking_date, t.amount, t.currency) for t in txs)
    want = Counter((s.day, s.amount, s.currency) for s in expected)
    assert got == want


def test_skipped_sections_and_non_rows(parsed):
    _, _, txs, _ = parsed
    amounts = {(t.amount, t.currency) for t in txs}
    assert (Decimal("-3000"), "HUF") not in amounts  # reverted row
    assert (Decimal("5000"), "HUF") not in amounts and (Decimal("-20000"), "HUF") in amounts
    for t in txs:
        low = t.description.lower()
        assert "balance" not in low and "€1.00 =" not in t.description
        assert "report lost" not in low and "page " not in low and "©" not in t.description


def test_kinds_and_descriptions(parsed):
    _, _, txs, expected = parsed
    for s in expected:
        t = next(t for t in txs if t.booking_date == s.day and t.amount == s.amount and t.currency == s.currency)
        assert t.kind == s.kind, (s, t)
        if s.expected_merchant != "Private transfer":
            assert s.expected_merchant.lower() in t.description.lower(), (s, t)
    spar = next(t for t in txs if t.description.startswith("Spar"))
    assert spar.description.count(" | ") == 2 and " | Card:" in spar.description
    assert spar.counterparty is None
    interest = next(t for t in txs if t.kind == "interest")
    assert interest.amount == Decimal("35") and "Net Interest" in interest.description


def test_person_counterparties(parsed):
    _, _, txs, _ = parsed
    people = {t.counterparty.casefold() for t in txs if t.counterparty}
    assert people == {"nagy gábor", "tóth bence"}
    out = next(t for t in txs if t.amount == Decimal("-15000"))
    assert out.counterparty == "Nagy Gábor"  # no account digits
    assert common.PERSON_ACCOUNT in out.description


def test_context_pii(parsed):
    _, ctx, _, _ = parsed
    assert ctx.bank == "revolut"
    assert common.HOLDER_NAME_EN in ctx.holder_names
    assert "Kovacsne Erzsebet" in ctx.holder_names or "Kovacsne Pelda Erzsebet" in ctx.holder_names
    assert common.HOLDER_ADDRESS_EN in ctx.addresses
    assert common.IBAN_LT in ctx.account_numbers
    assert common.PERSON_ACCOUNT in ctx.account_numbers
    assert common.EMAIL in ctx.other_secrets
    assert "*1234" in ctx.other_secrets
    assert common.CARD_MASKED in ctx.other_secrets
    assert "456789******1234" in ctx.other_secrets
    assert not any(s.startswith("+370") for s in ctx.other_secrets)
    assert ctx.default_currency == "HUF"
