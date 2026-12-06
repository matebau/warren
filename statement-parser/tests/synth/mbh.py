"""Synthetic MBH Bank Nyrt. statement: separate Terheles / Jovairas columns plus running balance.

Plausible reconstruction (no public sample found). Dates as ``2026-11-02``, debit and
credit amounts are printed unsigned in their own columns, ``Egyenleg`` after each row.
"""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from .common import (
    ACCOUNT_HU, CARD_MASKED, CUSTOMER_ID, EMAIL, HOLDER_ADDRESS, HOLDER_NAME, HUF_TRANSACTIONS,
    IBAN_HU, OPENING_BALANCE_HUF, PERSON_ACCOUNT, PERSON_COUNTERPARTIES, PHONE, STATEMENT_PERIOD,
    TAX_ID, SynthTx,
)

W, H = A4
X_BOOK, X_VALUE, X_DESC = 36, 92, 148
R_DEBIT, R_CREDIT, R_BAL = 425, 490, 559
BOTTOM = 80
COMPANY_ACCOUNT = "10918001-00000012-34567890"


def hu(v: Decimal) -> str:
    return f"{abs(int(v)):,}".replace(",", " ")


def tx_lines(i: int, tx: SynthTx) -> list[str]:
    person = tx.printed in PERSON_COUNTERPARTIES
    auth = f"{731500 + i * 211}"
    card = f"Kártya: {CARD_MASKED}  Jóv.kód: {auth}"
    if tx.kind == "card":
        return ["Bankkártyás vásárlás", f"Kereskedo: {tx.printed}", card]
    if tx.kind == "cash":
        return ["Készpénzfelvétel bankautomatából", f"Helyszín: {tx.printed}", card]
    if tx.kind == "transfer":
        head = "Azonnali átutalás" if person else "Forint átutalás"
        head += " jóváírás" if tx.amount > 0 else " terhelés"
        acc = PERSON_ACCOUNT if person else COMPANY_ACCOUNT
        msg = "Közlemény: visszaadom" if person else "Közlemény: FIZ-2026-10 szamla"
        return [head, f"Partner neve: {tx.printed}", f"Partner számlaszáma: {acc}", msg]
    if tx.kind == "direct_debit":
        return ["Csoportos beszedési megbízás", f"Jogosult neve: {tx.printed}", "Közlemény: Telekom szamla 2026/10"]
    if tx.kind == "fee":
        return ["Számlavezetési díj", tx.printed]
    return ["Kamatjóváírás", tx.printed]


def build(path) -> list[SynthTx]:
    txs = list(HUF_TRANSACTIONS)
    closing = OPENING_BALANCE_HUF + sum(t.amount for t in txs)
    debits = sum(-t.amount for t in txs if t.amount < 0)
    credits = sum(t.amount for t in txs if t.amount > 0)
    start, end = STATEMENT_PERIOD
    total_pages = 2
    c = canvas.Canvas(str(Path(path)), pagesize=A4)
    state = {"page": 1}

    def footer():
        c.setFont("Helvetica", 6.5)
        c.line(36, 52, W - 36, 52)
        c.drawString(36, 42, "MBH Bank Nyrt. | 1056 Budapest, Váci utca 38. | Cg. 01-10-042103 | BIC: MKKBHUHB")
        c.drawRightString(W - 36, 42, f"{state['page']}. oldal / {total_pages}")

    def table_header(y):
        c.setFont("Helvetica-Bold", 7.5)
        c.drawString(X_BOOK, y, "Könyvelés")
        c.drawString(X_VALUE, y, "Értéknap")
        c.drawString(X_DESC, y, "Megnevezés / közlemény")
        c.drawRightString(R_DEBIT, y, "Terhelés")
        c.drawRightString(R_CREDIT, y, "Jóváírás")
        c.drawRightString(R_BAL, y, "Egyenleg")
        c.line(36, y - 4, W - 36, y - 4)
        return y - 17

    def text(y, book, value, desc, bold=False):
        c.setFont("Helvetica-Bold" if bold else "Helvetica", 7.5)
        if book:
            c.drawString(X_BOOK, y, book)
        if value:
            c.drawString(X_VALUE, y, value)
        c.drawString(X_DESC, y, desc)

    c.setFont("Helvetica-Bold", 18)
    c.drawString(36, H - 55, "MBH Bank")
    c.setFont("Helvetica", 8.5)
    c.drawString(36, H - 70, "MBH Bank Nyrt. (jogelodok: MKB Bank, Budapest Bank, Takarékbank)")
    c.setFont("Helvetica-Bold", 13)
    c.drawString(36, H - 98, "Számlakivonat")
    c.setFont("Helvetica", 8.5)
    y = H - 118
    for ln in [
        f"Számla tulajdonosa: {HOLDER_NAME}",
        f"Postacím: {HOLDER_ADDRESS}",
        f"Pénzforgalmi számlaszám: {ACCOUNT_HU}",
        f"IBAN: {IBAN_HU}",
        "SWIFT/BIC: MKKBHUHB",
        f"Ügyfélszám: {CUSTOMER_ID}",
        f"Adóazonosító: {TAX_ID}",
        f"E-mail: {EMAIL}   Mobil: {PHONE}",
        f"Kártya: {CARD_MASKED}",
        "Számla megnevezése: MBH Folyószámla - HUF",
        f"Kivonat idoszaka: {start.isoformat()} - {end.isoformat()}",
    ]:
        c.drawString(36, y, ln)
        y -= 12
    y -= 8
    c.setFont("Helvetica-Bold", 8.5)
    c.drawString(36, y, f"Nyitó egyenleg: {hu(OPENING_BALANCE_HUF)} HUF")
    c.drawString(230, y, f"Záró egyenleg: {hu(closing)} HUF")
    y -= 12
    c.setFont("Helvetica", 8.5)
    c.drawString(36, y, f"Terhelések összesen: {hu(debits)} HUF   Jóváírások összesen: {hu(credits)} HUF")
    y -= 28

    y = table_header(y)
    text(y, start.isoformat(), "", "Nyitó egyenleg", bold=True)
    c.drawRightString(R_BAL, y, hu(OPENING_BALANCE_HUF))
    y -= 15

    bal = OPENING_BALANCE_HUF
    for i, tx in enumerate(txs):
        lines = tx_lines(i, tx)
        if y - (len(lines) * 10 + 8) < BOTTOM:
            footer()
            c.showPage()
            state["page"] += 1
            c.setFont("Helvetica", 7.5)
            c.drawString(36, H - 40, f"MBH Bank Nyrt. | {HOLDER_NAME} | {ACCOUNT_HU} | Kivonat: 2026/11")
            y = table_header(H - 70)
        bal += tx.amount
        vday = tx.day - timedelta(days=1) if tx.kind == "card" else tx.day
        text(y, tx.day.isoformat(), vday.isoformat(), lines[0])
        c.setFont("Helvetica", 7.5)
        c.drawRightString(R_DEBIT if tx.amount < 0 else R_CREDIT, y, hu(tx.amount))
        c.drawRightString(R_BAL, y, hu(bal))
        for extra in lines[1:]:
            y -= 10
            text(y, "", "", extra)
        y -= 18

    text(y, end.isoformat(), "", "Forgalom összesen", bold=True)
    c.setFont("Helvetica-Bold", 7.5)
    c.drawRightString(R_DEBIT, y, hu(debits))
    c.drawRightString(R_CREDIT, y, hu(credits))
    y -= 12
    text(y, end.isoformat(), "", "Záró egyenleg", bold=True)
    c.drawRightString(R_BAL, y, hu(closing))
    footer()
    c.save()
    return txs


if __name__ == "__main__":
    out = Path(__file__).resolve().parent.parent / "fixtures" / "mbh_synthetic.pdf"
    out.parent.mkdir(parents=True, exist_ok=True)
    build(out)
    print(out)
