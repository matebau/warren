from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from tests.synth import common, generic
from warren_statements.banks.generic import GenericAdapter
from warren_statements.banks.revolut import RevolutAdapter
from warren_statements.banks.wise import WiseAdapter
from warren_statements.extract import extract_pdf
from warren_statements.models import ExtractedDocument, ExtractedPage

FIXTURE = Path(__file__).parent / "fixtures" / "generic_synthetic.pdf"


@pytest.fixture(scope="module")
def parsed():
    if not FIXTURE.exists():
        generic.build(FIXTURE)
    doc = extract_pdf(FIXTURE)
    ctx, txs = GenericAdapter().parse(doc)
    return doc, ctx, txs


def test_matches(parsed):
    doc = parsed[0]
    assert GenericAdapter().matches(doc) == 0.05
    assert RevolutAdapter().matches(doc) == 0
    assert WiseAdapter().matches(doc) == 0


def test_matches_zero_without_table():
    page = ExtractedPage(1, 595, 842, lines=["Hello", "2026.11.02. only one row 1 000"])
    assert GenericAdapter().matches(ExtractedDocument([page])) == 0.0


def test_rows_dates_amounts(parsed):
    _, _, txs = parsed
    assert len(txs) == len(common.HUF_TRANSACTIONS)
    got = Counter((t.booking_date, t.amount, t.currency) for t in txs)
    want = Counter((s.day, s.amount, "HUF") for s in common.HUF_TRANSACTIONS)
    assert got == want


def test_no_balance_rows(parsed):
    _, _, txs = parsed
    assert all("egyenleg" not in t.description.lower() and "összesen" not in t.description.lower() for t in txs)
    assert Decimal("250000") not in {t.amount for t in txs}


def test_kinds_and_counterparties(parsed):
    _, _, txs = parsed
    for s in common.HUF_TRANSACTIONS:
        t = next(t for t in txs if t.booking_date == s.day and t.amount == s.amount)
        assert t.kind == s.kind, (s, t)
        if s.expected_merchant != "Private transfer":
            assert s.expected_merchant.lower() in t.description.lower()
    people = {t.counterparty for t in txs if t.counterparty}
    assert {"Nagy Gábor", "Szabó Anna Mária"} <= people
    spar = next(t for t in txs if "SPAR" in t.description)
    assert spar.counterparty is None


def test_multiline_description(parsed):
    _, _, txs = parsed
    nagy = next(t for t in txs if t.counterparty == "Nagy Gábor")
    assert nagy.description.endswith(common.PERSON_ACCOUNT)
    assert " | " in nagy.description
    # bank footer must not leak into the last row
    assert all("Fiktív" not in t.description for t in txs)


def test_context_pii(parsed):
    _, ctx, _ = parsed
    assert ctx.bank == "generic"
    assert common.HOLDER_NAME in ctx.holder_names
    assert common.HOLDER_ADDRESS in ctx.addresses
    assert all("Fiktív" not in a for a in ctx.addresses)
    assert common.ACCOUNT_HU in ctx.account_numbers
    assert common.IBAN_HU in ctx.account_numbers
    assert common.CUSTOMER_ID in ctx.other_secrets
    assert common.TAX_ID in ctx.other_secrets
    assert ctx.default_currency == "HUF"


def test_line_based_fallback_without_words():
    lines = [
        "Számlatulajdonos: Teszt Elek",
        "Dátum Leírás Összeg",
        "2026.11.02. Kártyás vásárlás SPAR -4 590",
        "2026.11.03. Átutalás: Nagy Gábor -15 000",
        "Partner számla: 10400000-87654321-00000000",
        "2026.11.05. Beérkező átutalás: MINTA KFT 612 500",
        "Összesen 593 000",
    ]
    doc = ExtractedDocument([ExtractedPage(1, 595, 842, lines=lines)])
    ad = GenericAdapter()
    assert ad.matches(doc) == 0.05
    ctx, txs = ad.parse(doc)
    assert [t.amount for t in txs] == [Decimal("-4590"), Decimal("-15000"), Decimal("612500")]
    assert txs[0].booking_date == date(2026, 11, 2)
    assert txs[1].counterparty == "Nagy Gábor" and txs[1].description.count(" | ") == 1
    assert ctx.holder_names[0] == "Teszt Elek"
