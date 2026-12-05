"""Erste Bank Hungary Zrt. current-account statement (e-kivonat) adapter.

Expected layout (reconstructed; no official public sample was found, only generic
explainers such as https://bankmonitor.hu/cikk/erthetetlen-a-szamlakivonat-akkor-olvasd-el-osszeallitasunkat
and Erste's NetBank manual https://netbank.erstebank.hu/eibpublic_vall/help/hu/usermanual_hu.pdf):

* Header "Label: value" lines (Számlatulajdonos, Értesítési cím, Számlaszám, IBAN, BIC,
  Ügyfélazonosító, ...), a summary box (Nyitó/Záró egyenleg, Terhelések/Jóváírások összesen).
* Table repeated on every page: ``Könyvelés | Értéknap | Tranzakció / részletek | Összeg``.
  Dates like ``2026.11.02.``; ONE signed amount column (``-4 590`` / ``+612 500``).
  First line of a row carries the dates, the transaction type and the amount; following lines
  (partner name, ``Számla:``, ``Közlemény:``, ``Kártya: ... Eng.kód: ...``) have no date.
* ``Nyitó egyenleg`` / ``Forgalom összesen`` / ``Záró egyenleg`` rows are skipped.
* Footer text (below the table) is ignored by its y position.

Erste identifiers: BIC GIBAHUHB, IBAN bank code 116.
"""

from __future__ import annotations

import re
from decimal import Decimal

from ..extract import group_words_into_rows
from ..models import ExtractedDocument, RawTransaction, StatementContext
from ..parsing import parse_amount, parse_date

DATE_RE = re.compile(r"\d{4}\.\d{2}\.\d{2}\.?")
ACCOUNT_RE = re.compile(r"\b\d{8}-\d{8}(?:-\d{8})?\b")
IBAN_RE = re.compile(r"\bHU\d{2}(?: ?\d{4}){6}\b")
CARD_RE = re.compile(r"\b\d{4} ?\d{2}\*{2} ?\*{4} ?\d{4}\b")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
PHONE_RE = re.compile(r"\+36[ \d]{8,14}")

X_DATES_MAX = 160  # words left of this are the date columns
X_AMOUNT_MIN = 470  # words right of this form the amount column
FOOTER_FRACTION = 0.93  # rows below this fraction of page height are footer
SKIP_RE = re.compile(r"nyitó egyenleg|záró egyenleg|forgalom összesen|egyenleg átvitel", re.I)


def classify(text: str) -> str:
    t = text.lower()
    if "kamat" in t:
        return "interest"
    if "díj" in t or "jutalék" in t or "költség" in t:
        return "fee"
    if "készpénz" in t or "atm" in t:
        return "cash"
    if "beszedés" in t:
        return "direct_debit"
    if "kártya" in t or "vásárlás" in t or re.search(r"\bpos\b", t):
        return "card"
    if "átutal" in t or "jóváír" in t or "utalás" in t:
        return "transfer"
    return "other"


def _after_label(lines: list[str], label: str) -> str | None:
    for ln in lines:
        m = re.match(rf"\s*{label}\s*:\s*(.+)", ln, re.I)
        if m:
            return m.group(1).strip()
    return None


class ErsteAdapter:
    bank_id = "erste"
    display_name = "Erste Bank Hungary"

    def matches(self, doc: ExtractedDocument) -> float:
        t = doc.full_text.lower()
        score = 0.0
        if "erste bank" in t:
            score += 0.6
        if "gibahuhb" in t:
            score += 0.4
        if re.search(r"\bhu\d{2} ?116", t) or re.search(r"\b116\d{5}-\d{8}", t):
            score += 0.2
        return min(score, 1.0)

    def parse(self, doc: ExtractedDocument) -> tuple[StatementContext, list[RawTransaction]]:
        ctx = self._context(doc)
        txs: list[RawTransaction] = []
        cur: dict | None = None

        def flush():
            nonlocal cur
            if cur:
                txs.append(self._finish(cur))
            cur = None

        for page in doc.pages:
            in_table = False
            for row in group_words_into_rows(page.words):
                if row[0].top > page.height * FOOTER_FRACTION:
                    continue
                text = " ".join(w.text for w in row)
                if not in_table:
                    in_table = text.startswith("Könyvelés")
                    continue
                if SKIP_RE.search(text):
                    flush()
                    continue
                dates = [w for w in row if w.x0 < X_DATES_MAX and DATE_RE.fullmatch(w.text)]
                body = [w for w in row if w.x0 >= X_DATES_MAX and w.x0 < X_AMOUNT_MIN]
                if dates:
                    flush()
                    amt = parse_amount(" ".join(w.text for w in row if w.x0 >= X_AMOUNT_MIN), "hu")
                    if amt is None:
                        continue
                    cur = {
                        "booking": parse_date(dates[0].text),
                        "value": parse_date(dates[1].text) if len(dates) > 1 else None,
                        "amount": amt,
                        "lines": [" ".join(w.text for w in body)],
                    }
                elif cur is not None:
                    cur["lines"].append(" ".join(w.text for w in body))
        flush()
        return ctx, txs

    @staticmethod
    def _finish(cur: dict) -> RawTransaction:
        lines = [ln for ln in cur["lines"] if ln]
        kind = classify(lines[0]) if lines else "other"
        if kind == "other":
            kind = classify(" ".join(lines))
        counterparty = None
        if kind in ("transfer", "direct_debit") and len(lines) > 1:
            counterparty = lines[1]
        return RawTransaction(
            booking_date=cur["booking"],
            amount=cur["amount"],
            currency="HUF",
            description=" | ".join(lines),
            counterparty=counterparty,
            kind=kind,
            value_date=cur["value"],
        )

    @staticmethod
    def _context(doc: ExtractedDocument) -> StatementContext:
        text = doc.full_text
        head = doc.pages[0].lines
        ctx = StatementContext(bank="erste")
        name = _after_label(head, "Számlatulajdonos")
        if name:
            ctx.holder_names.append(name)
        addr = _after_label(head, "(?:Értesítési|Lakcím|Levelezési)? ?cím")
        if addr:
            ctx.addresses.append(addr)
        seen = set()
        for rx in (ACCOUNT_RE, IBAN_RE):
            for m in rx.finditer(text):
                if m.group(0) not in seen:
                    seen.add(m.group(0))
                    ctx.account_numbers.append(m.group(0))
        secrets = set(CARD_RE.findall(text)) | set(EMAIL_RE.findall(text)) | set(PHONE_RE.findall(text))
        for label in ("Ügyfélazonosító", "Ügyfélszám", "Adóazonosító jel", "Adószám"):
            v = _after_label(head, label)
            if v:
                secrets.add(v.split()[0])
        ctx.other_secrets = sorted(s.strip() for s in secrets)
        return ctx
