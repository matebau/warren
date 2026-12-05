"""Revolut Bank UAB (incl. the Hungarian branch) "Statement" PDF adapter.

Layout handled (verified against a real HUF statement; the committed synthetic fixture in
``tests/synth/revolut.py`` mimics it with invented data):

* A4 pages. Top right of EVERY page: "<CUR> Statement", "Generated on the <Mon d, yyyy>",
  "Revolut Bank UAB ..." (branch name may follow). Holder name and address, when present, sit
  top left of page 1 above the balance summary.
* Page 1: "Balance summary" table (Product / Opening balance / Money out / Money in / Closing
  balance; rows Account, Personal and Group Pockets, Deposit, Total). Not transactions.
* Sections, each introduced by a title line and a column header (repeated on every page):
  - "Account transactions from <date> to <date>"   header: Value date | Description | Money out | Money in | Balance
  - "Reverted from <date> to <date>"               header: Date of Receipt | Description | Money out | Money in  (cancelled, never emitted)
  - "Personal and Group Pockets transactions ..."  (mirrors account moves, never emitted)
  - "Deposit transactions ..."                     (only "Net Interest ..." rows are emitted, kind "interest")
* Rows start with a date ("Aug 2, 2026"); amounts are "6,800.00 HUF", left aligned under the
  Money out / Money in headers; the balance is right aligned and its currency code may wrap onto the
  next line. Continuation lines: "To: <raw merchant>, <city>, <country>" + "Card: 512345******1234",
  "Transfer from/to NAME" + "Reference: ..." + "From: NAME" / "To: Name, <account digits>",
  "Exchanged to EUR" + a rate line ("EUR1.00 = 368.97 HUF ..." not a row), "<Pay> top-up by *1234" + "From: *1234".
* Footer on every page starting with "Report lost or stolen card" (legal text, "(c) ... Page N of M"),
  skipped by y position.

Emitted kinds: card (Card: line), transfer (Transfer from/to, To/From <name>), internal (savings,
pockets, exchanges, top-ups), fee ("... fee"), cash (withdrawal at ...), interest (deposit Net Interest).

Sources: structure of Revolut statements as exported from the app (layout verified on a user-supplied
statement; nothing from it is stored). Revolut Bank UAB: https://www.revolut.com/legal/terms
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal

from ..extract import group_words_into_rows
from ..models import ExtractedDocument, ExtractedPage, RawTransaction, StatementContext, TxKind, Word
from ..parsing import parse_amount, parse_date

_TITLE_RE = re.compile(r"^([A-Z]{3}) [Ss]tatement\b")
_SECTION_TITLES = [
    (re.compile(r"^Account transactions\b"), "account"),
    (re.compile(r"^Reverted\b"), "reverted"),
    (re.compile(r"^Personal and Group Pockets transactions\b"), "pockets"),
    (re.compile(r"^Deposit transactions\b"), "deposit"),
    (re.compile(r"^[\w &'\-]+ transactions from\b"), "other"),
]
_FOOTER_RE = re.compile(r"(?i)^(page \d|revolut\b|generated|report lost|©)")
_RATE_RE = re.compile(r"^[€$£]\s?[\d.,]+\s*=")
_NUM_RE = re.compile(r"^-?[\d,]+\.\d{2}$")
_CODE_RE = re.compile(r"^[A-Z]{3}$")
_FIRST_PARTNER_RE = re.compile(r"^(?:Transfer (?:to|from)|Payment (?:to|from)|To|From)\s+(.+)$")
_IBAN_RE = re.compile(r"\bIBAN\W*([A-Z]{2}\d{2}(?:\s?(?=[A-Z0-9]*\d)[A-Z0-9]{4}){2,6}(?:\s?(?=[A-Z0-9]*\d)[A-Z0-9]{1,3})?)")
_EMAIL_RE = re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+")
_PHONE_RE = re.compile(r"\+\d[\d ()\-]{7,}\d")
_CARD_MASK_RE = re.compile(r"\d{4,6}[ ]?\d{0,2}[*•]{2,}[ *•]*\d{4}")
_CARD_HINT_RE = re.compile(r"\*\d{4}\b")
_DIGITS_RE = re.compile(r"\d{6,}(?:[- ]\d{3,})*")
_RIGHT_BLOCK_X = 380  # title block (currency, generated on, entity) is right aligned
_MAX_GAP = 8.0  # points between wrapped description lines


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


class RevolutAdapter:
    bank_id = "revolut"
    display_name = "Revolut"

    def matches(self, doc: ExtractedDocument) -> float:
        text = doc.full_text
        if "Revolut Bank UAB" in text or re.search(r"\bREVOLT21\b", text):
            return 0.98
        if re.search(r"Revolut Ltd|Revolut Payments|\bREVOGB21\b", text):
            return 0.9
        return 0.6 if re.search(r"(?i)\brevolut\b", text) else 0.0

    # ---------------------------------------------------------------- context
    def _context(self, doc: ExtractedDocument) -> StatementContext:
        ctx = StatementContext(bank=self.bank_id)
        self._harvest_header_block(doc, ctx)
        for ln in doc.lines:
            if m := re.match(r"^(?:Account name|Account holder|Name)\s*:?\s+(.+)$", ln):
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
                if not ln.startswith("+370"):  # printed support number, not personal
                    _add(ctx.other_secrets, p)
            for cm in _CARD_MASK_RE.findall(ln):
                _add(ctx.other_secrets, cm)
            for ch in _CARD_HINT_RE.findall(ln):
                _add(ctx.other_secrets, ch)
            if re.match(r"^(?:To|From):", ln):
                for dg in _DIGITS_RE.findall(ln):
                    _add(ctx.account_numbers, dg)
                    _add(ctx.account_numbers, re.sub(r"[- ]", "", dg))
        for ln in doc.lines:
            if m := _TITLE_RE.match(ln):
                ctx.default_currency = m.group(1)
                break
        return ctx

    @staticmethod
    def _harvest_header_block(doc: ExtractedDocument, ctx: StatementContext) -> None:
        """Holder name / address: left-hand lines of page 1 above "Balance summary"."""
        if not doc.pages:
            return
        page = doc.pages[0]
        stop = next((w.top for w in page.words if w.text == "Balance"), None)
        if stop is None:
            return
        left = [w for w in page.words if w.top < stop - 1 and w.x1 < _RIGHT_BLOCK_X]
        lines = [" ".join(w.text for w in r) for r in group_words_into_rows(left)]
        lines = [ln for ln in lines if ln.strip() and not re.match(r"(?i)^(iban|bic|email|e-mail|generated|revolut)\b", ln)]
        if not lines:
            return
        first = lines[0]
        if not re.search(r"\d|@", first) and len(first.split()) <= 6:
            for v in _name_variants(first):
                _add(ctx.holder_names, v)
            addr = [ln for ln in lines[1:] if re.search(r"\d", ln)]
            if addr:
                for ln in addr:
                    _add(ctx.addresses, ln)
                _add(ctx.addresses, ", ".join(addr))

    # ------------------------------------------------------------------ rows
    @staticmethod
    def _header(row: list[Word]) -> dict | None:
        texts = [w.text for w in row]
        if "Description" not in texts or texts.count("Money") < 2:
            return None
        money = [i for i, t in enumerate(texts) if t == "Money"]
        cols = {
            "desc_left": row[texts.index("Description")].x0,
            "out_left": row[money[0]].x0 - 20,
            "in_left": row[money[1]].x0 - 20,
            "bal_left": float("inf"),
        }
        if "Balance" in texts:
            cols["bal_left"] = row[texts.index("Balance")].x0 - 60
        return cols

    @staticmethod
    def _kind(lines: list[str]) -> TxKind:
        first = lines[0] if lines else ""
        low = first.lower()
        if re.search(r"net interest|\binterest\b", low):
            return "interest"
        if re.search(r"savings account|pocket|^exchanged|top-?\s?up|investment account|\bvault\b", low):
            return "internal"
        if re.search(r"\bfee\b", low):
            return "fee"
        has_card = any(ln.startswith("Card:") for ln in lines)
        if has_card and re.search(r"\batm\b|withdrawal at|cash", low):
            return "cash"
        if has_card:
            return "card"
        if _FIRST_PARTNER_RE.match(first):
            return "transfer"
        return "other"

    @staticmethod
    def _counterparty(lines: list[str], kind: str) -> str | None:
        if kind != "transfer":
            return None
        if m := _FIRST_PARTNER_RE.match(lines[0]):
            return m.group(1).strip()
        for ln in lines[1:]:
            if m := re.match(r"^(?:To|From):\s*([^,\d]+)", ln):
                return m.group(1).strip()
        return None

    @staticmethod
    def _footer_cutoff(page: ExtractedPage) -> float:
        words = page.words
        tops = [w.top for w in words if w.text == "Report" and any(
            v.text == "lost" and abs(v.top - w.top) < 3 and v.x0 > w.x0 for v in words)]
        if not tops:
            tops = [w.top for w in words if w.text == "©"]
        return min(tops) - 1 if tops else page.height + 1

    def parse(self, doc: ExtractedDocument) -> tuple[StatementContext, list[RawTransaction]]:
        ctx = self._context(doc)
        out: list[RawTransaction] = []
        currency = ctx.default_currency
        section = "account"
        cols: dict | None = None
        cur: dict | None = None

        def flush() -> None:
            nonlocal cur
            if cur and cur["lines"]:
                lines = cur["lines"]
                kind = self._kind(lines)
                emit = cur["section"] == "account" or (
                    cur["section"] == "deposit" and kind == "interest" and cur["amount"] > 0
                )
                if emit:
                    out.append(RawTransaction(
                        booking_date=cur["date"], amount=cur["amount"], currency=cur["currency"],
                        description=" | ".join(lines), counterparty=self._counterparty(lines, kind), kind=kind,
                    ))
            cur = None

        for page in doc.pages:
            flush()
            cols = None
            cutoff = self._footer_cutoff(page)
            prev_bottom: float | None = None
            for row in group_words_into_rows([w for w in page.words if w.top < cutoff]):
                top, bottom = min(w.top for w in row), max(w.bottom for w in row)
                gap = None if prev_bottom is None else top - prev_bottom
                prev_bottom = bottom
                right = " ".join(w.text for w in row if w.x0 >= _RIGHT_BLOCK_X)
                if m := _TITLE_RE.match(right):
                    flush()
                    currency = m.group(1)
                    row = [w for w in row if w.x0 < _RIGHT_BLOCK_X]
                elif re.match(r"^(Generated on|Revolut Bank)", right):
                    row = [w for w in row if w.x0 < _RIGHT_BLOCK_X]
                if not row:
                    continue
                text = " ".join(w.text for w in row)
                title = next((name for rx, name in _SECTION_TITLES if rx.match(text)), None)
                if title:
                    flush()
                    section, cols = title, None
                    continue
                if hdr := self._header(row):
                    flush()
                    cols = hdr
                    continue
                if cols is None or _RATE_RE.match(text):
                    continue
                if all(_CODE_RE.match(w.text) for w in row) and all(w.x0 >= cols["out_left"] for w in row):
                    continue  # wrapped currency code of a balance
                date_words = [w for w in row if w.x0 < cols["desc_left"] - 2]
                desc_words = [w for w in row if cols["desc_left"] - 2 <= w.x0 < cols["out_left"]]
                num_words = [w for w in row if w.x0 >= cols["out_left"] and _NUM_RE.match(w.text)]
                desc = " ".join(w.text for w in desc_words)
                d: date | None = parse_date(" ".join(w.text for w in date_words)) if date_words else None
                if d:
                    flush()
                    amount: Decimal | None = None
                    for w in num_words:
                        if w.x0 >= cols["bal_left"]:
                            continue
                        v = parse_amount(w.text, "en")
                        if v is None:
                            continue
                        amount = -abs(v) if w.x0 < cols["in_left"] else abs(v)
                        break
                    if amount is None:
                        continue
                    cur = {"date": d, "amount": amount, "currency": currency, "section": section,
                           "lines": [desc] if desc else []}
                elif cur and desc_words and not date_words:
                    if _FOOTER_RE.match(desc) or gap is None or gap > _MAX_GAP:
                        flush()
                    else:
                        cur["lines"].append(desc)
                elif not num_words:
                    flush()
            flush()
        return ctx, out
