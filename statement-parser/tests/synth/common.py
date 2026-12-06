"""Fake personal data and transactions shared by every synthetic statement generator.

Everything here is invented. Tests assert that NONE of ``FAKE_PII`` (or its
digits-only form) ever appears in the parser's output.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

HOLDER_NAME = "Kovácsné Példa Erzsébet"
HOLDER_NAME_EN = "Erzsebet Pelda Kovacsne"  # how neobanks print it (no accents, given name first)
HOLDER_ADDRESS = "1111 Budapest, Kitalált utca 12. 3/4."
HOLDER_ADDRESS_EN = "Kitalalt utca 12, 1111 Budapest, Hungary"
ACCOUNT_HU = "11773016-01234567-00000000"  # 8-8-8 Hungarian account number (fake)
IBAN_HU = "HU42 1177 3016 0123 4567 0000 0000"
IBAN_LT = "LT12 3250 0123 4567 8901"  # Revolut-style
IBAN_BE = "BE71 9670 1234 5678"  # Wise-style
CARD_MASKED = "4567 89** **** 1234"
CUSTOMER_ID = "98765432"
TAX_ID = "8412345678"
EMAIL = "pelda.erzsebet@example.com"
PHONE = "+36 30 123 4567"

# Private persons that appear as transfer counterparties. Must become "Private transfer".
PERSON_COUNTERPARTIES = ["Nagy Gábor", "Szabó Anna Mária", "Tóth Bence"]
PERSON_ACCOUNT = "10400000-87654321-00000000"  # a person's account number in a transfer row

FAKE_PII = [
    HOLDER_NAME, HOLDER_NAME_EN, HOLDER_ADDRESS, HOLDER_ADDRESS_EN,
    ACCOUNT_HU, IBAN_HU, IBAN_LT, IBAN_BE, CARD_MASKED, CUSTOMER_ID, TAX_ID, EMAIL, PHONE,
    PERSON_ACCOUNT, *PERSON_COUNTERPARTIES,
    # pieces that must not leak on their own either
    "Kovácsné", "Kitalált", "Kitalalt", "Erzsébet", "Erzsebet", "01234567", "87654321", "Gábor", "Bence",
]


@dataclass(frozen=True)
class SynthTx:
    """A transaction to print on a synthetic statement, plus what the parser must output."""

    day: date
    amount: Decimal  # signed, statement currency
    kind: str  # card / transfer / direct_debit / cash / fee / interest
    printed: str  # merchant or counterparty as the bank prints it
    expected_merchant: str  # what the redacted output must contain (case-insensitive substring)
    currency: str = "HUF"


# A month of typical Hungarian spending. Generators may adapt the printed text to the
# bank's style but must keep day, amount, kind and expected_merchant.
HUF_TRANSACTIONS = [
    SynthTx(date(2026, 11, 2), Decimal("-4590"), "card", "SPAR MAGYARORSZAG KFT BUDAPEST", "SPAR"),
    SynthTx(date(2026, 11, 3), Decimal("-12990"), "card", "TESCO GLOBAL ARUHAZAK ZRT", "TESCO"),
    SynthTx(date(2026, 11, 4), Decimal("-3450"), "card", "WOLT HUNGARY KFT", "WOLT"),
    SynthTx(date(2026, 11, 5), Decimal("612500"), "transfer", "MINTA SZOFTVER KFT", "MINTA SZOFTVER"),
    SynthTx(date(2026, 11, 6), Decimal("-15000"), "transfer", "Nagy Gábor", "Private transfer"),
    SynthTx(date(2026, 11, 8), Decimal("-21340"), "card", "MOL NYRT 1234 TOLTOALLOMAS", "MOL"),
    SynthTx(date(2026, 11, 10), Decimal("-8990"), "direct_debit", "MAGYAR TELEKOM NYRT", "TELEKOM"),
    SynthTx(date(2026, 11, 12), Decimal("-2490"), "card", "NETFLIX.COM AMSTERDAM", "NETFLIX"),
    SynthTx(date(2026, 11, 14), Decimal("-20000"), "cash", "ATM KESZPENZFELVET OTP ATM", "ATM"),
    SynthTx(date(2026, 11, 17), Decimal("8000"), "transfer", "Szabó Anna Mária", "Private transfer"),
    SynthTx(date(2026, 11, 20), Decimal("-6780"), "card", "LIDL MAGYARORSZAG BT", "LIDL"),
    SynthTx(date(2026, 11, 24), Decimal("-9500"), "card", "BKK AUTOMATA BUDAPEST", "BKK"),
    SynthTx(date(2026, 11, 28), Decimal("-1200"), "fee", "SZAMLAVEZETESI DIJ", "DIJ"),
    SynthTx(date(2026, 11, 30), Decimal("35"), "interest", "KAMATJOVAIRAS", "KAMAT"),
]

# Neobank (Revolut / Wise) month: mixed currencies, English descriptions.
FX_TRANSACTIONS = [
    SynthTx(date(2026, 11, 2), Decimal("-4590"), "card", "Spar", "Spar", "HUF"),
    SynthTx(date(2026, 11, 3), Decimal("-12.50"), "card", "Uber *Trip", "Uber", "EUR"),
    SynthTx(date(2026, 11, 4), Decimal("-3450"), "card", "Wolt", "Wolt", "HUF"),
    SynthTx(date(2026, 11, 5), Decimal("150000"), "transfer", "Top-Up by *1234", "Top-Up", "HUF"),
    SynthTx(date(2026, 11, 6), Decimal("-15000"), "transfer", "To Nagy Gábor", "Private transfer", "HUF"),
    SynthTx(date(2026, 11, 9), Decimal("-9.99"), "card", "Spotify", "Spotify", "EUR"),
    SynthTx(date(2026, 11, 12), Decimal("-2490"), "card", "Netflix.com", "Netflix", "HUF"),
    SynthTx(date(2026, 11, 17), Decimal("8000"), "transfer", "From Tóth Bence", "Private transfer", "HUF"),
    SynthTx(date(2026, 11, 20), Decimal("-6780"), "card", "Lidl", "Lidl", "HUF"),
    SynthTx(date(2026, 11, 25), Decimal("-24.90"), "card", "Amazon.de", "Amazon", "EUR"),
]

OPENING_BALANCE_HUF = Decimal("250000")
STATEMENT_PERIOD = (date(2026, 11, 1), date(2026, 11, 30))
