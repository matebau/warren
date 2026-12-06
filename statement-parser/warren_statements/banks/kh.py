"""K&H Bank Zrt. retail current-account statement (számlakivonat) adapter.

Expected layout (text PDF):
  * blue banner "K&H Bank", SWIFT OKHBHUHB; labelled header fields (Számlatulajdonos neve / címe,
    Számlaszám, IBAN, Ügyfélszám, Bankkártya száma, E-mail, Telefonszám, pénznem);
  * table header ``Könyvelés napja | Tranzakció | Partner / közlemény | Terhelés | Jóváírás``,
    repeated on each page;
  * ISO dates ``2026-11-02``, value date in small print below it (``ért. 2026-11-03``);
  * SEPARATE unsigned Terhelés (debit -> negative) and Jóváírás (credit) columns, ``4 590,00``;
  * "Nyitó egyenleg" / "Záró egyenleg" are rows INSIDE the table (skipped);
  * Tranzakció column holds a short type (Kártyavásárlás, Átutalás, Csoportos beszedés,
    Készpénzfelvét ATM, Díj, Kamat) that may wrap to two lines; the partner column holds the
    merchant/partner on the first line, then Számla:/Közl.:/Kártyaszám:/Engedélyszám: lines.

Sources: no real K&H sample could be found online (searches only returned generic explainers such as
https://bankmonitor.hu/cikk/erthetetlen-a-szamlakivonat-akkor-olvasd-el-osszeallitasunkat). The layout
is a PLAUSIBLE reconstruction, deliberately different from the OTP adapter; NOT verified against a real
PDF. Bank identifiers: BIC OKHBHUHB, account/IBAN bank code 104.
"""

from __future__ import annotations

import re

from ..extract import group_words_into_rows
from ..models import ExtractedDocument, RawTransaction, StatementContext, TxKind
from ..parsing import parse_amount, parse_date

_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")
_ACCOUNT = re.compile(r"\b\d{8}-\d{8}(?:-\d{8})?\b")
_IBAN = re.compile(r"\bHU\d{2}(?:\s?\d{4}){6}\b")
_CARD = re.compile(r"\b\d{4} \d{2}\*{2} \*{4} \d{4}\b")
_STOP = re.compile(r"(Nyitó|Záró) egyenleg", re.I)
_HOLDER = re.compile(r"^(?:Számlatulajdonos neve|Számlatulajdonos|Név)\s*:\s*(.+)$")
_ADDRESS = re.compile(r"^(?:Számlatulajdonos címe|Cím|Levelezési cím)\s*:\s*(.+)$")
_SECRET_LABELS = re.compile(r"^(?:Ügyfélszám|Ügyfélazonosító|Adószám|E-mail|Telefon(?:szám)?|Bankkártya(?: száma)?)\s*:\s*(.+)$")


def _kind(type_text: str, whole: str) -> TxKind:
    for text in (type_text.lower(), whole.lower()):
        if "kamat" in text:
            return "interest"
        if "készpénz" in text or re.search(r"\batm\b", text):
            return "cash"
        if "csoportos beszed" in text:
            return "direct_debit"
        if re.search(r"\bdíj\b|költség", text):
            return "fee"
        if "kártya" in text or "vásárlás" in text:
            return "card"
        if "átutal" in text or "jóváírás" in text:
            return "transfer"
    return "other"


class KhAdapter:
    bank_id = "kh"
    display_name = "K&H Bank"

    def matches(self, doc: ExtractedDocument) -> float:
        text = doc.full_text
        score = 0.0
        if re.search(r"K&H\s+Bank", text):
            score += 0.55
        if "OKHBHUHB" in text.replace(" ", ""):
            score += 0.3
        # own-account bank code 104 (only in header-ish account/IBAN context, not in partner rows)
        if re.search(r"\bHU\d{2}\s?104\d", text) or re.search(r"(?:Számlaszám|Számla)\s*:\s*104\d{5}-", text):
            score += 0.1
        if re.search(r"Könyvelés napja.*Tranzakció.*Terhelés.*Jóváírás", text):
            score += 0.05
        return min(score, 1.0)

    def _context(self, doc: ExtractedDocument) -> StatementContext:
        ctx = StatementContext(bank=self.bank_id)
        header_lines: list[str] = []
        for page in doc.pages:
            for ln in page.lines:
                if "Könyvelés napja" in ln and "Terhelés" in ln:
                    break
                header_lines.append(ln)
        add = lambda lst, v: v and v not in lst and lst.append(v)  # noqa: E731
        for ln in header_lines:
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
        for ln in doc.lines:
            for a in _CARD.findall(ln):
                add(ctx.other_secrets, a)
        m = re.search(r"pénzneme\s*:\s*([A-Z]{3})", doc.full_text)
        if m:
            ctx.default_currency = m.group(1)
        return ctx

    def parse(self, doc: ExtractedDocument) -> tuple[StatementContext, list[RawTransaction]]:
        ctx = self._context(doc)
        txs: list[RawTransaction] = []
        cur: dict | None = None

        def flush() -> None:
            nonlocal cur
            if cur and cur["amount"] is not None and cur["date"]:
                desc_lines = cur["desc"]
                type_text = " ".join(cur["type"])
                kind = _kind(type_text, " ".join(desc_lines))
                cp = desc_lines[0] if kind in ("transfer", "direct_debit") and desc_lines else None
                txs.append(
                    RawTransaction(
                        booking_date=cur["date"],
                        amount=cur["amount"],
                        currency=ctx.default_currency,
                        description=" | ".join([type_text, *desc_lines]),
                        counterparty=cp,
                        kind=kind,
                        value_date=cur["value"],
                    )
                )
            cur = None

        for page in doc.pages:
            rows = group_words_into_rows(page.words)
            hdr = next((i for i, r in enumerate(rows) if {"Terhelés", "Jóváírás", "Tranzakció"} <= {w.text for w in r}), None)
            if hdr is None:
                continue
            hw = {w.text: w for w in rows[hdr]}
            type_x0 = hw["Tranzakció"].x0
            desc_x0 = next(w.x0 for w in rows[hdr] if w.text == "Partner")
            deb_r, cred_r = hw["Terhelés"].x1, hw["Jóváírás"].x1
            amt_start, mid = deb_r - 70, (deb_r + cred_r) / 2
            for row in rows[hdr + 1:]:
                if row[0].top > page.height - 60:
                    continue
                text = " ".join(w.text for w in row)
                if _STOP.search(text):
                    flush()
                    continue
                left = [w for w in row if w.x0 < type_x0 - 2]
                type_part = " ".join(w.text for w in row if type_x0 - 2 <= w.x0 < desc_x0 - 2)
                desc = " ".join(w.text for w in row if desc_x0 - 2 <= w.x0 < amt_start)
                if left and _DATE.fullmatch(left[0].text):
                    flush()
                    deb = parse_amount(" ".join(w.text for w in row if w.x0 >= amt_start and w.x1 <= mid), "hu")
                    cred = parse_amount(" ".join(w.text for w in row if w.x1 > mid and w.x0 >= amt_start), "hu")
                    amount = -abs(deb) if deb is not None else (abs(cred) if cred is not None else None)
                    cur = {"date": parse_date(left[0].text), "value": None, "amount": amount,
                           "type": [type_part] if type_part else [], "desc": [desc] if desc else []}
                elif cur is not None:
                    if left and left[0].text.startswith("ért"):
                        cur["value"] = parse_date(" ".join(w.text for w in left))
                    if type_part:
                        cur["type"].append(type_part)
                    if desc:
                        cur["desc"].append(desc)
        flush()
        return ctx, txs
