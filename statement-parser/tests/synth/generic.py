"""Synthetic statement of a fictional Hungarian bank ("Példa Takarék") with a plain table.

Columns: Dátum | Leírás | Összeg | Egyenleg. Space-grouped HU amounts, signed. Used to exercise the
generic fallback adapter. Regenerate: ``python -m tests.synth.generic``.
"""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from .common import (
    ACCOUNT_HU, CUSTOMER_ID, HOLDER_ADDRESS, HOLDER_NAME, HUF_TRANSACTIONS, IBAN_HU,
    OPENING_BALANCE_HUF, PERSON_ACCOUNT, STATEMENT_PERIOD, TAX_ID, SynthTx,
)

OUT_PATH = Path(__file__).resolve().parents[1] / "fixtures" / "generic_synthetic.pdf"
X_DATE, X_DESC = 40, 105
R_AMT, R_BAL = 420, 540


def _hu(v: Decimal, sign: bool = False) -> str:
    s = f"{abs(v):,.0f}".replace(",", " ")
    if v < 0:
        return "-" + s
    return ("+" + s) if sign else s


def _printed(tx: SynthTx) -> list[str]:
    """Description lines as this bank prints them."""
    if tx.kind == "card":
        return [f"Kártyás vásárlás {tx.printed}"]
    if tx.kind == "direct_debit":
        return [f"Csoportos beszedés {tx.printed}"]
    if tx.kind == "transfer":
        prefix = "Beérkezo átutalás" if tx.amount > 0 else "Átutalás"
        lines = [f"{prefix}: {tx.printed}"]
        if tx.expected_merchant == "Private transfer":
            lines.append(f"Partner számla: {PERSON_ACCOUNT}")
        return lines
    return [tx.printed]


def _d(d) -> str:
    return f"{d.year}.{d.month:02d}.{d.day:02d}."


def build(path: str | Path = OUT_PATH) -> list[SynthTx]:
    c = canvas.Canvas(str(path), pagesize=A4)
    _, h = A4
    y = h - 50
    c.setFont("Helvetica-Bold", 16)
    c.drawString(40, y, "Példa Takarék Zrt.")
    c.setFont("Helvetica", 9)
    y -= 16
    c.drawString(40, y, "SZÁMLAKIVONAT")
    y -= 14
    c.drawString(40, y, f"Idoszak: {_d(STATEMENT_PERIOD[0])} - {_d(STATEMENT_PERIOD[1])}")
    y -= 20
    for line in [
        f"Számlatulajdonos: {HOLDER_NAME}",
        f"Cím: {HOLDER_ADDRESS}",
        f"Számlaszám: {ACCOUNT_HU}",
        f"IBAN: {IBAN_HU}",
        f"Ügyfélazonosító: {CUSTOMER_ID}",
        f"Adószám: {TAX_ID}",
        "Pénznem: HUF",
    ]:
        c.drawString(40, y, line)
        y -= 13
    y -= 18
    c.setFont("Helvetica-Bold", 8.5)
    c.drawString(X_DATE, y, "Dátum")
    c.drawString(X_DESC, y, "Leírás")
    c.drawRightString(R_AMT, y, "Összeg")
    c.drawRightString(R_BAL, y, "Egyenleg")
    c.line(40, y - 4, 550, y - 4)
    y -= 16
    c.setFont("Helvetica", 8.5)

    balance = OPENING_BALANCE_HUF
    c.drawString(X_DATE, y, _d(STATEMENT_PERIOD[0]))
    c.drawString(X_DESC, y, "Nyitó egyenleg")
    c.drawRightString(R_BAL, y, _hu(balance))
    y -= 16
    for tx in sorted(HUF_TRANSACTIONS, key=lambda t: t.day):
        balance += tx.amount
        lines = _printed(tx)
        c.drawString(X_DATE, y, _d(tx.day))
        c.drawRightString(R_AMT, y, _hu(tx.amount))
        c.drawRightString(R_BAL, y, _hu(balance))
        for i, ln in enumerate(lines):
            c.drawString(X_DESC, y - 11 * i, ln)
        y -= 11 * len(lines) + 5
    c.drawString(X_DATE, y, _d(STATEMENT_PERIOD[1]))
    c.drawString(X_DESC, y, "Záró egyenleg")
    c.drawRightString(R_BAL, y, _hu(balance))
    y -= 16
    c.drawString(X_DESC, y, "Összesen")
    c.drawRightString(R_AMT, y, _hu(sum((t.amount for t in HUF_TRANSACTIONS), Decimal(0))))
    c.setFont("Helvetica", 7)
    c.drawString(40, 30, "Példa Takarék Zrt. | 1054 Budapest, Fiktív tér 1. | Oldal 1/1")
    c.save()
    return [replace(t) for t in HUF_TRANSACTIONS]


if __name__ == "__main__":
    build()
    print(f"wrote {OUT_PATH}")
