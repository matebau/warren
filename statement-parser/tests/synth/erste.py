"""Synthetic Erste Bank Hungary current-account statement (single signed "Osszeg" column).

Layout is a plausible reconstruction (no public sample e-kivonat was found): header
block with "Label: value" lines, summary box, then a table
``Konyveles | Ertéknap | Tranzakcio / reszletek | Osszeg (HUF)`` where debits are
printed with a leading minus and credits with a plus, dates as ``2026.11.02.``.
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
X_BOOK, X_VALUE, X_DESC, X_AMT = 40, 100, 165, 555
BOTTOM = 80
COMPANY_ACCOUNT = "10918001-00000012-34567890"


def hu_amount(v: Decimal, sign: bool = True) -> str:
    n = f"{abs(int(v)):,}".replace(",", " ")
    if not sign:
        return n
    return ("-" if v < 0 else "+") + n


def d(day) -> str:
    return day.strftime("%Y.%m.%d.")


def tx_lines(i: int, tx: SynthTx) -> list[str]:
    """Description lines of a row; the first one is printed next to the dates."""
    person = tx.printed in PERSON_COUNTERPARTIES
    auth = f"{482100 + i * 137}"
    if tx.kind == "card":
        return ["Kártyás vásárlás", tx.printed, f"Kártya: {CARD_MASKED}  Eng.kód: {auth}"]
    if tx.kind == "cash":
        return ["Készpénzfelvétel ATM-en", tx.printed, f"Kártya: {CARD_MASKED}  Eng.kód: {auth}"]
    if tx.kind == "transfer":
        head = "Átutalás jóváírás" if tx.amount > 0 else "Átutalás terhelés"
        acc = PERSON_ACCOUNT if person else COMPANY_ACCOUNT
        msg = "Közlemény: köszönöm" if person else "Közlemény: 2026/10 szamla honorarium"
        return [head, tx.printed, f"Számla: {acc}", msg]
    if tx.kind == "direct_debit":
        return ["Csoportos beszedés", tx.printed, "Közlemény: Telekom szamla 2026/10"]
    if tx.kind == "fee":
        return ["Díj, költség", tx.printed]
    return ["Kamatjóváírás", tx.printed]


def build(path) -> list[SynthTx]:
    txs = list(HUF_TRANSACTIONS)
    closing = OPENING_BALANCE_HUF + sum(t.amount for t in txs)
    debits = sum(t.amount for t in txs if t.amount < 0)
    credits = sum(t.amount for t in txs if t.amount > 0)
    start, end = STATEMENT_PERIOD
    total_pages = 2
    c = canvas.Canvas(str(Path(path)), pagesize=A4)
    state = {"page": 1}

    def footer():
        c.setFont("Helvetica", 6.5)
        c.line(40, 52, W - 40, 52)
        c.drawString(40, 42, "Erste Bank Hungary Zrt. | 1138 Budapest, Népfürdo u. 24-26. | Cg. 01-10-041054 | BIC: GIBAHUHB")
        c.drawRightString(W - 40, 42, f"Oldal {state['page']}/{total_pages}")

    def table_header(y):
        c.setFont("Helvetica-Bold", 7.5)
        c.drawString(X_BOOK, y, "Könyvelés")
        c.drawString(X_VALUE, y, "Értéknap")
        c.drawString(X_DESC, y, "Tranzakció / részletek")
        c.drawRightString(X_AMT, y, "Összeg (HUF)")
        c.line(40, y - 4, W - 40, y - 4)
        return y - 17

    def line(y, book, value, text, amount=None, bold=False):
        c.setFont("Helvetica-Bold" if bold else "Helvetica", 7.5)
        if book:
            c.drawString(X_BOOK, y, book)
        if value:
            c.drawString(X_VALUE, y, value)
        c.drawString(X_DESC, y, text)
        if amount:
            c.drawRightString(X_AMT, y, amount)

    # ---- page 1 header
    c.setFont("Helvetica-Bold", 16)
    c.drawString(40, H - 55, "ERSTE")
    c.setFont("Helvetica", 9)
    c.drawString(40, H - 70, "Erste Bank Hungary Zrt.")
    c.setFont("Helvetica-Bold", 13)
    c.drawString(40, H - 100, "Számlakivonat")
    c.setFont("Helvetica", 8.5)
    y = H - 120
    for ln in [
        f"Számlatulajdonos: {HOLDER_NAME}",
        f"Értesítési cím: {HOLDER_ADDRESS}",
        f"Számlaszám: {ACCOUNT_HU}",
        f"IBAN: {IBAN_HU}",
        "BIC (SWIFT): GIBAHUHB",
        f"Ügyfélazonosító: {CUSTOMER_ID}",
        f"Adóazonosító jel: {TAX_ID}",
        f"E-mail: {EMAIL}   Telefon: {PHONE}",
        f"Bankkártya: {CARD_MASKED}",
        "Számlatípus: Erste Folyószámla (HUF)",
        f"Dátumtartomány: {d(start)} - {d(end)}   Kivonat sorszáma: 2026/11",
    ]:
        c.drawString(40, y, ln)
        y -= 12
    y -= 6
    c.rect(40, y - 52, W - 80, 58)
    c.setFont("Helvetica", 8.5)
    c.drawString(48, y - 8, "Nyitó egyenleg:")
    c.drawRightString(300, y - 8, f"{hu_amount(OPENING_BALANCE_HUF, False)} HUF")
    c.drawString(48, y - 22, "Terhelések összesen:")
    c.drawRightString(300, y - 22, f"{hu_amount(-debits, False)} HUF")
    c.drawString(48, y - 36, "Jóváírások összesen:")
    c.drawRightString(300, y - 36, f"{hu_amount(credits, False)} HUF")
    c.drawString(48, y - 50, "Záró egyenleg:")
    c.drawRightString(300, y - 50, f"{hu_amount(closing, False)} HUF")
    y -= 80

    y = table_header(y)
    line(y, d(start), "", "Nyitó egyenleg", hu_amount(OPENING_BALANCE_HUF, False), bold=True)
    y -= 15

    for i, tx in enumerate(txs):
        lines = tx_lines(i, tx)
        need = len(lines) * 10 + 8
        if y - need < BOTTOM:
            footer()
            c.showPage()
            state["page"] += 1
            c.setFont("Helvetica", 7.5)
            c.drawString(40, H - 40, f"Erste Bank Hungary Zrt. - Számlakivonat 2026/11 - {HOLDER_NAME} - {ACCOUNT_HU}")
            y = table_header(H - 70)
        value_day = tx.day - timedelta(days=1) if tx.kind == "card" else tx.day
        line(y, d(tx.day), d(value_day), lines[0], hu_amount(tx.amount))
        for extra in lines[1:]:
            y -= 10
            line(y, "", "", extra)
        y -= 18

    line(y, d(end), "", "Forgalom összesen", f"{hu_amount(debits)} / {hu_amount(credits)}", bold=True)
    y -= 12
    line(y, d(end), "", "Záró egyenleg", hu_amount(closing, False), bold=True)
    footer()
    c.save()
    return txs


if __name__ == "__main__":
    out = Path(__file__).resolve().parent.parent / "fixtures" / "erste_synthetic.pdf"
    out.parent.mkdir(parents=True, exist_ok=True)
    build(out)
    print(out)
