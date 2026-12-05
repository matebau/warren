"""Generic fallback adapter for any text-PDF statement with a date / description / amount table.

Meant for Hungarian banks without a dedicated adapter (Raiffeisen, CIB, UniCredit, Granit, ...),
and as a last resort for foreign ones. ``matches`` returns a constant 0.05 when at least three
lines start with a date and carry an amount, so every dedicated adapter outranks it.

Expected layout (deliberately loose, no bank-specific source; see ``tests/synth/generic.py``):

* Header block with ``Label: value`` lines ("Számlatulajdonos", "Név", "Account holder", "Ügyfél",
  "Cím", "Számlaszám", "IBAN", "Ügyfélazonosító", "Adószám", "Pénznem").
* A table header row containing a date column (Dátum / Date / Könyvelés / Értéknap), an amount
  column (Összeg / Amount / Forgalom) and optionally a balance column (Egyenleg / Balance).
* Rows start with a date (2026.11.02. / 2026-11-02 / 02.11.2026 / Nov 2, 2026); the text between
  date and amounts is the description; wrapped lines without a date are appended to the row above.
  Amounts keep their printed sign (negative = money out); space/dot/comma grouping both work.

Strategy: when word positions and a table header exist, columns come from the header's x positions
(robust against space-grouped thousands). Otherwise a line-based fallback is used: the rightmost
amount on a dated line is the amount (the second from the right, if a balance column header exists
and two amounts are found, the rightmost being the balance). Not supported: separate
debit/credit columns, tables without dates on each row.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal

from ..extract import group_words_into_rows
from ..models import ExtractedDocument, RawTransaction, StatementContext, TxKind, Word
from ..parsing import AMOUNT_RE, parse_amount, parse_date

_LEAD_DATE_RE = re.compile(
    r"^\s*(?:\d{4}\s?[.\-/]\s?\d{1,2}\s?[.\-/]\s?\d{1,2}\.?|\d{1,2}[.\-/]\d{1,2}[.\-/]\d{4}\.?"
    r"|[A-Za-z]{3,9}\.?\s+\d{1,2},?\s+\d{4}|\d{1,2}\s+[A-Za-z]{3,9}\.?,?\s+\d{4})"
)
_SKIP_RE = re.compile(
    r"(?i)(nyit[oó]|z[aá]r[oó])\s+(egyenleg|t[oő]ke)|opening balance|closing balance|[oö]sszesen|\btotal\b"
    r"|egyenleg [aá]tvitel|balance (?:brought|carried)|el[oő]z[oő] egyenleg"
)
_FOOTER_RE = re.compile(r"(?i)^(oldal|page|\d+\s*/\s*\d+$)")
_DATE_HDR = ("dátum", "datum", "date", "könyvelés", "konyveles", "értéknap", "erteknap", "teljesítés")
_AMOUNT_HDR = ("összeg", "osszeg", "amount", "forgalom", "tétel")
_BALANCE_HDR = ("egyenleg", "balance")

_NAME_LABEL = re.compile(
    r"(?i)^(?:sz[aá]mlatulajdonos(?: neve)?|tulajdonos|[uü]gyf[eé]l(?: neve)?|n[eé]v|account holder|holder|customer name)\b\s*[:\-]?\s*(.*)$"
)
_ADDR_LABEL = re.compile(r"(?i)^(?:lak)?c[ií]m|^postac[ií]m|^levelez[eé]si c[ií]m|^address\b")
_ADDR_LABEL_VALUE = re.compile(r"(?i)^(?:levelez[eé]si c[ií]m|lakc[ií]m|postac[ií]m|c[ií]m|address)\s*[:\-]?\s*(.+)$")
_POSTCODE_RE = re.compile(r"(?<!\d)\d{4}\s+[A-ZÁÉÍÓÖŐÚÜŰ][\wáéíóöőúüű.\-]+")
_HU_ACCOUNT_RE = re.compile(r"(?<!\d)\d{8}-\d{8}(?:-\d{8})?(?!\d)")
_IBAN_RE = re.compile(r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){2,6}(?:\s?[A-Z0-9]{1,3})?\b")
_ID_RE = re.compile(r"(?i)(?:[uü]gyf[eé]lazonos[ií]t[oó]|[uü]gyf[eé]lsz[aá]m|customer (?:id|number))\W+(\d{5,})")
_TAX_RE = re.compile(r"(?i)(?:ad[oó]sz[aá]m|ad[oó]azonos[ií]t[oó](?: jel)?|tax (?:id|number))\W+([\d\-]{8,})")
_CURRENCY_RE = re.compile(r"(?i)(?:p[eé]nznem|devizanem|currency)\W+([A-Z]{3})\b")
_EMAIL_RE = re.compile(r"[\w.+\-]+@[\w\-]+(?:\.[\w\-]+)+")
_PHONE_RE = re.compile(r"\+\d[\d ()\-]{7,}\d")
_TRANSFER_PARTNER_RE = re.compile(
    r"(?i)^(?:be[eé]rkez[oőö]\s+)?(?:[aá]tutal[aá]s|utal[aá]s|banki [aá]tutal[aá]s|transfer)\s*[:\-]\s*(.+)$"
)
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


def _kind(lines: list[str]) -> TxKind:
    low = " ".join(lines).lower()
    if re.search(r"d[ií]j|jutal[eé]k|\bfee\b|commission|\bcharge\b", low):
        return "fee"
    if re.search(r"kamat|interest", low):
        return "interest"
    if re.search(r"\batm\b|k[eé]szp[eé]nz|\bcash\b", low):
        return "cash"
    if re.search(r"beszed[eé]s|direct debit|csoportos", low):
        return "direct_debit"
    if re.search(r"[aá]tutal[aá]s|utal[aá]s|transfer", low):
        return "transfer"
    if re.search(r"k[aá]rtya|k[aá]rty[aá]s|\bcard\b|\bpos\b|v[aá]s[aá]rl[aá]s|purchase", low):
        return "card"
    return "other"


def _partner(lines: list[str]) -> str | None:
    for ln in lines:
        if m := _TRANSFER_PARTNER_RE.match(ln.strip()):
            return m.group(1).strip()
    return None


class GenericAdapter:
    bank_id = "generic"
    display_name = "Generic (unknown bank)"

    def matches(self, doc: ExtractedDocument) -> float:
        n = 0
        for ln in doc.lines:
            m = _LEAD_DATE_RE.match(ln)
            if m and parse_date(m.group(0)) and AMOUNT_RE.search(ln[m.end():]):
                n += 1
                if n >= 3:
                    return 0.05
        return 0.0

    # ---------------------------------------------------------------- context
    def _context(self, doc: ExtractedDocument) -> StatementContext:
        ctx = StatementContext(bank=self.bank_id)
        lines = doc.lines
        # header = everything before the first dated transaction-looking line / table header
        end = len(lines)
        for i, ln in enumerate(lines):
            low = ln.lower()
            if _LEAD_DATE_RE.match(ln) or (any(h in low for h in _DATE_HDR) and any(h in low for h in _AMOUNT_HDR)):
                end = i
                break
        header = lines[:end]
        for i, ln in enumerate(header):
            if m := _NAME_LABEL.match(ln.strip()):
                value = m.group(1).strip()
                if not value and i + 1 < len(header):
                    value = header[i + 1].strip()
                if value and not re.search(r"\d", value):
                    for v in _name_variants(value):
                        _add(ctx.holder_names, v)
                    # unlabeled address directly under the name
                    if i + 1 < len(header) and header[i + 1].strip() != value and _POSTCODE_RE.search(header[i + 1]) and not _ADDR_LABEL.match(header[i + 1].strip()):
                        _add(ctx.addresses, header[i + 1])
            if m := _ADDR_LABEL_VALUE.match(ln.strip()):
                _add(ctx.addresses, m.group(1))
        for ln in lines:
            for a in _HU_ACCOUNT_RE.findall(ln):
                _add(ctx.account_numbers, a)
                _add(ctx.account_numbers, a.replace("-", ""))
            for mm in _IBAN_RE.finditer(ln):
                iban = mm.group(0).strip()
                if re.search(r"\d{4}", iban):
                    _add(ctx.account_numbers, iban)
                    _add(ctx.account_numbers, iban.replace(" ", ""))
            for e in _EMAIL_RE.findall(ln):
                _add(ctx.other_secrets, e)
            for p in _PHONE_RE.findall(ln):
                _add(ctx.other_secrets, p)
            if m := _ID_RE.search(ln):
                _add(ctx.other_secrets, m.group(1))
            if m := _TAX_RE.search(ln):
                _add(ctx.other_secrets, m.group(1))
        for ln in header:
            if m := _CURRENCY_RE.search(ln):
                ctx.default_currency = m.group(1).upper()
                break
        return ctx

    # ------------------------------------------------------------------ parse
    def parse(self, doc: ExtractedDocument) -> tuple[StatementContext, list[RawTransaction]]:
        ctx = self._context(doc)
        txs = self._parse_words(doc, ctx.default_currency)
        if txs is None:
            txs = self._parse_lines(doc, ctx.default_currency)
        return ctx, txs

    @staticmethod
    def _header(row: list[Word]) -> dict | None:
        low = [w.text.lower().strip(":.") for w in row]
        date_i = next((i for i, t in enumerate(low) if t in _DATE_HDR), None)
        amt_i = next((i for i, t in enumerate(low) if t in _AMOUNT_HDR), None)
        if date_i is None or amt_i is None:
            return None
        bal_i = next((i for i, t in enumerate(low) if t in _BALANCE_HDR and i != amt_i), None)
        # description column starts at the second leftmost header word after the date column
        after = [w for w in row if w.x0 > row[date_i].x1 + 1 and w is not row[amt_i] and (bal_i is None or w is not row[bal_i])]
        desc_left = min((w.x0 for w in after if w.x0 < row[amt_i].x0), default=row[date_i].x1 + 20)
        cols = {
            "desc_left": desc_left,
            "amt_x1": row[amt_i].x1,
            "num_left": row[amt_i].x0 - 25,
        }
        if bal_i is not None:
            cols["bal_x1"] = row[bal_i].x1
            cols["split"] = (row[amt_i].x1 + row[bal_i].x1) / 2
        return cols

    def _parse_words(self, doc: ExtractedDocument, currency: str) -> list[RawTransaction] | None:
        out: list[RawTransaction] = []
        cols: dict | None = None
        seen_header = False
        cur: dict | None = None

        def flush() -> None:
            nonlocal cur
            if cur:
                lines = cur["lines"]
                out.append(RawTransaction(
                    booking_date=cur["date"], amount=cur["amount"], currency=currency,
                    description=" | ".join(lines), counterparty=_partner(lines), kind=_kind(lines),
                ))
            cur = None

        for page in doc.pages:
            flush()
            prev_bottom: float | None = None
            for row in group_words_into_rows(page.words):
                top, bottom = min(w.top for w in row), max(w.bottom for w in row)
                gap = None if prev_bottom is None else top - prev_bottom
                prev_bottom = bottom
                if hdr := self._header(row):
                    flush()
                    cols, seen_header = hdr, True
                    continue
                if cols is None:
                    continue
                date_words = [w for w in row if w.x0 < cols["desc_left"] - 2]
                desc_words = [w for w in row if cols["desc_left"] - 2 <= w.x0 < cols["num_left"]]
                num_words = [w for w in row if w.x0 >= cols["num_left"]]
                desc = " ".join(w.text for w in desc_words)
                text = " ".join(w.text for w in row)
                d: date | None = parse_date(" ".join(w.text for w in date_words)) if date_words else None
                if d:
                    flush()
                    if _SKIP_RE.search(desc):
                        continue
                    if "split" in cols:
                        amt_tokens = [w.text for w in num_words if w.x1 <= cols["split"]]
                    else:
                        amt_tokens = [w.text for w in num_words]
                    amount: Decimal | None = parse_amount(" ".join(amt_tokens)) if amt_tokens else None
                    if amount is None:
                        continue
                    cur = {"date": d, "amount": amount, "lines": [desc] if desc else []}
                elif cur and desc_words and not num_words and not date_words:
                    if _SKIP_RE.search(desc) or _FOOTER_RE.match(desc) or gap is None or gap > _MAX_GAP:
                        flush()
                    else:
                        cur["lines"].append(desc)
                else:
                    flush()
                    _ = text
            flush()
        return out if seen_header else None

    def _parse_lines(self, doc: ExtractedDocument, currency: str) -> list[RawTransaction]:
        out: list[RawTransaction] = []
        has_balance_col = any(
            any(h in ln.lower() for h in _BALANCE_HDR) and any(h in ln.lower() for h in _DATE_HDR + _AMOUNT_HDR)
            for ln in doc.lines
        )
        cur: dict | None = None

        def flush() -> None:
            nonlocal cur
            if cur:
                lines = cur["lines"]
                out.append(RawTransaction(
                    booking_date=cur["date"], amount=cur["amount"], currency=currency,
                    description=" | ".join(lines), counterparty=_partner(lines), kind=_kind(lines),
                ))
            cur = None

        for ln in doc.lines:
            m = _LEAD_DATE_RE.match(ln)
            d = parse_date(m.group(0)) if m else None
            if d and m:
                flush()
                rest = ln[m.end():].strip()
                found = [mm for mm in AMOUNT_RE.finditer(rest)]
                if _SKIP_RE.search(rest) or not found:
                    continue
                idx = -2 if (has_balance_col and len(found) >= 2) else -1
                chosen = found[idx]
                amount = parse_amount(chosen.group(0))
                if amount is None:
                    continue
                desc = rest[: chosen.start()].strip()
                cur = {"date": d, "amount": amount, "lines": [desc] if desc else []}
            elif cur:
                if _SKIP_RE.search(ln) or _FOOTER_RE.match(ln.strip()):
                    flush()
                else:
                    cur["lines"].append(ln.strip())
        flush()
        return out
