"""Mbh adapter tests: parse the synthetic fixture directly (no redaction pipeline)."""

from decimal import Decimal
from pathlib import Path

import pytest

from tests.synth import common, mbh as synth
from warren_statements.banks.mbh import MbhAdapter
from warren_statements.banks.erste import ErsteAdapter
from warren_statements.extract import extract_pdf

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def doc():
    path = FIX / "mbh_synthetic.pdf"
    if not path.exists():
        path.parent.mkdir(exist_ok=True)
        synth.build(path)
    return extract_pdf(path)


@pytest.fixture(scope="module")
def parsed(doc):
    return MbhAdapter().parse(doc)


def test_multi_page(doc):
    assert len(doc.pages) >= 2


def test_row_count_and_values(parsed):
    _, rows = parsed
    exp = common.HUF_TRANSACTIONS
    assert len(rows) == len(exp)
    for r, e in zip(rows, exp):
        assert r.booking_date == e.day
        assert r.amount == e.amount
        assert r.currency == "HUF"
        assert r.kind == e.kind
        assert r.value_date is not None


def test_rows_across_page_break_intact(doc, parsed):
    _, rows = parsed
    # the last transaction of page 1 and the first of page 2 are both complete
    first_p2 = next(p for p in doc.pages[1].lines if p[:2] == "20")
    assert rows[-1].booking_date.isoformat().replace("-", ".") [:7] in first_p2.replace("-", ".")
    by_day = {r.booking_date: r for r in rows}
    assert by_day[common.HUF_TRANSACTIONS[9].day].counterparty == "Szabó Anna Mária"
    assert by_day[common.HUF_TRANSACTIONS[10].day].amount == Decimal("-6780")
    assert "LIDL" in by_day[common.HUF_TRANSACTIONS[10].day].description


def test_person_counterparties_and_description(parsed):
    _, rows = parsed
    people = {r.counterparty for r in rows if r.counterparty}
    assert {"Nagy Gábor", "Szabó Anna Mária"} <= people
    person_row = next(r for r in rows if r.counterparty == "Nagy Gábor")
    assert common.PERSON_ACCOUNT in person_row.description
    assert " | " in person_row.description
    card = next(r for r in rows if r.kind == "card")
    assert common.CARD_MASKED in card.description


def test_balance_lines_are_not_rows(parsed):
    _, rows = parsed
    assert not any("egyenleg" in r.description.lower() or "forgalom" in r.description.lower() for r in rows)
    assert sum(r.amount for r in rows) == sum(t.amount for t in common.HUF_TRANSACTIONS)


def test_context_pii(parsed):
    ctx, _ = parsed
    assert ctx.bank == "mbh"
    assert common.HOLDER_NAME in ctx.holder_names
    assert common.HOLDER_ADDRESS in ctx.addresses
    assert common.ACCOUNT_HU in ctx.account_numbers
    assert common.IBAN_HU in ctx.account_numbers
    assert common.PERSON_ACCOUNT in ctx.account_numbers
    secrets = " ".join(ctx.other_secrets)
    for s in (common.CARD_MASKED, common.CUSTOMER_ID, common.TAX_ID, common.EMAIL, common.PHONE):
        assert s in secrets


def test_matches_own_and_other(doc):
    other = extract_pdf(FIX / "erste_synthetic.pdf")
    own = MbhAdapter()
    assert own.matches(doc) >= 0.8
    assert own.matches(other) <= 0.1
    assert ErsteAdapter().matches(doc) <= 0.1


def test_debit_credit_columns_decide_sign(parsed):
    _, rows = parsed
    assert next(r for r in rows if r.counterparty == "Szabó Anna Mária").amount == Decimal("8000")
    assert next(r for r in rows if r.counterparty == "Nagy Gábor").amount == Decimal("-15000")
