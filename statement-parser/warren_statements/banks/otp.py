"""OTP Bank Nyrt. retail current-account statement (számlakivonat / e-kivonat) adapter.

Expected layout (text PDF):
  * header with labelled fields (Számlatulajdonos, Cím, Számlaszám, IBAN, BIC, Ügyfélazonosító,
    Bankkártya, Adószám, E-mail, Telefon) and an unlabelled postal block with name + address;
  * "Nyitó egyenleg" box above the table, "Záró egyenleg" and "Forgalom összesen" lines below;
  * table header ``Könyvelés | Értéknap | Megnevezés | Összeg | Egyenleg``, repeated on every page;
  * dates ``2026.11.02.``, ONE signed amount column (``-4 590``, space thousands) plus running balance;
  * the Megnevezés cell spans several lines: type line (Vásárlás kártyával / Átutalás jóváírás /
    Csoportos beszedés / Költség / Kamatjóváírás), partner or merchant, ``Partner:`` / ``Számlaszám:`` /
    ``Közlemény:`` / ``Kártya: ... Eng.: NNN`` lines. A row may continue on the next page.

Sources: OTP does not publish a pixel-accurate sample; layout was assembled from the general
description of Hungarian statements at
https://bankmonitor.hu/cikk/erthetetlen-a-szamlakivonat-akkor-olvasd-el-osszeallitasunkat and OTP's
statement pages (https://www.otpbank.hu/portal/hu/tudasbazis/ibmb/szamlakivonat-szamlatortenet-elerese).
Column order and wording are a PLAUSIBLE reconstruction, not verified against a real PDF.
Bank identifiers: BIC OTPVHUHB, account/IBAN bank code 117.
"""

from __future__ import annotations

import re
from decimal import Decimal

from ..extract import group_words_into_rows
from ..models import ExtractedDocument, RawTransaction, StatementContext, TxKind
from ..parsing import parse_amount, parse_date

_DATE = re.compile(r"\d{4}\.\d{2}\.\d{2}\.?")
_ACCOUNT = re.compile(r"\b\d{8}-\d{8}(?:-\d{8})?\b")
_IBAN = re.compile(r"\bHU\d{2}(?:\s?\d{4}){6}\b")
_CARD = re.compile(r"\b\d{4} \d{2}\*{2} \*{4} \d{4}\b")
_STOP = re.compile(r"(Nyitó|Záró) egyenleg|Forgalom összesen", re.I)
_HOLDER = re.compile(r"^(?:Számlatulajdonos|Név)\s*:\s*(.+)$")
_ADDRESS = re.compile(r"^(?:Cím|Értesítési cím)\s*:\s*(.+)$")
_SECRET_LABELS = re.compile(r"^(?:Ügyfélazonosító|Ügyfélszám|Adószám|E-mail|Telefon(?:szám)?|Bankkártya)\s*:\s*(.+)$")


def _kind(first_line: str, whole: str) -> TxKind:
    for text in (first_line.lower(), whole.lower()):
        if "kamat" in text:
            return "interest"
        if "készpénz" in text or re.search(r"\batm\b", text):
            return "cash"
        if "csoportos beszed" in text:
            return "direct_debit"
        if "költség" in text or "díj" in text:
            return "fee"
        if "vásárlás" in text or "kártya" in text:
            return "card"
        if "átutal" in text or "jóváírás" in text:
            return "transfer"
    return "other"


def _is_table_header(line: str) -> bool:
    return "Könyvelés" in line and "Egyenleg" in line


class OtpAdapter:
    bank_id = "otp"
    display_name = "OTP Bank"

    def matches(self, doc: ExtractedDocument) -> float:
        text = doc.full_text
        score = 0.0
        if re.search(r"OTP Bank", text):
            score += 0.55
        if "OTPVHUHB" in text.replace(" ", ""):
            score += 0.3
        if re.search(r"\bHU\d{2}\s?117\d", text) or re.search(r"\b117\d{5}-\d{8}", text):
            score += 0.1
        if re.search(r"Könyvelés.*Értéknap.*Megnevezés", text):
            score += 0.05
        return min(score, 1.0)

    # ------------------------------------------------------------------ header
    def _context(self, doc: ExtractedDocument) -> StatementContext:
        ctx = StatementContext(bank=self.bank_id)
        header_lines: list[str] = []
        for page in doc.pages:
            for ln in page.lines:
                if _is_table_header(ln):
                    break
                header_lines.append(ln)
        add = lambda lst, v: v and v not in lst and lst.append(v)  # noqa: E731
        for i, ln in enumerate(header_lines):
            ln = ln.strip()
            if m := _HOLDER.match(ln):
                add(ctx.holder_names, m.group(1).strip())
            elif m := _ADDRESS.match(ln):
                add(ctx.addresses, m.group(1).strip())
            elif m := _SECRET_LABELS.match(ln):
                add(ctx.other_secrets, m.group(1).strip())
            for a in _ACCOUNT.findall(ln):
                add(ctx.account_numbers, a)
            for a in _IBAN.findall(ln):
                add(ctx.account_numbers, a)
                add(ctx.account_numbers, re.sub(r"\s", "", a))
            for a in _CARD.findall(ln):
                add(ctx.other_secrets, a)
        # unlabelled postal block: holder name followed by a "NNNN City, street" line
        for i, ln in enumerate(header_lines[:-1]):
            if ln.strip() in ctx.holder_names and re.match(r"^\d{4}\s", header_lines[i + 1]):
                add(ctx.addresses, header_lines[i + 1].strip())
        for ln in doc.lines:  # card numbers can also show up in rows
            for a in _CARD.findall(ln):
                add(ctx.other_secrets, a)
        m = re.search(r"Pénznem\s*:\s*([A-Z]{3})", doc.full_text)
        if m:
            ctx.default_currency = m.group(1)
        return ctx

    # ------------------------------------------------------------------ rows
    def parse(self, doc: ExtractedDocument) -> tuple[StatementContext, list[RawTransaction]]:
        ctx = self._context(doc)
        txs: list[RawTransaction] = []
        cur: dict | None = None

        def flush() -> None:
            nonlocal cur
            if cur and cur["amount"] is not None and cur["date"]:
                lines = cur["lines"]
                cp = next((ln.split(":", 1)[1].strip() for ln in lines if ln.startswith("Partner:")), None)
                txs.append(
                    RawTransaction(
                        booking_date=cur["date"],
                        amount=cur["amount"],
                        currency=ctx.default_currency,
                        description=" | ".join(lines),
                        counterparty=cp,
                        kind=_kind(lines[0] if lines else "", " ".join(lines)),
                        value_date=cur["value"],
                    )
                )
            cur = None

        for page in doc.pages:
            rows = group_words_into_rows(page.words)
            hdr = next((i for i, r in enumerate(rows) if {"Könyvelés", "Összeg", "Egyenleg"} <= {w.text for w in r}), None)
            if hdr is None:
                continue
            hw = {w.text: w for w in rows[hdr]}
            desc_x0 = hw["Megnevezés"].x0
            amt_r, bal_r = hw["Összeg"].x1, hw["Egyenleg"].x1
            amt_start, mid = amt_r - 75, (amt_r + bal_r) / 2
            for row in rows[hdr + 1:]:
                if row[0].top > page.height - 60:  # footer
                    continue
                text = " ".join(w.text for w in row)
                if _STOP.search(text):
                    flush()
                    continue
                left = [w for w in row if w.x0 < desc_x0 - 2]
                desc = " ".join(w.text for w in row if desc_x0 - 2 <= w.x0 < amt_start)
                if left and _DATE.fullmatch(left[0].text):
                    flush()
                    amt_txt = " ".join(w.text for w in row if amt_start <= w.x0 and w.x1 <= mid)
                    cur = {
                        "date": parse_date(left[0].text),
                        "value": parse_date(left[1].text) if len(left) > 1 else None,
                        "amount": parse_amount(amt_txt, "hu"),
                        "lines": [desc] if desc else [],
                    }
                elif cur is not None and desc:
                    cur["lines"].append(desc)
        flush()
        return ctx, txs
