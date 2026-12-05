"""Tests for the privacy core: ``redact_transactions`` and ``assert_no_leaks``.

All names and numbers are invented (see ``tests/synth/common.py``).
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date
from decimal import Decimal

import pytest

from tests.synth import common as c
from warren_statements.models import (
    PRIVATE_TRANSFER,
    UNKNOWN_MERCHANT,
    RawTransaction,
    StatementContext,
    Transaction,
)
from warren_statements.redact import OWN_TRANSFER, LeakError, assert_no_leaks, redact_transactions

DAY = date(2026, 11, 2)


def make_ctx() -> StatementContext:
    return StatementContext(
        bank="test",
        holder_names=[c.HOLDER_NAME, c.HOLDER_NAME_EN],
        account_numbers=[c.ACCOUNT_HU, c.IBAN_HU, c.IBAN_LT, c.IBAN_BE],
        addresses=[c.HOLDER_ADDRESS, c.HOLDER_ADDRESS_EN],
        other_secrets=[c.CARD_MASKED, c.CUSTOMER_ID, c.TAX_ID, c.EMAIL, c.PHONE],
    )


def raw(description: str, amount: str = "-1000", kind: str = "card", counterparty=None, currency="HUF"):
    return RawTransaction(
        booking_date=DAY,
        amount=Decimal(amount),
        currency=currency,
        description=description,
        counterparty=counterparty,
        kind=kind,
    )


def merchant(description: str, kind: str = "card", counterparty=None, ctx=None) -> str:
    [tx] = redact_transactions(ctx or make_ctx(), [raw(description, kind=kind, counterparty=counterparty)])
    return tx.merchant


# ---------------------------------------------------------------------------------------
# Row shape: direction, amount, zero rows
# ---------------------------------------------------------------------------------------


def test_direction_amount_and_fields():
    ctx = make_ctx()
    rows = [
        raw("SPAR MAGYARORSZAG KFT", "-4590.50"),
        raw("MINTA SZOFTVER KFT", "612500", kind="transfer"),
        raw("Spotify", "-9.99", currency="EUR"),
    ]
    out = redact_transactions(ctx, rows)
    assert [t.direction for t in out] == ["out", "in", "out"]
    assert [t.amount for t in out] == [Decimal("4590.50"), Decimal("612500"), Decimal("9.99")]
    assert all(t.amount > 0 for t in out)
    assert [t.currency for t in out] == ["HUF", "HUF", "EUR"]
    assert [t.kind for t in out] == ["card", "transfer", "card"]
    assert all(t.date == DAY for t in out)
    assert all(isinstance(t, Transaction) for t in out)


def test_zero_amount_rows_are_skipped():
    out = redact_transactions(make_ctx(), [raw("SPAR", "0"), raw("TESCO", "-1")])
    assert [t.merchant for t in out] == ["TESCO"]


# ---------------------------------------------------------------------------------------
# Card merchants keep the brand
# ---------------------------------------------------------------------------------------

CARD_DESCRIPTIONS = {
    # OTP style
    "SPAR": f"Vásárlás kártyával | SPAR MAGYARORSZAG KFT BUDAPEST | Kártya: {c.CARD_MASKED} Eng.: 731500",
    # K&H style
    "TESCO": f"Kártyavásárlás | TESCO GLOBAL ARUHAZAK ZRT | Kártyaszám: {c.CARD_MASKED} | Engedélyszám: 731711",
    # MBH style
    "WOLT": f"Bankkártyás vásárlás | Kereskedo: WOLT HUNGARY KFT | Kártya: {c.CARD_MASKED}  Jóv.kód: 731922",
    "MOL": "POS vásárlás | MOL NYRT 1234 TOLTOALLOMAS | 2026.11.08 14:22 | -21 340 HUF",
    # Wise style
    "NETFLIX": f"Card transaction of 2,490.00 HUF issued by NETFLIX.COM AMSTERDAM | Card ending in 1234 {c.HOLDER_NAME_EN} | Transaction: CARD-000000123",
    "LIDL": f"Kártyás vásárlás LIDL MAGYARORSZAG BT {c.CARD_MASKED} 2026-11-20",
    "BKK": f"Card payment BKK AUTOMATA BUDAPEST ****1234 Ref: 99887766",
}


@pytest.mark.parametrize("brand", sorted(CARD_DESCRIPTIONS))
def test_card_merchant_keeps_brand(brand):
    m = merchant(CARD_DESCRIPTIONS[brand])
    assert brand in m.upper()
    assert m not in (PRIVATE_TRANSFER, UNKNOWN_MERCHANT)
    assert not re.search(r"\d{4}", m), m  # no card/auth/date digits left


@pytest.mark.parametrize("tx", c.HUF_TRANSACTIONS + c.FX_TRANSACTIONS, ids=lambda t: t.printed)
def test_synthetic_printed_names_give_expected_merchant(tx):
    m = merchant(tx.printed, kind=tx.kind)
    assert tx.expected_merchant.casefold() in m.casefold(), m


def test_card_row_prefers_first_segment():
    desc = "Coop | To: Példabolt Kft. 9. Abc, Mintaváros | Card: 512345******9876"
    assert merchant(desc) == "Coop"


def test_card_row_with_counterparty_uses_counterparty():
    assert merchant("Coop | Card: 512345******9876", counterparty="ALDI MAGYARORSZAG") == "ALDI MAGYARORSZAG"


# ---------------------------------------------------------------------------------------
# Transfers: private persons vs companies
# ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "printed",
    [
        "Nagy Gábor",
        "Szabó Anna Mária",
        "Tóth Bence",
        "NAGY GABOR",
        "To Nagy Gábor",
        "From Tóth Bence",
        "To Gabor Nagy",
        "Transfer from ANNA MARIA KISS",
        "Transfer to ANNA MARIA KISS",
        "Sent money to Bence Toth",
        "Received money from Szabó Anna Mária",
        "Kovács Jánosné",
        "dr. Varga-Kiss Péter",
        "Kertész Ottokár",  # neither name in the lists: Title Case fallback for transfers
    ],
)
def test_person_transfer_becomes_private(printed):
    assert merchant(printed, kind="transfer") == PRIVATE_TRANSFER


def test_person_counterparty_column():
    assert merchant("Átutalás", kind="transfer", counterparty="Nagy Gábor") == PRIVATE_TRANSFER


@pytest.mark.parametrize(
    "description",
    [
        f"Azonnali átutalás terhelés | Partner neve: Nagy Gábor | Partner számlaszáma: {c.PERSON_ACCOUNT} | Közlemény: visszaadom",
        f"Átutalás | Partner: Szabó Anna Mária | Számlaszám: {c.PERSON_ACCOUNT} | Közlemény: Vacsora",
        "To: Gabor Nagy, 104001234567890123451003",
        "Transfer to ANNA MARIA KISS | Reference: From Anna Maria K",
        "Transfer from ANNA MARIA KISS | Reference: Sent from Revolut",
        "Sent money to Nagy Gábor | Transaction: TRANSFER-000000004",
    ],
)
def test_stuffed_person_transfer_descriptions(description):
    assert merchant(description, kind="transfer") == PRIVATE_TRANSFER


@pytest.mark.parametrize(
    ("description", "kind", "expected"),
    [
        ("MINTA SZOFTVER KFT", "transfer", "MINTA SZOFTVER KFT"),
        (
            "Forint átutalás jóváírás | Partner neve: MINTA SZOFTVER KFT | Partner számlaszáma: "
            "10400000-11112222-00000000 | Közlemény: FIZ-2026-10 szamla",
            "transfer",
            "MINTA SZOFTVER KFT",
        ),
        ("Transfer from MINTA SZOFTVER KFT", "transfer", "MINTA SZOFTVER KFT"),
        ("Csoportos beszedési megbízás | Jogosult neve: MAGYAR TELEKOM NYRT | Közlemény: Telekom szamla 2026/10",
         "direct_debit", "MAGYAR TELEKOM NYRT"),
        ("Kovács Gábor Alapítvány", "transfer", "Kovács Gábor Alapítvány"),
        ("SZENT ISTVAN EGYETEM", "transfer", "SZENT ISTVAN EGYETEM"),
    ],
)
def test_company_transfer_is_kept(description, kind, expected):
    assert merchant(description, kind=kind) == expected


def test_reference_free_text_is_dropped():
    m = merchant("Payment from MINTA SZOFTVER KFT | Reference: for Kiss Lili birthday", kind="transfer")
    assert m == "MINTA SZOFTVER KFT"
    m = merchant("MINTA SZOFTVER KFT | Közlemény: | Kiss Lili ajándék", kind="transfer")
    assert m == "MINTA SZOFTVER KFT"


# ---------------------------------------------------------------------------------------
# Own-account and internal moves
# ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("description", "counterparty"),
    [
        ("Átutalás", c.HOLDER_NAME),
        ("Átutalás", c.HOLDER_NAME_EN),
        (f"To {c.HOLDER_NAME_EN.upper()}", None),
        (f"Átvezetés | Kedvezményezett: {c.HOLDER_NAME} | {c.ACCOUNT_HU}", None),
    ],
)
def test_own_transfer(description, counterparty):
    assert merchant(description, kind="transfer", counterparty=counterparty) == OWN_TRANSFER


@pytest.mark.parametrize(
    ("description", "expected"),
    [
        ("To Savings Account", "Savings Account"),
        ("Exchange to EUR", "Exchange to EUR"),
        ("Top-up by *9876", "Top-up"),
        ("To Pocket", "Pocket"),
        (f"To {c.HOLDER_NAME_EN}", OWN_TRANSFER),
    ],
)
def test_internal_moves_keep_short_label(description, expected):
    assert merchant(description, kind="internal") == expected


def test_internal_never_uses_person_rule():
    # A pocket named like a person stays a label for internal moves.
    assert merchant("To Anna Pocket", kind="internal") != PRIVATE_TRANSFER


# ---------------------------------------------------------------------------------------
# Stuffed descriptions get cleaned
# ---------------------------------------------------------------------------------------


def test_description_stuffed_with_pii_is_cleaned():
    desc = (
        f"Kártyás vásárlás | SPAR MAGYARORSZAG KFT {c.IBAN_HU} {c.ACCOUNT_HU} | "
        f"{c.CARD_MASKED} AUTH 123456 | 2026.11.02 12:34:56 | {c.HOLDER_NAME} | "
        f"{c.HOLDER_ADDRESS} | {c.EMAIL} {c.PHONE} | Tranzakció azonosító: TRX20261102998877 | "
        f"Ügyfélazonosító: {c.CUSTOMER_ID} | Adószám: {c.TAX_ID} | -4 590,00 Ft"
    )
    assert merchant(desc) == "SPAR MAGYARORSZAG KFT"


@pytest.mark.parametrize(
    "noise",
    [c.IBAN_HU, c.IBAN_LT, c.IBAN_BE, c.ACCOUNT_HU, "11773016 01234567", "117730160123456700000000",
     c.CARD_MASKED, "512345******9876", "****1234", "*1234", c.EMAIL, c.PHONE, "06-30-123-4567",
     "+36301234567", "2026.11.02.", "02.11.2026", "12:34", "Nov 2, 2026", "2 November 2026",
     "AUTH 998877", "Ref: 20261102ABC123456", c.HOLDER_NAME, c.HOLDER_NAME_EN,
     "KOVACSNE PELDA ERZSEBET", "Példa Erzsébet", c.HOLDER_ADDRESS, "Kitalált u. 12."],
)
def test_single_noise_items_are_removed(noise):
    assert merchant(f"WOLT HUNGARY KFT {noise}") == "WOLT HUNGARY KFT"


def test_nothing_left_gives_unknown():
    assert merchant(f"Vásárlás | {c.CARD_MASKED} | 2026.11.02 | {c.HOLDER_NAME}") == UNKNOWN_MERCHANT
    assert merchant("   ") == UNKNOWN_MERCHANT


def test_merchant_is_capped():
    m = merchant("ALPHA BETA GAMMA DELTA " * 10)
    assert len(m) <= 60
    assert m.startswith("ALPHA BETA GAMMA DELTA ALPHA")


# ---------------------------------------------------------------------------------------
# Leak guard
# ---------------------------------------------------------------------------------------


def tx(merchant_text: str) -> Transaction:
    return Transaction(DAY, Decimal("1"), "HUF", "out", merchant_text, "card")


@pytest.mark.parametrize(
    "secret",
    [
        c.HOLDER_NAME, "Erzsebet", "kovácsné", c.ACCOUNT_HU, "11773016 01234567 00000000", c.IBAN_HU,
        "GB29NWBK60161331926819", "10400000-87654321", "4567 8912 3456 1234", c.CARD_MASKED,
        "someone@example.org", "+36 20 999 8877", "06 30 111 2233", "REF 1234567", "Kitalált",
        c.CUSTOMER_ID, c.TAX_ID,
    ],
)
def test_assert_no_leaks_raises_without_revealing_secret(secret):
    ctx = make_ctx()
    rows = [tx("SPAR"), tx(f"TESCO {secret}")]
    with pytest.raises(LeakError) as err:
        assert_no_leaks(ctx, rows)
    message = str(err.value)
    assert "row 1" in message
    assert secret not in message
    assert secret.casefold() not in message.casefold()
    digits = re.sub(r"\D", "", secret)
    if len(digits) >= 4:
        assert digits not in re.sub(r"\D", "", message)


def test_assert_no_leaks_passes_clean_rows():
    assert_no_leaks(make_ctx(), [tx("SPAR MAGYARORSZAG KFT"), tx(PRIVATE_TRANSFER), tx(UNKNOWN_MERCHANT),
                                 tx("NETFLIX.COM AMSTERDAM"), tx("MOL NYRT TOLTOALLOMAS")])


# ---------------------------------------------------------------------------------------
# End to end: no FAKE_PII item ever reaches a merchant
# ---------------------------------------------------------------------------------------


def _fold(s: str) -> str:
    d = unicodedata.normalize("NFKD", s)
    return "".join(ch for ch in d if not unicodedata.combining(ch)).casefold()


def _stuffed_rows() -> list[RawTransaction]:
    """Every synthetic transaction, printed the ways the bank adapters print them."""
    rows: list[RawTransaction] = []
    person_names = set(c.PERSON_COUNTERPARTIES)
    for i, t in enumerate(c.HUF_TRANSACTIONS + c.FX_TRANSACTIONS):
        amt = str(t.amount)
        auth = f"{731500 + i * 211}"
        acct = c.PERSON_ACCOUNT if t.printed in person_names else "10400000-11112222-00000000"
        variants = [
            t.printed,
            f"{t.printed} | Kártya: {c.CARD_MASKED} Eng.: {auth} | {c.HOLDER_NAME}",
            f"Kártyás vásárlás {t.printed} {c.IBAN_HU} {c.CARD_MASKED} 2026.11.02 12:34 AUTH {auth}",
            f"Átutalás | Partner neve: {t.printed} | Partner számlaszáma: {acct} | Közlemény: {c.HOLDER_NAME_EN}",
            f"{t.printed} | {c.HOLDER_ADDRESS} | {c.EMAIL} | {c.PHONE} | Ügyfél: {c.CUSTOMER_ID} | Adószám: {c.TAX_ID}",
            f"{t.printed} | Card ending in 1234 {c.HOLDER_NAME_EN} | {c.HOLDER_ADDRESS_EN} | {c.IBAN_LT} {c.IBAN_BE}",
        ]
        for v in variants:
            rows.append(RawTransaction(t.day, t.amount, t.currency, v, None, t.kind))
        rows.append(RawTransaction(t.day, t.amount, t.currency, f"Átutalás {amt}", t.printed, t.kind))
    return rows


@pytest.fixture(scope="module")
def redacted_merchants() -> list[str]:
    ctx = make_ctx()
    txs = redact_transactions(ctx, _stuffed_rows())
    assert_no_leaks(ctx, txs)  # must not raise on normal input
    return [t.merchant for t in txs]


@pytest.mark.parametrize("pii", c.FAKE_PII)
def test_no_fake_pii_in_any_merchant(pii, redacted_merchants):
    needle = _fold(pii)
    digits = re.sub(r"\D", "", pii)
    for m in redacted_merchants:
        assert needle not in _fold(m), "PII found in a merchant"
        if len(digits) >= 6:
            assert digits not in re.sub(r"\D", "", m), "PII digits found in a merchant"


def test_stuffed_rows_keep_expected_merchants(redacted_merchants):
    expected = [t.expected_merchant for t in c.HUF_TRANSACTIONS + c.FX_TRANSACTIONS for _ in range(7)]
    misses = [
        (exp, m) for exp, m in zip(expected, redacted_merchants) if exp.casefold() not in m.casefold()
    ]
    assert not misses, misses
