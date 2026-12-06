"""Synthetic Revolut Bank UAB statement mimicking the real export layout (all data invented).

Per currency: title block top right on every page, balance summary on the first page, then the
sections "Account transactions", "Reverted", "Personal and Group Pockets transactions" and
"Deposit transactions", each with a repeated column header; rows with wrapped "HUF", card,
transfer, exchange, savings, pocket, fee and top-up lines; a footer block on every page.
Regenerate: ``python -m tests.synth.revolut``.

``build`` returns ONLY the rows the parser must emit (Account rows + deposit Net Interest).
"""

from __future__ import annotations

import io
from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from .common import (
    CARD_MASKED, EMAIL, FX_TRANSACTIONS, HOLDER_ADDRESS_EN, HOLDER_NAME_EN, IBAN_LT,
    OPENING_BALANCE_HUF, PERSON_ACCOUNT, SynthTx,
)

OUT_PATH = Path(__file__).resolve().parents[1] / "fixtures" / "revolut_synthetic.pdf"
PAGE_W, PAGE_H = A4
X_DATE, X_DESC, X_OUT, X_IN, R_BAL = 43, 125, 335, 417, 556
FOOTER_TOP = 735  # pdfplumber "top" of the first footer line
BOTTOM_Y = PAGE_H - FOOTER_TOP + 14  # lowest y rows may use
COMPACT_CARD = "456789******1234"


@dataclass
class Row:
    day: date
    amount: Decimal
    lines: list[str]
    wrap: bool = False  # print the balance's currency code on the next line


@dataclass
class Statement:
    cur: str
    account: list[Row]
    reverted: list[Row] = field(default_factory=list)
    pockets: list[Row] = field(default_factory=list)
    deposit: list[Row] = field(default_factory=list)
    opening: Decimal = Decimal(0)
    dep_opening: Decimal = Decimal(0)


def _money(v: Decimal) -> str:
    return f"{v:,.2f}"


def _date(d: date) -> str:
    return f"{d:%b} {d.day}, {d.year}"


def _row_for(tx: SynthTx, i: int) -> tuple[Row, SynthTx]:
    """Statement lines for one common.py transaction, plus the (possibly re-kinded) expectation."""
    card = CARD_MASKED if i % 2 else COMPACT_CARD
    p = tx.printed
    if tx.kind == "card":
        lines = [p, f"To: {p.upper()}, Budapest, HUN", f"Card: {card}"]
    elif p.startswith("Top-Up"):
        lines = ["Apple Pay top-up by *1234", "From: *1234"]
        tx = replace(tx, kind="internal")
    elif p.startswith("To "):
        name = p[3:]
        lines = [f"Transfer to {name}", "Reference: lunch", f"To: {name}, {PERSON_ACCOUNT}"]
    elif p.startswith("From "):
        name = p[5:].upper()
        lines = [f"Transfer from {name}", "Reference: thanks", f"From: {name}"]
    else:
        lines = [p]
    return Row(tx.day, tx.amount, lines, wrap=(i % 3 == 0)), tx


def _statements() -> tuple[list[Statement], list[SynthTx]]:
    expected: list[SynthTx] = []
    d = lambda n: date(2026, 11, n)  # noqa: E731

    huf_rows: list[Row] = []
    for i, tx in enumerate(t for t in FX_TRANSACTIONS if t.currency == "HUF"):
        row, tx2 = _row_for(tx, i)
        huf_rows.append(row)
        expected.append(tx2)
    extras = [
        (Row(d(1), Decimal("20000"), ["From HUF Savings Account"]), SynthTx(d(1), Decimal("20000"), "internal", "", "Savings")),
        (Row(d(7), Decimal("-30000"), ["Exchanged to EUR", "€1.00 = 395.20 HUF €75.91"], wrap=True),
         SynthTx(d(7), Decimal("-30000"), "internal", "", "Exchanged to EUR")),
        (Row(d(10), Decimal("-5000"), ["To pocket HUF Holiday from HUF"]), SynthTx(d(10), Decimal("-5000"), "internal", "", "pocket")),
        (Row(d(14), Decimal("-2790"), ["Premium plan fee"]), SynthTx(d(14), Decimal("-2790"), "fee", "", "plan fee")),
        (Row(d(16), Decimal("-50000"), ["To HUF Savings Account"]), SynthTx(d(16), Decimal("-50000"), "internal", "", "Savings")),
        (Row(d(18), Decimal("-20000"), ["Cash withdrawal at OTP ATM", "To: OTP ATM 123, Budapest, HUN", f"Card: {COMPACT_CARD}"]),
         SynthTx(d(18), Decimal("-20000"), "cash", "", "ATM")),
    ]
    for row, tx in extras:
        huf_rows.append(row)
        expected.append(tx)
    huf_rows.sort(key=lambda r: r.day)

    interest = Row(d(30), Decimal("35"), ["Net Interest Paid to 'Savings Account'"])
    expected.append(SynthTx(d(30), Decimal("35"), "interest", "", "Interest"))
    huf = Statement(
        "HUF", huf_rows,
        reverted=[Row(d(9), Decimal("-3000"), ["Spar", "To: SPAR REVERTED KFT, Budapest, HUN", f"Card: {COMPACT_CARD}"])],
        pockets=[Row(d(10), Decimal("5000"), ["Pocket HUF Holiday from HUF"]),
                 Row(d(21), Decimal("-5000"), ["Pocket Withdrawal"])],
        deposit=[Row(d(1), Decimal("-20000"), ["To HUF Current Account"]),
                 Row(d(16), Decimal("50000"), ["From HUF Current Account"]), interest],
        opening=OPENING_BALANCE_HUF, dep_opening=Decimal("100000"),
    )

    eur_rows: list[Row] = []
    for i, tx in enumerate(t for t in FX_TRANSACTIONS if t.currency == "EUR"):
        row, tx2 = _row_for(tx, i + 1)
        eur_rows.append(row)
        expected.append(tx2)
    eur_rows.append(Row(d(7), Decimal("75.91"), ["Exchanged from HUF", "€1.00 = 395.20 HUF €75.91"]))
    expected.append(SynthTx(d(7), Decimal("75.91"), "internal", "", "Exchanged", "EUR"))
    eur_rows.sort(key=lambda r: r.day)
    eur = Statement("EUR", eur_rows, opening=Decimal("500.00"))
    return [huf, eur], expected


class _Pager:
    def __init__(self, c: canvas.Canvas, cur: str, total_pages: int):
        self.c, self.cur, self.total = c, cur, total_pages
        self.y = 0.0

    def new_page(self, number: int, with_identity: bool) -> None:
        c = self.c
        c.setFont("Helvetica-Bold", 13)
        c.drawRightString(556, PAGE_H - 80, f"{self.cur} Statement")
        c.setFont("Helvetica", 8)
        c.drawRightString(556, PAGE_H - 100, "Generated on the Dec 5, 2026")
        c.drawRightString(556, PAGE_H - 112, "Revolut Bank UAB Magyarországi Fióktelepe")
        if with_identity:
            c.setFont("Helvetica-Bold", 11)
            c.drawString(40, PAGE_H - 80, HOLDER_NAME_EN)
            c.setFont("Helvetica", 8)
            c.drawString(40, PAGE_H - 100, HOLDER_ADDRESS_EN)
            c.drawString(40, PAGE_H - 112, f"IBAN {IBAN_LT}   BIC REVOLT21   {EMAIL}")
        self._footer(number)
        self.y = PAGE_H - 150

    def _footer(self, number: int) -> None:
        c = self.c
        c.setFont("Helvetica", 7)
        top = PAGE_H - FOOTER_TOP - 6
        for i, ln in enumerate(["Report lost or stolen card", "+370 000 0000", "Get help directly in app", "Scan the QR code"]):
            c.drawString(40, top - 10 * i, ln)
        legal = [
            "Invented legal text: this fictional entity is a branch office, registered under number 00-00-000000,",
            "whose registered seat is at 1 Example Square, 1052 Budapest, Hungary. Deposits are protected by a",
            "fictional guarantee scheme, but some exceptions may apply. Contact us via the in-app chat.",
        ]
        for i, ln in enumerate(legal):
            c.drawString(190, top - 10 * i, ln)
        c.drawString(40, 40, "© 2026 Revolut Bank UAB Magyarországi Fióktelepe")
        c.drawRightString(556, 40, f"Page {number} of {self.total}")


def _render(c: canvas.Canvas, total: int) -> int:
    statements, _ = _statements()
    number = 0

    def start(cur: str, identity: bool) -> None:
        nonlocal number
        if number:
            c.showPage()
        number += 1
        pager.cur = cur
        pager.total = total
        pager.new_page(number, identity)

    pager = _Pager(c, "HUF", total)

    for si, st in enumerate(statements):
        cur = st.cur
        start(cur, identity=True)

        def ensure(height: float, header: str | None) -> None:
            if pager.y - height < BOTTOM_Y:
                start(cur, identity=False)
                if header:
                    draw_header(header)

        def draw_header(kind: str) -> None:
            y = pager.y
            c.setFont("Helvetica-Bold", 8)
            c.drawString(X_DATE, y, "Value date" if kind == "balance" else "Date of Receipt")
            c.drawString(X_DESC, y, "Description")
            c.drawString(X_OUT, y, "Money out")
            c.drawString(X_IN, y, "Money in")
            if kind == "balance":
                c.drawString(526, y, "Balance")
            c.line(40, y - 5, 556, y - 5)
            pager.y -= 19

        def section(title: str, rows: list[Row], opening: Decimal | None, header: str) -> None:
            ensure(60, None)
            c.setFont("Helvetica-Bold", 10)
            c.drawString(40, pager.y, f"{title} from November 1, 2026 to November 30, 2026")
            pager.y -= 18
            draw_header(header)
            c.setFont("Helvetica", 8)
            bal = opening
            for r in rows:
                n = len(r.lines)
                ensure(9 * n + 14, header)
                c.setFont("Helvetica", 8)
                y = pager.y
                c.drawString(X_DATE, y, _date(r.day))
                amt = f"{_money(abs(r.amount))} {cur}"
                c.drawString(X_OUT if r.amount < 0 else X_IN, y, amt)
                if bal is not None:
                    bal += r.amount
                    if r.wrap:
                        c.drawRightString(R_BAL, y, _money(bal))
                        c.drawRightString(R_BAL, y - 6, cur)
                    else:
                        c.drawRightString(R_BAL, y, f"{_money(bal)} {cur}")
                for i, ln in enumerate(r.lines):
                    c.drawString(X_DESC, y - 9 * i - (3 if i else 0), ln)
                pager.y -= 9 * n + 11
            pager.y -= 8

        # balance summary (page 1 of each statement)
        acc_out = -sum((r.amount for r in st.account if r.amount < 0), Decimal(0))
        acc_in = sum((r.amount for r in st.account if r.amount > 0), Decimal(0))
        acc_close = st.opening - acc_out + acc_in
        pk_out = -sum((r.amount for r in st.pockets if r.amount < 0), Decimal(0))
        pk_in = sum((r.amount for r in st.pockets if r.amount > 0), Decimal(0))
        dp_out = -sum((r.amount for r in st.deposit if r.amount < 0), Decimal(0))
        dp_in = sum((r.amount for r in st.deposit if r.amount > 0), Decimal(0))
        dp_close = st.dep_opening - dp_out + dp_in
        c.setFont("Helvetica-Bold", 11)
        c.drawString(40, pager.y, "Balance summary")
        pager.y -= 16
        c.setFont("Helvetica-Bold", 8)
        for x, t in [(40, "Product"), (195, "Opening balance"), (285, "Money out"), (375, "Money in"), (470, "Closing")]:
            c.drawString(x, pager.y, t)
        c.drawString(470, pager.y - 9, "balance")
        pager.y -= 22
        c.setFont("Helvetica", 8)
        rows = [
            ("Account (Current Account)", st.opening, acc_out, acc_in, acc_close),
            ("Personal and Group Pockets", Decimal(0), pk_out, pk_in, Decimal(0)),
            ("Deposit", st.dep_opening, dp_out, dp_in, dp_close),
        ]
        tot = [sum(r[i] for r in rows) for i in (1, 2, 3, 4)]
        rows.append(("Total", *tot))
        for name, o, mo, mi, cl in rows:
            c.drawString(40, pager.y, name)
            for x, v in [(195, o), (285, mo), (375, mi)]:
                c.drawString(x, pager.y, f"{_money(v)} {cur}")
            if name == "Total":
                c.drawString(470, pager.y, _money(cl))
                c.drawString(470, pager.y - 8, cur)
                pager.y -= 8
            else:
                c.drawString(470, pager.y, f"{_money(cl)} {cur}")
            pager.y -= 12
        pager.y -= 8
        c.setFont("Helvetica", 7)
        c.drawString(40, pager.y, "The balance on your statement might differ from the balance shown in your app.")
        pager.y -= 22

        section("Account transactions", st.account, st.opening, "balance")
        if st.reverted:
            section("Reverted", st.reverted, None, "receipt")
        if st.pockets:
            section("Personal and Group Pockets transactions", st.pockets, Decimal(0), "balance")
        if st.deposit:
            section("Deposit transactions", st.deposit, st.dep_opening, "balance")
    return number


def build(path: str | Path = OUT_PATH) -> list[SynthTx]:
    probe = canvas.Canvas(io.BytesIO(), pagesize=A4)
    pages = _render(probe, 0)
    c = canvas.Canvas(str(path), pagesize=A4)
    _render(c, pages)
    c.save()
    return _statements()[1]


if __name__ == "__main__":
    build()
    print(f"wrote {OUT_PATH}")
