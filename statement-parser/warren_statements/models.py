"""Data contracts for the statement parser.

Two layers, on purpose:

* ``RawTransaction`` and ``StatementContext`` are INTERNAL. They hold text exactly as
  printed on the statement, including personal data (holder name, account numbers,
  counterparty names). They never leave ``pipeline.parse_statement``.
* ``Transaction`` is the PUBLIC, redacted row. It has a fixed allowlist of fields:
  date, amount, currency, direction, merchant ("where") and kind. Nothing else.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

Direction = Literal["in", "out"]
# "internal" = money moved between the user's own accounts/pockets/currencies (savings,
# pockets, FX exchange, top-up from own card). Not spending; Warren may filter it out.
TxKind = Literal["card", "transfer", "direct_debit", "cash", "fee", "interest", "internal", "other"]

# Merchant placeholders used by redaction when the counterparty is a private person
# or nothing safe is left of the description.
PRIVATE_TRANSFER = "Private transfer"
UNKNOWN_MERCHANT = "Unknown"


@dataclass(frozen=True)
class Word:
    """One word on a PDF page with its position (pdfplumber coordinates, points)."""

    text: str
    x0: float
    x1: float
    top: float
    bottom: float


@dataclass
class ExtractedPage:
    number: int  # 1-based
    width: float
    height: float
    lines: list[str] = field(default_factory=list)  # visual lines, top to bottom
    words: list[Word] = field(default_factory=list)


@dataclass
class ExtractedDocument:
    """Text of a PDF, as produced by ``extract.extract_pdf``."""

    pages: list[ExtractedPage]

    @property
    def full_text(self) -> str:
        return "\n".join(line for p in self.pages for line in p.lines)

    @property
    def lines(self) -> list[str]:
        return [line for p in self.pages for line in p.lines]


@dataclass
class StatementContext:
    """Personal data harvested from the statement header. Used ONLY to redact.

    Adapters should fill in everything they can find. The redactor removes every
    string listed here from merchant text, and the leak guard refuses to output a
    row that still contains one.
    """

    bank: str  # adapter id, e.g. "otp"
    holder_names: list[str] = field(default_factory=list)
    account_numbers: list[str] = field(default_factory=list)  # HU 8-8(-8) and IBANs
    addresses: list[str] = field(default_factory=list)
    other_secrets: list[str] = field(default_factory=list)  # card no., customer id, email, phone, tax id
    default_currency: str = "HUF"


@dataclass(frozen=True)
class RawTransaction:
    """One statement row as printed (may contain personal data)."""

    booking_date: date
    amount: Decimal  # signed: negative = money out, positive = money in
    currency: str  # ISO 4217, e.g. "HUF", "EUR"
    description: str  # all description lines of the row joined with " | "
    counterparty: str | None = None  # partner name as printed, if the layout has one
    kind: TxKind = "other"
    value_date: date | None = None


@dataclass(frozen=True)
class Transaction:
    """Redacted, public spending row. The only thing the parser returns."""

    date: date
    amount: Decimal  # always positive; see ``direction``
    currency: str
    direction: Direction
    merchant: str  # where the money went / came from; never a person's name
    kind: TxKind

    @property
    def id(self) -> str:
        """Stable id for de-duplication across re-imports (contains no personal data)."""
        key = f"{self.date.isoformat()}|{self.amount}|{self.currency}|{self.direction}|{self.merchant}|{self.kind}"
        return hashlib.sha256(key.encode()).hexdigest()[:16]

    @property
    def signed_amount(self) -> Decimal:
        return self.amount if self.direction == "in" else -self.amount

    def to_dict(self) -> dict:
        return {
            "date": self.date.isoformat(),
            "amount": str(self.amount),
            "currency": self.currency,
            "direction": self.direction,
            "merchant": self.merchant,
            "kind": self.kind,
        }

    def to_spending_entry(self) -> dict:
        """Dict shaped like ``Attila/shared/models.py::SpendingEntry`` (HUF rows only)."""
        return {
            "id": self.id,
            "timestamp": datetime.combine(self.date, datetime.min.time()),
            "merchant": self.merchant,
            "category": self.kind,
            "amount_huf": int(self.amount.to_integral_value()) if self.currency == "HUF" else None,
            "source": "bank_statement",
            "notes": "",
        }
