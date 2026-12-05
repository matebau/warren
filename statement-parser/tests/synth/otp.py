"""Synthetic OTP Bank retail current-account statement (fake data only).

Layout (modelled on OTP e-kivonat explainers; see warren_statements/banks/otp.py):
  Könyvelés | Értéknap | Megnevezés (multi-line) | Összeg (signed) | Egyenleg
  dates "2026.11.02.", amounts "-4 590", opening/closing balance in boxes outside the rows.
"""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

from .common import (
    ACCOUNT_HU, CARD_MASKED, CUSTOMER_ID, EMAIL, HOLDER_ADDRESS, HOLDER_NAME, HUF_TRANSACTIONS, IBAN_HU,
    OPENING_BALANCE_HUF, PERSON_ACCOUNT, PHONE, STATEMENT_PERIOD, TAX_ID, SynthTx,
)

W, H = A4
X_DATE, X_VALUE, X_DESC = 30, 88, 146
X_AMT_R, X_BAL_R = 440, 545
DESC_W = 205
LH = 11.5
BOTTOM = 95
COMPANY_ACCOUNT = "10918001-00000012-34560019"


def d(dt) -> str:
    return dt.strftime("%Y.%m.%d.")


def fmt(v: Decimal) -> str:
    return f"{v:,.0f}".replace(",", " ")


def desc_lines(t: SynthTx, i: int) -> list[str]:
    auth = 481200 + i * 7
    if t.kind == "card":
        return ["Vásárlás kártyával", t.printed, f"Kártya: {CARD_MASKED} Eng.: {auth}"]
    if t.kind == "cash":
        return ["Készpénzfelvét ATM-nél", t.printed, f"Kártya: {CARD_MASKED} Eng.: {auth}"]
    if t.kind == "direct_debit":
        return ["Csoportos beszedés", t.printed, "Közlemény: Számla 2026/11-0042"]
    if t.kind == "fee":
        return ["Költség", t.printed]
    if t.kind == "interest":
        return ["Kamatjóváírás", t.printed]
    person = t.printed in ("Nagy Gábor", "Szabó Anna Mária", "Tóth Bence")
    acct = PERSON_ACCOUNT if person else COMPANY_ACCOUNT
    memo = ("Vacsora" if t.amount > 0 else "Kölcsön") if person else "Munkabér 2026/11"
    return [
        "Átutalás jóváírás" if t.amount > 0 else "Átutalás terhelés",
        f"Partner: {t.printed}",
        f"Számlaszám: {acct}",
        f"Közlemény: {memo}",
    ]


def build(path) -> list[SynthTx]:
    txs = list(HUF_TRANSACTIONS)
    closing = OPENING_BALANCE_HUF + sum(t.amount for t in txs)
    debit = sum(-t.amount for t in txs if t.amount < 0)
    credit = sum(t.amount for t in txs if t.amount > 0)
    c = canvas.Canvas(str(Path(path)), pagesize=A4)
    state = {"page": 1}

    def footer():
        c.setFont("Helvetica", 7)
        c.setFillGray(0.4)
        c.drawString(30, 40, "OTP Bank Nyrt. | 1051 Budapest, Nádor utca 16. | Cégjegyzékszám: 01-10-041585 | www.otpbank.hu")
        c.drawRightString(W - 30, 40, f"{state['page']}. oldal")
        c.setFillGray(0)

    def table_header(y):
        c.setFillGray(0.9)
        c.rect(26, y - 4, W - 52, 15, stroke=0, fill=1)
        c.setFillGray(0)
        c.setFont("Helvetica-Bold", 8)
        c.drawString(X_DATE, y, "Könyvelés")
        c.drawString(X_VALUE, y, "Értéknap")
        c.drawString(X_DESC, y, "Megnevezés")
        c.drawRightString(X_AMT_R, y, "Összeg")
        c.drawRightString(X_BAL_R, y, "Egyenleg")
        c.setFont("Helvetica", 8)
        return y - 18

    def new_page():
        footer()
        c.showPage()
        state["page"] += 1
        c.setFont("Helvetica-Bold", 9)
        c.drawString(30, H - 40, f"OTP Bank Nyrt. - Számlakivonat - {ACCOUNT_HU}")
        c.setFont("Helvetica", 8)
        c.drawString(30, H - 52, f"{d(STATEMENT_PERIOD[0])} - {d(STATEMENT_PERIOD[1])}")
        return table_header(H - 80)

    # ---- page 1 header
    c.setFillColorRGB(0.0, 0.45, 0.2)
    c.rect(0, H - 60, W, 60, stroke=0, fill=1)
    c.setFillGray(1)
    c.setFont("Helvetica-Bold", 20)
    c.drawString(30, H - 38, "OTP Bank Nyrt.")
    c.setFont("Helvetica", 9)
    c.drawRightString(W - 30, H - 36, "SZÁMLAKIVONAT")
    c.setFillGray(0)
    c.setFont("Helvetica", 9)
    c.drawString(30, H - 90, HOLDER_NAME)
    c.drawString(30, H - 102, HOLDER_ADDRESS)
    fields = [
        ("Számlatulajdonos", HOLDER_NAME), ("Cím", HOLDER_ADDRESS), ("Számlaszám", ACCOUNT_HU),
        ("IBAN", IBAN_HU), ("BIC (SWIFT)", "OTPVHUHB"), ("Ügyfélazonosító", CUSTOMER_ID),
        ("Bankkártya", CARD_MASKED), ("Adószám", TAX_ID), ("E-mail", EMAIL), ("Telefon", PHONE),
        ("Elszámolási periódus", f"{d(STATEMENT_PERIOD[0])} - {d(STATEMENT_PERIOD[1])}"), ("Pénznem", "HUF"),
        ("Kivonat száma", "2026/11"), ("Számlatípus", "OTP Bank lakossági folyószámla"),
    ]
    y = H - 135
    for k, v in fields:
        c.setFont("Helvetica", 8)
        c.drawString(30, y, f"{k}:")
        c.setFont("Helvetica-Bold", 8)
        c.drawString(140, y, v)
        y -= 12
    y -= 6
    c.setFont("Helvetica", 9)
    c.drawString(30, y, f"Nyitó egyenleg: {fmt(OPENING_BALANCE_HUF)} HUF")
    y -= 24
    y = table_header(y)
    c.setFont("Helvetica", 8)

    running = OPENING_BALANCE_HUF
    for i, t in enumerate(txs):
        running += t.amount
        lines: list[str] = []
        for ln in desc_lines(t, i):
            lines += simpleSplit(ln, "Helvetica", 8, DESC_W)
        for j, ln in enumerate(lines):
            if y < BOTTOM:
                y = new_page()
                c.setFont("Helvetica", 8)
            if j == 0:
                c.drawString(X_DATE, y, d(t.day))
                c.drawString(X_VALUE, y, d(t.day))
                c.drawRightString(X_AMT_R, y, fmt(t.amount))
                c.drawRightString(X_BAL_R, y, fmt(running))
                c.setFont("Helvetica-Bold", 8)
            c.drawString(X_DESC, y, ln)
            c.setFont("Helvetica", 8)
            y -= LH
        y -= 4
        c.setStrokeGray(0.8)
        c.line(26, y + 8, W - 26, y + 8)

    if y < BOTTOM + 50:
        y = new_page()
    y -= 8
    c.setFont("Helvetica-Bold", 9)
    c.drawString(X_DESC, y, f"Záró egyenleg: {fmt(closing)} HUF")
    y -= 14
    c.setFont("Helvetica", 8)
    c.drawString(X_DESC, y, f"Forgalom összesen - terhelés: {fmt(debit)} HUF, jóváírás: {fmt(credit)} HUF")
    footer()
    c.save()
    return txs


if __name__ == "__main__":
    out = Path(__file__).resolve().parents[1] / "fixtures" / "otp_synthetic.pdf"
    out.parent.mkdir(exist_ok=True)
    build(out)
    print("wrote", out)
