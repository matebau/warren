"""Wise (Wise Europe SA / Wise Payments Limited) balance statement PDF adapter.

Expected layout (reconstructed from public descriptions; the synthetic fixture in
``tests/synth/wise.py`` mirrors it, no real document was downloaded or stored):

* Title "<CUR> statement" (one per currency balance), period, account holder block
  ("Account holder", "Address", "IBAN BE.. ....", "BIC TRWIBEB1", e-mail), footer
  "Wise Europe SA, Rue du Trone 100, 3rd floor, Brussels, 1050, Belgium" (UK: Wise Payments Limited).
* Table ``Date | Description | Incoming | Outgoing | Balance``; dates like "2 November 2026";
  English number style; amounts unsigned, the column gives the direction.
* Description lines: "Card transaction of 12.50 EUR issued by <merchant>", "Sent money to <name>",
  "Received money from <name>", "Converted ...", then "Card ending in 1234 <holder>" and
  "Transaction: CARD-123456789" (reference line, dropped here).

Sources (read-only research, thin; part of the layout is a plausible reconstruction):
* https://wise.com/help/articles/2932689/how-to-get-a-statement
* https://wise.com/gb/terms-and-conditions (Wise Europe SA, Wise Payments Limited)
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal

from ..extract import group_words_into_rows
from ..models import ExtractedDocument, RawTransaction, StatementContext, TxKind, Word
from ..parsing import parse_amount, parse_date

_SECTION_RE = re.compile(r"^([A-Z]{3}) [Ss]tatement\b")
_SKIP_RE = re.compile(r"(?i)\b(opening balance|closing balance|total|subtotal|balance (?:brought|carried))\b")
_FOOTER_RE = re.compile(r"(?i)^(page \d|wise\b|generated)")
_REF_RE = re.compile(r"(?i)^(transaction|reference id)\s*:")
_PARTNER_RE = re.compile(r"^(?:Sent money to|Received money from)\s+(.+?)(?:\s+(?:with reference|Reference:).*)?$")
_IBAN_RE = re.compile(r"\bIBAN\W*([A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){2,6}(?:\s?[A-Z0-9]{1,3})?)")
_EMAIL_RE = re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+")
_PHONE_RE = re.compile(r"\+\d[\d ()\-]{7,}\d")
_CARD_ENDING_RE = re.compile(r"(?i)card ending in (\d{4})")
_CARD_HINT_RE = re.compile(r"\*\d{4}\b")
_MAX_GAP = 5.5


def _name_variants(name: str) -> list[str]:
    toks = name.split()
    out = [name]
    if len(toks) >= 2:
        out += [" ".join(reversed(toks)), f"{toks[0]} {toks[-1]}", f"{toks[-1]} {toks[0]}"]
    return list(dict.fromkeys(out))


def _add(lst: list[str], value: str) -> None:
    value = value.strip()
    if value and value not in lst:
        lst.append(value)


class WiseAdapter:
    bank_id = "wise"
    display_name = "Wise"

    def matches(self, doc: ExtractedDocument) -> float:
        text = doc.full_text
        score = 0.0
        if re.search(r"Wise (?:Europe SA|Payments Limited|US Inc|Australia|Asia-Pacific)|\bTRWI[A-Z0-9]{4,7}\b", text):
            score = 0.9
        elif re.search(r"\bWise\b(?! (?:to|up|men|guy))", text) and "Incoming" in text:
            score = 0.5
        if score and "Incoming" in text and "Outgoing" in text:
            score = min(1.0, score + 0.08)
        return score

    def _context(self, doc: ExtractedDocument) -> StatementContext:
        ctx = StatementContext(bank=self.bank_id)
        for ln in doc.lines:
            if m := re.match(r"^(?:Account holder|Account name|Name)\s*:?\s+(.+)$", ln):
                for v in _name_variants(m.group(1).strip()):
                    _add(ctx.holder_names, v)
            elif m := re.match(r"^(?:Address|Home address)\s*:?\s+(.+)$", ln):
                _add(ctx.addresses, m.group(1))
            if m := _IBAN_RE.search(ln):
                iban = m.group(1).strip()
                _add(ctx.account_numbers, iban)
                _add(ctx.account_numbers, iban.replace(" ", ""))
            for e in _EMAIL_RE.findall(ln):
                _add(ctx.other_secrets, e)
            for p in _PHONE_RE.findall(ln):
                _add(ctx.other_secrets, p)
            for last4 in _CARD_ENDING_RE.findall(ln):
                _add(ctx.other_secrets, f"*{last4}")
            for ch in _CARD_HINT_RE.findall(ln):
                _add(ctx.other_secrets, ch)
        sec = next((m.group(1) for ln in doc.lines if (m := _SECTION_RE.match(ln))), None)
        if sec:
            ctx.default_currency = sec
        return ctx

    @staticmethod
    def _header(row: list[Word]) -> dict | None:
        texts = [w.text for w in row]
        if not all(t in texts for t in ("Date", "Description", "Incoming", "Outgoing")):
            return None
        inc, outg = row[texts.index("Incoming")], row[texts.index("Outgoing")]
        bal = row[texts.index("Balance")] if "Balance" in texts else None
        cols = {
            "desc_left": row[texts.index("Description")].x0,
            "num_left": inc.x0 - 15,
            "in": inc.x1,
            "out": outg.x1,
        }
        if bal is not None:
            cols["bal"] = bal.x1
        return cols

    @staticmethod
    def _kind(lines: list[str]) -> TxKind:
        low = " ".join(lines).lower()
        if re.search(r"\batm\b|cash withdrawal", low):
            return "cash"
        if re.search(r"\bfee\b", low) and "card transaction" not in low:
            return "fee"
        if "interest" in low and "card transaction" not in low:
            return "interest"
        if re.search(r"top-?\s?up|added money|sent money to|received money from|converted|transfer", low):
            return "transfer"
        if "card transaction" in low or "card ending in" in low:
            return "card"
        return "other"

    def parse(self, doc: ExtractedDocument) -> tuple[StatementContext, list[RawTransaction]]:
        ctx = self._context(doc)
        out: list[RawTransaction] = []
        currency: str | None = None
        cols: dict | None = None
        cur: dict | None = None

        def flush() -> None:
            nonlocal cur
            if cur:
                lines = cur["lines"]
                partner = next((m.group(1).strip() for ln in lines if (m := _PARTNER_RE.match(ln))), None)
                out.append(RawTransaction(
                    booking_date=cur["date"], amount=cur["amount"], currency=cur["currency"],
                    description=" | ".join(lines), counterparty=partner, kind=self._kind(lines),
                ))
            cur = None

        for page in doc.pages:
            flush()
            prev_bottom: float | None = None
            for row in group_words_into_rows(page.words):
                top, bottom = min(w.top for w in row), max(w.bottom for w in row)
                gap = None if prev_bottom is None else top - prev_bottom
                prev_bottom = bottom
                text = " ".join(w.text for w in row)
                if m := _SECTION_RE.match(text):
                    flush()
                    currency, cols = m.group(1), None
                    continue
                if hdr := self._header(row):
                    flush()
                    cols = hdr
                    continue
                if cols is None or currency is None:
                    continue
                date_words = [w for w in row if w.x0 < cols["desc_left"] - 2]
                desc_words = [w for w in row if cols["desc_left"] - 2 <= w.x0 < cols["num_left"]]
                num_words = [w for w in row if w.x0 >= cols["num_left"]]
                desc = " ".join(w.text for w in desc_words)
                if _SKIP_RE.search(text) and not date_words:
                    flush()
                    continue
                d: date | None = parse_date(" ".join(w.text for w in date_words)) if date_words else None
                if d:
                    flush()
                    if _SKIP_RE.search(desc):
                        continue
                    buckets = {"in": [], "out": []}
                    for w in num_words:
                        edge = min((k for k in ("in", "out", "bal") if k in cols), key=lambda k: abs(w.x1 - cols[k]))
                        if edge in buckets:
                            buckets[edge].append(w.text)
                    amount: Decimal | None = None
                    if buckets["out"]:
                        v = parse_amount(" ".join(buckets["out"]), "en")
                        amount = -abs(v) if v is not None else None
                    elif buckets["in"]:
                        v = parse_amount(" ".join(buckets["in"]), "en")
                        amount = abs(v) if v is not None else None
                    if amount is None:
                        continue
                    cur = {"date": d, "amount": amount, "currency": currency, "lines": [desc] if desc else []}
                elif cur and desc_words and not num_words and not date_words:
                    if _SKIP_RE.search(desc) or _FOOTER_RE.match(desc) or gap is None or gap > _MAX_GAP:
                        flush()
                    elif not _REF_RE.match(desc):
                        cur["lines"].append(desc)
                else:
                    flush()
            flush()
        return ctx, out
