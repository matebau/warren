"""Synthetic K&H Bank retail current-account statement (fake data only).

Layout (plausible; see warren_statements/banks/kh.py): ISO dates "2026-11-02" with the value
date in small print underneath, a short transaction-type column, partner/közlemény column and
SEPARATE Terhelés / Jóváírás columns with unsigned amounts "4 590,00". Opening and closing
balances are rows inside the table.
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

from .common import (
    ACCOUNT_HU, CARD_MASKED, CUSTOMER_ID, EMAIL, HOLDER_ADDRESS, HOLDER_NAME, HUF_TRANSACTIONS, IBAN_HU,
    OPENING_BALANCE_HUF, PERSON_ACCOUNT, PHONE, STATEMENT_PERIOD, SynthTx,
)
from datetime import timedelta

W, H = A4
X_DATE, X_TYPE, X_DESC = 30, 100, 172
X_DEB_R, X_CRED_R = 475, 565
TYPE_W, DESC_W = 66, 215
LH = 10.5
BOTTOM = 100
COMPANY_ACCOUNT = "10918001-00000012-34560019"


def iso(dt) -> str:
    return dt.isoformat()


def fmt(v: Decimal) -> str:
    s = f"{abs(v):,.2f}"
    return s.replace(",", " ").replace(".", ",")


def row_texts(t: SynthTx, i: int) -> tuple[str, list[str]]:
    auth = 730100 + i * 11
    person = t.printed in ("Nagy Gábor", "Szabó Anna Mária", "Tóth Bence")
    if t.kind == "card":
        return "Kártyavásárlás", [t.printed, f"Kártyaszám: {CARD_MASKED}", f"Engedélyszám: {auth}"]
    if t.kind == "cash":
        return "Készpénzfelvét ATM", [t.printed, f"Kártyaszám: {CARD_MASKED}", f"Engedélyszám: {auth}"]
    if t.kind == "direct_debit":
        return "Csoportos beszedés", [t.printed, "Közl.: Szamla 2026/11-0042"]
    if t.kind == "fee":
        return "Díj", [t.printed]
    if t.kind == "interest":
        return "Kamat", [t.printed]
    memo = ("Vacsora" if t.amount > 0 else "Kölcsön") if person else "Munkabér 2026/11"
    return (
        "Átutalás jóváírás" if t.amount > 0 else "Átutalás",
        [t.printed, f"Számla: {PERSON_ACCOUNT if person else COMPANY_ACCOUNT}", f"Közl.: {memo}"],
    )


def build(path) -> list[SynthTx]:
    txs = list(HUF_TRANSACTIONS)
    closing = OPENING_BALANCE_HUF + sum(t.amount for t in txs)
    c = canvas.Canvas(str(Path(path)), pagesize=A4)
    state = {"page": 1}

    def footer():
        c.setFont("Helvetica", 7)
        c.setFillGray(0.4)
        c.drawString(30, 38, "K&H Bank Zrt. | 1095 Budapest, Lechner Ödön fasor 9. | Cg. 01-10-041043 | www.kh.hu | K&H Fonixe: 06 1 328 9999")
        c.drawRightString(W - 30, 38, f"Oldal: {state['page']}")
        c.setFillGray(0)

    def table_header(y):
        c.setFillColorRGB(0.0, 0.2, 0.55)
        c.rect(26, y - 5, W - 52, 16, stroke=0, fill=1)
        c.setFillGray(1)
        c.setFont("Helvetica-Bold", 8)
        c.drawString(X_DATE, y, "Könyvelés napja")
        c.drawString(X_TYPE, y, "Tranzakció")
        c.drawString(X_DESC, y, "Partner / közlemény")
        c.drawRightString(X_DEB_R, y, "Terhelés")
        c.drawRightString(X_CRED_R, y, "Jóváírás")
        c.setFillGray(0)
        c.setFont("Helvetica", 8)
        return y - 18

    def new_page():
        footer()
        c.showPage()
        state["page"] += 1
        c.setFont("Helvetica-Bold", 9)
        c.drawString(30, H - 40, f"K&H Bank - Számlakivonat (folytatás) - {ACCOUNT_HU}")
        return table_header(H - 70)

    c.setFillColorRGB(0.0, 0.2, 0.55)
    c.rect(0, H - 70, W, 70, stroke=0, fill=1)
    c.setFillGray(1)
    c.setFont("Helvetica-Bold", 22)
    c.drawString(30, H - 42, "K&H Bank")
    c.setFont("Helvetica", 10)
    c.drawString(30, H - 58, "Számlakivonat - lakossági bankszámla")
    c.drawRightString(W - 30, H - 42, "SWIFT: OKHBHUHB")
    c.setFillGray(0)

    c.setFont("Helvetica-Bold", 10)
    y = H - 100
    c.drawString(30, y, "Számlatulajdonos neve:")
    c.drawString(160, y, HOLDER_NAME)
    c.setFont("Helvetica", 9)
    rows = [
        ("Számlatulajdonos címe:", HOLDER_ADDRESS), ("Számlaszám:", ACCOUNT_HU), ("IBAN:", IBAN_HU),
        ("Ügyfélszám:", CUSTOMER_ID), ("Bankkártya száma:", CARD_MASKED), ("E-mail:", EMAIL), ("Telefonszám:", PHONE),
        ("Számlanyitás pénzneme:", "HUF"), ("Kivonat periódusa:", f"{iso(STATEMENT_PERIOD[0])} - {iso(STATEMENT_PERIOD[1])}"),
    ]
    for k, v in rows:
        y -= 13
        c.drawString(30, y, k)
        c.drawString(160, y, v)
    y -= 30
    y = table_header(y)

    def put_balance(label, date_, amt, y):
        c.setFont("Helvetica-Bold", 8)
        c.drawString(X_DATE, y, iso(date_))
        c.drawString(X_TYPE, y, label)
        c.drawRightString(X_CRED_R, y, fmt(amt))
        return y - LH - 6

    y = put_balance("Nyitó egyenleg", STATEMENT_PERIOD[0], OPENING_BALANCE_HUF, y)
    c.setFont("Helvetica", 8)

    for i, t in enumerate(txs):
        ttype, dlines = row_texts(t, i)
        tl = simpleSplit(ttype, "Helvetica", 8, TYPE_W)
        dl: list[str] = []
        for ln in dlines:
            dl += simpleSplit(ln, "Helvetica", 8, DESC_W)
        n = max(len(tl), len(dl), 2)
        value_date = t.day + timedelta(days=1 if t.kind in ("card", "cash") else 0)
        for j in range(n):
            if y < BOTTOM:
                y = new_page()
                c.setFont("Helvetica", 8)
            if j == 0:
                c.drawString(X_DATE, y, iso(t.day))
                col = X_DEB_R if t.amount < 0 else X_CRED_R
                c.drawRightString(col, y, fmt(t.amount))
            if j == 1:
                c.setFont("Helvetica", 6.5)
                c.drawString(X_DATE, y, f"ért. {iso(value_date)}")
                c.setFont("Helvetica", 8)
            if j < len(tl):
                c.drawString(X_TYPE, y, tl[j])
            if j < len(dl):
                c.setFont("Helvetica-Bold" if j == 0 else "Helvetica", 8)
                c.drawString(X_DESC, y, dl[j])
                c.setFont("Helvetica", 8)
            y -= LH
        y -= 5
        c.setStrokeGray(0.85)
        c.line(26, y + 8, W - 26, y + 8)

    if y < BOTTOM + 30:
        y = new_page()
    y -= 6
    y = put_balance("Záró egyenleg", STATEMENT_PERIOD[1], closing, y)
    footer()
    c.save()
    return txs


if __name__ == "__main__":
    out = Path(__file__).resolve().parents[1] / "fixtures" / "kh_synthetic.pdf"
    out.parent.mkdir(exist_ok=True)
    build(out)
    print("wrote", out)
