"""MBH Bank Nyrt. (merged MKB + Budapest Bank + Takarékbank) statement adapter.

Expected layout (reconstructed; no official public sample was found, see generic explainers
https://bankmonitor.hu/cikk/erthetetlen-a-szamlakivonat-akkor-olvasd-el-osszeallitasunkat and
https://biztosdontes.hu/cikkek/bankszamlakivonat):

* Header "Label: value" lines (Számla tulajdonosa, Postacím, Pénzforgalmi számlaszám, IBAN,
  SWIFT/BIC, Ügyfélszám, ...) and a summary (Nyitó/Záró egyenleg, totals).
* Table repeated on every page:
  ``Könyvelés | Értéknap | Megnevezés / közlemény | Terhelés | Jóváírás | Egyenleg``.
  Dates ``2026-11-02``. Debits and credits are printed UNSIGNED in their own columns (the
  column decides the sign); the last column is the running balance and is ignored.
* First row line: dates, transaction type, amount, balance. Following lines: ``Partner neve:``,
  ``Partner számlaszáma:``, ``Közlemény:``, ``Kereskedo:``, ``Kártya: ...``.
* ``Nyitó egyenleg`` / ``Forgalom összesen`` / ``Záró egyenleg`` rows are skipped.

Identifiers: BIC MKKBHUHB (MKB; also used by MBH), legacy BUDAHUHB (Budapest Bank), TAKBHUHB
(Takarékbank); IBAN bank codes 103 (MKB), 101 (Budapest Bank), Takarék 5xx/6xx/7xx/8xx families
(only the BIC and names are used as strong signals for those).
"""

from __future__ import annotations

import re

from ..extract import group_words_into_rows
from ..models import ExtractedDocument, RawTransaction, StatementContext
from ..parsing import parse_amount, parse_date
from .erste import ACCOUNT_RE, CARD_RE, EMAIL_RE, IBAN_RE, PHONE_RE, _after_label, classify

DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
X_DATES_MAX = 140
X_AMOUNT_MIN = 350
X_DEBIT_MAX = 425 + 5  # right edge of the Terhelés column
X_CREDIT_MAX = 490 + 5
FOOTER_FRACTION = 0.93
SKIP_RE = re.compile(r"nyitó egyenleg|záró egyenleg|forgalom összesen|egyenleg átvitel", re.I)
LABEL_RE = re.compile(r"^(?:Partner neve|Jogosult neve|Kedvezményezett)\s*:\s*", re.I)


class MbhAdapter:
    bank_id = "mbh"
    display_name = "MBH Bank"

    def matches(self, doc: ExtractedDocument) -> float:
        t = doc.full_text.lower()
        score = 0.0
        if "mbh bank" in t:
            score += 0.6
        elif "mkb bank" in t or "budapest bank" in t or "takarékbank" in t or "takarekbank" in t:
            score += 0.5
        if "mkkbhuhb" in t:
            score += 0.4
        elif "budahuhb" in t or "takbhuhb" in t:
            score += 0.4
        if re.search(r"\bhu\d{2} ?(?:103|101)", t) or re.search(r"\b(?:103|101)\d{5}-\d{8}", t):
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
                body = " ".join(w.text for w in row if X_DATES_MAX <= w.x0 and w.x1 < X_AMOUNT_MIN + 5)
                if dates:
                    flush()
                    debit = " ".join(w.text for w in row if w.x0 >= X_AMOUNT_MIN and w.x1 <= X_DEBIT_MAX)
                    credit = " ".join(w.text for w in row if w.x0 >= X_AMOUNT_MIN and X_DEBIT_MAX < w.x1 <= X_CREDIT_MAX)
                    d_amt = parse_amount(debit, "hu") if debit else None
                    c_amt = parse_amount(credit, "hu") if credit else None
                    if d_amt is not None:
                        amount = -abs(d_amt)
                    elif c_amt is not None:
                        amount = abs(c_amt)
                    else:
                        continue
                    cur = {
                        "booking": parse_date(dates[0].text),
                        "value": parse_date(dates[1].text) if len(dates) > 1 else None,
                        "amount": amount,
                        "lines": [body],
                    }
                elif cur is not None:
                    cur["lines"].append(body)
        flush()
        return ctx, txs

    @staticmethod
    def _finish(cur: dict) -> RawTransaction:
        lines = [ln for ln in cur["lines"] if ln]
        kind = classify(lines[0]) if lines else "other"
        if kind == "other":
            kind = classify(" ".join(lines))
        counterparty = None
        for ln in lines[1:]:
            m = LABEL_RE.match(ln)
            if m:
                counterparty = ln[m.end():].strip()
                break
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
        ctx = StatementContext(bank="mbh")
        for label in ("Számla tulajdonosa", "Számlatulajdonos", "Ügyfél neve"):
            name = _after_label(head, label)
            if name:
                ctx.holder_names.append(name)
                break
        for label in ("Postacím", "Értesítési cím", "Lakcím", "Cím"):
            addr = _after_label(head, label)
            if addr:
                ctx.addresses.append(addr)
                break
        seen: set[str] = set()
        for rx in (ACCOUNT_RE, IBAN_RE):
            for m in rx.finditer(text):
                if m.group(0) not in seen:
                    seen.add(m.group(0))
                    ctx.account_numbers.append(m.group(0))
        secrets = set(CARD_RE.findall(text)) | set(EMAIL_RE.findall(text)) | set(PHONE_RE.findall(text))
        for label in ("Ügyfélszám", "Ügyfélazonosító", "Adóazonosító", "Adóazonosító jel", "Adószám"):
            v = _after_label(head, label)
            if v:
                secrets.add(v.split()[0])
        ctx.other_secrets = sorted(s.strip() for s in secrets)
        return ctx
