"""Synthetic Wise statement (one page per currency balance).

Modelled on Wise "balance statements": "<CUR> statement" title, account holder block, then a table
Date | Description | Incoming | Outgoing | Balance with descriptions such as
"Card transaction of 12.50 EUR issued by ..." / "Sent money to <name>" / "Received money from <name>",
followed by a "Transaction: ..." reference line. Regenerate: ``python -m tests.synth.wise``.
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from .common import (
    EMAIL, FX_TRANSACTIONS, HOLDER_ADDRESS_EN, HOLDER_NAME_EN, IBAN_BE, OPENING_BALANCE_HUF, SynthTx,
)

OUT_PATH = Path(__file__).resolve().parents[1] / "fixtures" / "wise_synthetic.pdf"
OPENING = {"HUF": OPENING_BALANCE_HUF, "EUR": Decimal("500.00")}
X_DATE, X_DESC = 40, 125
R_IN, R_OUT, R_BAL = 405, 470, 545


def _money(v: Decimal) -> str:
    return f"{v:,.2f}"


def _date(d) -> str:
    return f"{d.day} {d:%B} {d.year}"


def _desc_lines(tx: SynthTx, ref: int) -> list[str]:
    if tx.kind == "card":
        return [
            f"Card transaction of {_money(abs(tx.amount))} {tx.currency} issued by {tx.printed}",
            f"Card ending in 1234 {HOLDER_NAME_EN}",
            f"Transaction: CARD-{ref:09d}",
        ]
    if tx.printed.startswith("To "):
        return [f"Sent money to {tx.printed[3:]}", f"Transaction: TRANSFER-{ref:09d}"]
    if tx.printed.startswith("From "):
        return [f"Received money from {tx.printed[5:]}", f"Transaction: TRANSFER-{ref:09d}"]
    return [tx.printed, f"Transaction: TRANSFER-{ref:09d}"]


def build(path: str | Path = OUT_PATH) -> list[SynthTx]:
    c = canvas.Canvas(str(path), pagesize=A4)
    _, h = A4
    ref = 51234000
    sections = ("HUF", "EUR")
    for page_no, cur in enumerate(sections, start=1):
        txs = sorted((t for t in FX_TRANSACTIONS if t.currency == cur), key=lambda t: t.day)
        y = h - 50
        c.setFont("Helvetica-Bold", 18)
        c.drawString(40, y, f"{cur} statement")
        c.setFont("Helvetica", 9)
        y -= 16
        c.drawString(40, y, "Nov 1, 2026 - Nov 30, 2026")
        y -= 14
        c.drawString(40, y, "Generated on: 1 December 2026")
        y -= 22
        for label, value in [
            ("Account holder", HOLDER_NAME_EN),
            ("Address", HOLDER_ADDRESS_EN),
            ("IBAN", IBAN_BE),
            ("BIC", "TRWIBEB1"),
            ("Email", EMAIL),
        ]:
            c.drawString(40, y, label)
            c.drawString(130, y, value)
            y -= 13
        y -= 18
        c.setFont("Helvetica-Bold", 8)
        c.drawString(X_DATE, y, "Date")
        c.drawString(X_DESC, y, "Description")
        c.drawRightString(R_IN, y, "Incoming")
        c.drawRightString(R_OUT, y, "Outgoing")
        c.drawRightString(R_BAL, y, "Balance")
        c.line(40, y - 4, 550, y - 4)
        y -= 16
        c.setFont("Helvetica", 8)
        balance = OPENING[cur]
        for tx in txs:
            ref += 7
            balance += tx.amount
            lines = _desc_lines(tx, ref)
            c.drawString(X_DATE, y, _date(tx.day))
            c.drawRightString(R_IN if tx.amount > 0 else R_OUT, y, _money(abs(tx.amount)))
            c.drawRightString(R_BAL, y, _money(balance))
            for i, ln in enumerate(lines):
                c.drawString(X_DESC, y - 10 * i, ln)
            y -= 10 * len(lines) + 6
        y -= 4
        c.drawString(X_DESC, y, "Closing balance")
        c.drawRightString(R_BAL, y, _money(balance))
        c.setFont("Helvetica", 7)
        c.drawString(40, 30, f"Wise Europe SA, Rue du Trone 100, 3rd floor, Brussels, 1050, Belgium. Page {page_no} of 2")
        c.showPage()
    c.save()
    return list(FX_TRANSACTIONS)


if __name__ == "__main__":
    build()
    print(f"wrote {OUT_PATH}")
