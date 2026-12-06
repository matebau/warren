"""Bank adapter interface. One module per bank in this package."""

from __future__ import annotations

from typing import Protocol

from ..models import ExtractedDocument, RawTransaction, StatementContext


class BankAdapter(Protocol):
    bank_id: str  # short lowercase id, e.g. "otp"
    display_name: str  # e.g. "OTP Bank"

    def matches(self, doc: ExtractedDocument) -> float:
        """Confidence 0.0-1.0 that ``doc`` is this bank's statement.

        Use strong signals: bank legal name, BIC/SWIFT code, IBAN bank code,
        statement title. The generic fallback returns a low constant (0.05).
        """
        ...

    def parse(self, doc: ExtractedDocument) -> tuple[StatementContext, list[RawTransaction]]:
        """Return the header personal data (for redaction) and every transaction row.

        Must NOT return opening/closing balance lines or subtotal rows as transactions.
        ``RawTransaction.amount`` is signed (negative = money out).
        """
        ...
