"""Shared helpers for adapters: amounts and dates as printed on statements."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, InvalidOperation

_MINUS = "-−–"  # hyphen, unicode minus, en dash
_SPACES = "    '"

AMOUNT_RE = re.compile(
    r"(?<![\w.,])[+" + _MINUS + r"]?\s?\d{1,3}(?:[" + _SPACES + r".,]\d{3})*(?:[.,]\d{1,2})?(?:\s?[" + _MINUS + r"])?(?![\w])"
)


def parse_amount(text: str, style: str = "auto") -> Decimal | None:
    """Parse an amount string into a signed Decimal.

    style: "hu"  -> "1 234 567,89" / "1.234.567,89" / "-12 345"
           "en"  -> "1,234,567.89" / "-12,345.00"
           "auto"-> decide by the last separator.
    Handles leading or trailing minus, "+" sign, currency codes/symbols and "Ft".
    Returns None if no number is found.
    """
    s = text.strip()
    s = re.sub(r"(?i)\b(HUF|EUR|USD|GBP|CHF|Ft|forint)\b|[€$£]", "", s).strip()
    if not s:
        return None
    negative = False
    if s and s[0] in _MINUS:
        negative, s = True, s[1:].strip()
    elif s.startswith("+"):
        s = s[1:].strip()
    if s and s[-1] in _MINUS:
        negative, s = True, s[:-1].strip()
    for ch in _SPACES:
        s = s.replace(ch, "")
    if not s or not re.fullmatch(r"[\d.,]+", s):
        return None

    if style == "auto":
        last_dot, last_comma = s.rfind("."), s.rfind(",")
        last = max(last_dot, last_comma)
        if last == -1:
            style = "hu"
        else:
            decimals = len(s) - last - 1
            sep = s[last]
            if sep == "," and (decimals in (1, 2) or last_dot != -1):
                style = "hu"
            elif sep == "." and (decimals in (1, 2) or last_comma != -1):
                style = "en"
            else:  # one separator followed by exactly 3 digits: thousands separator
                style = "hu" if sep == "." else "en"

    if style == "hu":
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(",", "")
    try:
        value = Decimal(s)
    except InvalidOperation:
        return None
    return -value if negative else value


_HU_MONTHS = {
    "jan": 1, "febr": 2, "feb": 2, "márc": 3, "marc": 3, "ápr": 4, "apr": 4, "máj": 5, "maj": 5,
    "jún": 6, "jun": 6, "júl": 7, "jul": 7, "aug": 8, "szept": 9, "szep": 9, "okt": 10,
    "nov": 11, "dec": 12,
}
_EN_MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6, "jul": 7, "aug": 8,
    "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
}

_NUMERIC_DATE_RES = [
    # 2026.11.03  2026.11.03.  2026-11-03  2026/11/03  2026. 11. 03.
    (re.compile(r"\b(\d{4})\s?[.\-/]\s?(\d{1,2})\s?[.\-/]\s?(\d{1,2})\.?(?!\d)"), "ymd"),
    # 03.11.2026  03/11/2026 (day first: EU convention)
    (re.compile(r"\b(\d{1,2})[.\-/](\d{1,2})[.\-/](\d{4})\b"), "dmy"),
]
_WORD_DATE_RES = [
    # 3 Nov 2026 / 03 November 2026
    re.compile(r"\b(\d{1,2})\s+([A-Za-z]{3,9})\.?,?\s+(\d{4})\b"),
    # Nov 3, 2026
    re.compile(r"\b([A-Za-z]{3,9})\.?\s+(\d{1,2}),?\s+(\d{4})\b"),
    # 2026. november 3.
    re.compile(r"\b(\d{4})\.\s*([A-Za-záéíóöőúüű]{3,10})\.?\s+(\d{1,2})\.?"),
]


def _month(name: str) -> int | None:
    n = name.lower().rstrip(".")
    for table in (_EN_MONTHS, _HU_MONTHS):
        for key, val in table.items():
            if n.startswith(key):
                return val
    return None


def _safe_date(y: int, m: int, d: int) -> date | None:
    try:
        return date(y, m, d)
    except ValueError:
        return None


def parse_date(text: str) -> date | None:
    """Find and parse the first date in ``text``. Returns None if there is none."""
    for rx, order in _NUMERIC_DATE_RES:
        m = rx.search(text)
        if m:
            a, b, c = (int(x) for x in m.groups())
            got = _safe_date(a, b, c) if order == "ymd" else _safe_date(c, b, a)
            if got:
                return got
    for i, rx in enumerate(_WORD_DATE_RES):
        m = rx.search(text)
        if not m:
            continue
        g = m.groups()
        if i == 0:
            mon = _month(g[1])
            got = _safe_date(int(g[2]), mon, int(g[0])) if mon else None
        elif i == 1:
            mon = _month(g[0])
            got = _safe_date(int(g[2]), mon, int(g[1])) if mon else None
        else:
            mon = _month(g[1])
            got = _safe_date(int(g[0]), mon, int(g[2])) if mon else None
        if got:
            return got
    return None


def find_amounts(text: str) -> list[str]:
    """Return every amount-looking token in ``text`` (as strings, left to right)."""
    return [m.group(0).strip() for m in AMOUNT_RE.finditer(text)]
