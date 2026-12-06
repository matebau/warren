from collections import Counter
from pathlib import Path

import pytest

from tests.synth import common, wise
from warren_statements.banks.generic import GenericAdapter
from warren_statements.banks.revolut import RevolutAdapter
from warren_statements.banks.wise import WiseAdapter
from warren_statements.extract import extract_pdf

FIXTURE = Path(__file__).parent / "fixtures" / "wise_synthetic.pdf"


@pytest.fixture(scope="module")
def parsed():
    if not FIXTURE.exists():
        wise.build(FIXTURE)
    doc = extract_pdf(FIXTURE)
    ctx, txs = WiseAdapter().parse(doc)
    return doc, ctx, txs


def test_matches(parsed):
    doc = parsed[0]
    assert WiseAdapter().matches(doc) >= 0.8
    assert RevolutAdapter().matches(doc) < 0.1
    assert GenericAdapter().matches(doc) <= 0.05


def test_rows_dates_amounts_currencies(parsed):
    _, _, txs = parsed
    assert len(txs) == len(common.FX_TRANSACTIONS)
    got = Counter((t.booking_date, t.amount, t.currency) for t in txs)
    want = Counter((s.day, s.amount, s.currency) for s in common.FX_TRANSACTIONS)
    assert got == want


def test_no_balance_or_reference_rows(parsed):
    _, _, txs = parsed
    for t in txs:
        assert "balance" not in t.description.lower()
        assert "Transaction:" not in t.description


def test_kinds_and_descriptions(parsed):
    _, _, txs = parsed
    for s in common.FX_TRANSACTIONS:
        t = next(t for t in txs if t.booking_date == s.day and t.amount == s.amount)
        assert t.kind == s.kind, (s, t)
        assert s.expected_merchant.lower() in t.description.lower() or s.expected_merchant == "Private transfer"
    card = next(t for t in txs if "Uber" in t.description)
    assert card.description.startswith("Card transaction of 12.50 EUR issued by Uber")
    assert card.currency == "EUR"


def test_person_counterparties(parsed):
    _, _, txs = parsed
    assert {t.counterparty for t in txs if t.counterparty} == {"Nagy Gábor", "Tóth Bence"}
    assert all(t.counterparty is None for t in txs if t.kind == "card")


def test_context_pii(parsed):
    _, ctx, _ = parsed
    assert ctx.bank == "wise"
    assert common.HOLDER_NAME_EN in ctx.holder_names
    assert common.HOLDER_ADDRESS_EN in ctx.addresses
    assert common.IBAN_BE in ctx.account_numbers
    assert common.EMAIL in ctx.other_secrets
    assert "*1234" in ctx.other_secrets
