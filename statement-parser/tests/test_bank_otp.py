from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from tests.synth import common
from warren_statements.banks.kh import KhAdapter
from warren_statements.banks.otp import OtpAdapter
from warren_statements.extract import extract_pdf

FIX = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def parsed():
    doc = extract_pdf(FIX / "otp_synthetic.pdf")
    ctx, txs = OtpAdapter().parse(doc)
    return doc, ctx, txs


def test_row_count_and_balance_lines_skipped(parsed):
    _, _, txs = parsed
    assert len(txs) == len(common.HUF_TRANSACTIONS)
    assert not any("egyenleg" in t.description.lower() or "forgalom" in t.description.lower() for t in txs)
    assert Decimal("250000") not in [t.amount for t in txs]


def test_dates_amounts_kinds(parsed):
    _, _, txs = parsed
    for exp, got in zip(common.HUF_TRANSACTIONS, txs):
        assert got.booking_date == exp.day
        assert got.amount == exp.amount
        assert got.kind == exp.kind
        assert got.currency == "HUF"
    assert txs[0].booking_date == date(2026, 11, 2)


def test_row_split_across_page_break(parsed):
    doc, _, txs = parsed
    assert len(doc.pages) >= 2
    vacsora = [t for t in txs if t.amount == Decimal("8000")][0]
    assert "Vacsora" in vacsora.description  # közlemény line printed on page 2


def test_person_counterparty(parsed):
    _, _, txs = parsed
    by_amount = {t.amount: t for t in txs}
    assert by_amount[Decimal("-15000")].counterparty == "Nagy Gábor"
    assert by_amount[Decimal("8000")].counterparty == "Szabó Anna Mária"
    assert by_amount[Decimal("612500")].counterparty == "MINTA SZOFTVER KFT"


def test_context(parsed):
    _, ctx, _ = parsed
    assert common.HOLDER_NAME in ctx.holder_names
    assert common.HOLDER_ADDRESS in ctx.addresses
    assert common.ACCOUNT_HU in ctx.account_numbers
    assert common.IBAN_HU in ctx.account_numbers
    assert common.CARD_MASKED in ctx.other_secrets
    assert common.CUSTOMER_ID in ctx.other_secrets
    assert common.TAX_ID in ctx.other_secrets
    assert common.EMAIL in ctx.other_secrets


def test_matches():
    otp = extract_pdf(FIX / "otp_synthetic.pdf")
    kh = extract_pdf(FIX / "kh_synthetic.pdf")
    assert OtpAdapter().matches(otp) >= 0.8
    assert OtpAdapter().matches(kh) <= 0.2
    assert KhAdapter().matches(otp) <= 0.2
