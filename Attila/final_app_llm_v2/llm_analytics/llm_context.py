"""Builds the compact, PII-safe Personal Pattern Briefing & targeted evidence for Gemini."""

from __future__ import annotations

import re
from datetime import date, timedelta
from pathlib import Path
from unicodedata import combining, normalize

from .analytics_engine import AnalyticsSnapshot, DailyPattern
from .readers import ReceiptItemRecord, ReceiptRecord, load_finance_observations_with_source, load_receipts

_STOPWORDS = frozenset({
    "and", "the", "for", "are", "any", "did", "how", "was", "were", "can", "could", "should",
    "you", "our", "all", "day", "days", "yes", "not", "but", "there", "here", "does", "have",
    "what", "when", "where", "which", "much", "many", "spend", "spent", "spending",
    "money", "this", "that", "with", "from", "about", "last", "week", "month",
    "year", "today", "tomorrow", "yesterday", "sleep", "steps", "health", "calendar",
    "schedule", "free", "time", "deals", "cheaper", "find", "show", "tell", "give",
    "your", "mine", "more", "less", "than", "between", "link", "pattern", "habits",
    "hogy", "van", "egy", "meg", "nem", "mennyit", "koltottem", "mult", "heten",
    "honapban", "vasaroltam", "mikor", "vettem", "vetel", "napon", "tetel", "tetelek",
    "nyugta", "nyugtan", "nyugtak", "datum", "datuma", "ezen", "ennek", "elotti",
    "mit", "milyen", "melyik", "volt", "kerlek", "pontosan",
    "tegnap", "receipt", "receipts", "purchase", "bought",
})

_MONTH_MAP = {
    "january": 1, "jan": 1, "januar": 1,
    "february": 2, "feb": 2, "februar": 2,
    "march": 3, "mar": 3, "marcius": 3,
    "april": 4, "apr": 4, "aprilis": 4,
    "may": 5, "majus": 5,
    "june": 6, "jun": 6, "junius": 6,
    "july": 7, "jul": 7, "julius": 7,
    "august": 8, "aug": 8, "augusztus": 8,
    "september": 9, "sep": 9, "sept": 9, "szeptember": 9,
    "october": 10, "oct": 10, "oktober": 10,
    "november": 11, "nov": 11,
    "december": 12, "dec": 12,
}
_MONTH_WORDS = "|".join(sorted(_MONTH_MAP, key=len, reverse=True))
_NAMED_DATE = re.compile(
    rf"\b(?:(?P<year>\d{{4}})[./-]\s*)?(?P<month>{_MONTH_WORDS})[.\s]+(?P<day>\d{{1,2}})\b"
)
_NUMERIC_DATE = re.compile(r"\b(\d{4})[.\/-]\s*(\d{1,2})[.\/-]\s*(\d{1,2})\b")
_BEER_QUERY_WORDS = frozenset({"sor", "sort", "sorok", "soroket", "beer", "beers"})
_BEER_ITEM_WORDS = _BEER_QUERY_WORDS | {
    "dreher", "borsodi", "soproni", "heineken", "kozel", "pilsner", "budweiser",
    "guinness", "carlsberg", "artois", "kobanyai",
}


def _plain(text: str) -> str:
    return "".join(char for char in normalize("NFKD", text.casefold()) if not combining(char))


def _words(text: str) -> set[str]:
    return set(re.findall(r"[^\W\d_]{3,}", _plain(text)))


def _receipt_lines(receipt: ReceiptRecord, items: tuple[ReceiptItemRecord, ...], limit: int) -> list[str]:
    day = receipt.day.isoformat() if receipt.day else "unknown purchase date"
    merchant = " ".join(receipt.merchant.split())
    total = f"{receipt.total:g} {receipt.currency}" if receipt.total is not None else "unknown receipt total"
    lines = [f"- Receipt | {day} | {merchant} | {total}"]
    for item in items[:limit]:
        quantity = f" ×{item.quantity:g}" if item.quantity is not None else ""
        if item.line_total is not None:
            price = f"{item.line_total:g} {receipt.currency}"
        elif item.unit_price is not None:
            price = f"{item.unit_price:g} {receipt.currency} per unit"
        else:
            price = "unknown price"
        name = " ".join(item.name.split())
        lines.append(f"  - {name}{quantity} | {price}")
    if len(items) > limit:
        lines.append(f"  - {len(items) - limit} additional items omitted.")
    return lines


def _fmt_totals(totals: dict[str, float]) -> str:
    if not totals:
        return "no recorded spending"
    parts = []
    for cur, amt in totals.items():
        if cur == "HUF":
            parts.append(f"{round(amt):,} HUF")
        else:
            parts.append(f"{amt:,.2f} {cur}")
    return ", ".join(parts)


def _fmt_daily_row(r: DailyPattern) -> str:
    spend_parts = []
    if r.spend_huf > 0:
        spend_parts.append(f"{round(r.spend_huf):,} HUF")
    if r.spend_eur > 0:
        spend_parts.append(f"{r.spend_eur:.2f} EUR")
    if r.spend_usd > 0:
        spend_parts.append(f"{r.spend_usd:.2f} USD")
    if spend_parts:
        merch = f" ({', '.join(r.top_merchants[:2])})" if r.top_merchants else ""
        spend_str = "+".join(spend_parts) + merch
    elif r.has_finance_data:
        spend_str = "0"
    else:
        spend_str = "no data"

    busy_str = f"{r.busy_minutes / 60:.1f}h" if r.has_calendar_data else "no data"
    steps_str = f"{r.steps:,}" if r.steps is not None else "no reading"
    sleep_str = f"{r.sleep_hours:.1f}h" if r.sleep_hours is not None else "no reading"
    ex_str = f"{r.exercise_minutes}m" if r.exercise_minutes is not None else "no reading"
    return (
        f"{r.day.isoformat()} ({r.weekday}) | spend={spend_str} | "
        f"busy={busy_str} | steps={steps_str} | sleep={sleep_str} | ex={ex_str}"
    )


def find_targeted_evidence(
    storage_root: Path,
    user_prompt: str,
    *,
    max_rows: int = 20,
    include_sample: bool = True,
    receipts: tuple[ReceiptRecord, ...] | None = None,
    as_of: date | None = None,
) -> str:
    """Match merchant names, statement dates and item lines from their original receipts."""
    prompt_words = _words(user_prompt)
    tokens = prompt_words - _STOPWORDS - _MONTH_MAP.keys()
    mentioned_months = {_MONTH_MAP[word] for word in prompt_words & _MONTH_MAP.keys()}
    normalized_prompt = _plain(user_prompt)
    numeric = _NUMERIC_DATE.search(normalized_prompt)
    named = _NAMED_DATE.search(normalized_prompt)
    year = month = day = None
    if numeric:
        year, month, day = map(int, numeric.groups())
    elif named:
        year = int(named["year"]) if named["year"] else None
        month, day = _MONTH_MAP[named["month"]], int(named["day"])
    elif as_of and prompt_words & {"tegnap", "yesterday"}:
        yesterday = as_of - timedelta(days=1)
        year, month, day = yesterday.year, yesterday.month, yesterday.day
    if max_rows < 1 or (not tokens and not mentioned_months and day is None):
        return ""

    def in_date_scope(value: date | None) -> bool:
        if day is not None:
            return bool(value and value.month == month and value.day == day and (year is None or value.year == year))
        return not mentioned_months or bool(value and value.month in mentioned_months)

    transactions, source = load_finance_observations_with_source(storage_root, include_sample=include_sample)
    matched_txs = [
        tx for tx in transactions
        if tx.is_completed_outflow and in_date_scope(tx.day)
        and (not tokens or tokens.intersection(_words(tx.merchant)))
    ]
    lines: list[str] = []
    if matched_txs:
        source_label = "sample statement" if source == "sample" else "imported statement"
        total_by_cur: dict[str, float] = {}
        for tx in matched_txs:
            total_by_cur[tx.currency] = round(total_by_cur.get(tx.currency, 0.0) + tx.amount_major, 2)
        lines.append(
            f"Matched {source_label} transactions ({len(matched_txs)} rows, total {_fmt_totals(total_by_cur)}):"
        )
        for tx in matched_txs[-max_rows:]:
            amt = f"{round(tx.amount_major):,} HUF" if tx.currency == "HUF" else f"{tx.amount_major:.2f} {tx.currency}"
            lines.append(f"  - {tx.day.isoformat()} | {tx.merchant} | {amt}")
    if receipts is None:
        receipts = tuple(load_receipts(storage_root))
    beer_query = bool(tokens & _BEER_QUERY_WORDS)
    if beer_query:
        item_tokens = _BEER_ITEM_WORDS
    else:
        item_tokens = tokens
    remaining = max_rows
    receipt_lines: list[str] = []
    for receipt in reversed(receipts):
        if not in_date_scope(receipt.day):
            continue
        if not beer_query and (not tokens or tokens & _words(receipt.merchant)):
            matched_items = receipt.items
        else:
            matched_items = tuple(item for item in receipt.items if item_tokens & _words(item.name))
            if not matched_items:
                continue
        receipt_lines.extend(_receipt_lines(receipt, matched_items, remaining))
        remaining -= max(1, len(matched_items))
        if remaining <= 0:
            break
    if receipt_lines:
        lines.extend(["Matched saved receipts (each item belongs only to its receipt above):", *receipt_lines])

    if not lines:
        return ""
    return "TARGETED QUERY MATCHES (exact local rows):\n" + "\n".join(lines)


def build_llm_briefing(
    snapshot: AnalyticsSnapshot,
    *,
    user_prompt: str = "",
    storage_root: Path | None = None,
    recent_days: int = 14,
    include_sample: bool = True,
) -> str:
    """Format a compact, privacy-safe, deterministic briefing for Gemini's system_instruction."""
    window_end = snapshot.analysis_window_end or snapshot.as_of
    window_note = f" (ending {window_end.isoformat()})" if window_end != snapshot.as_of else ""
    range_str = (
        f"{snapshot.finance_date_range[0].isoformat()} to {snapshot.finance_date_range[1].isoformat()}"
        if snapshot.finance_date_range
        else "none"
    )
    source_tag = (
        " [sample data]"
        if snapshot.finance_source == "sample"
        else " [personal statements]"
        if snapshot.finance_source == "personal"
        else ""
    )
    history_source = f"statement data{source_tag}" if snapshot.total_purchases else "saved receipts"
    lines: list[str] = [
        "[WARREN LOCAL ANALYTICS — COMPUTED BY PYTHON ON DEVICE]",
        (
            "Rules for using this data: Cite only the numbers below. Never invent transactions or readings. "
            "Treat 'no reading' / 'no data' as missing (never as zero). "
            "If Finance is marked [sample data], use those sample transactions directly to answer the user's question "
            "and note briefly that they come from the sample dataset. "
            "For a receipt item, use only the purchase date, merchant and price under the same saved receipt. "
            "An unknown purchase date is missing. Never derive it from a statement transaction or a daily total. "
            "Prefer current saved receipt records over earlier chat replies. "
            "Daily spending can include saved receipt totals and does not establish a bank transaction. "
            "When a correlation says 'insufficient sample', do NOT claim a reliable trend."
        ),
        (
            f"Today: {snapshot.as_of.isoformat()} | Coverage: "
            f"Finance={snapshot.finance_days_covered}d ({snapshot.total_purchases} purchases{source_tag}, range {range_str}), "
            f"Receipts={snapshot.receipt_count}, "
            f"Calendar={snapshot.calendar_event_count} events, "
            f"Health={snapshot.health_days_covered}d"
        ),
        "",
        "SPENDING SUMMARY (FULL HISTORY AND RECENT TOTALS):",
        f"- Full history from {history_source} ({range_str}): {_fmt_totals(snapshot.spend_all_time or {})}",
        f"- Latest 7 days{window_note}: {_fmt_totals(snapshot.spend_7d)}",
        f"- Latest 30 days{window_note}: {_fmt_totals(snapshot.spend_30d)}",
    ]

    if snapshot.monthly_totals:
        count_label = "transactions" if snapshot.total_purchases else "receipts"
        month_parts = [f"{ym}: {_fmt_totals(tots)} ({cnt} {count_label})" for ym, tots, cnt in snapshot.monthly_totals]
        lines.append(f"- Monthly breakdown: {' | '.join(month_parts)}")

    merchants_to_show = snapshot.top_merchants_all_time or snapshot.top_merchants_30d
    if merchants_to_show:
        top_m = ", ".join(
            f"{m} ({round(tot):,} HUF, {cnt}x)" if cur == "HUF" else f"{m} ({tot:.2f} {cur}, {cnt}x)"
            for m, tot, cnt, cur in merchants_to_show
        )
        lines.append(f"- Top merchants from {history_source}: {top_m}")

    if snapshot.frequent_receipt_items:
        top_i = ", ".join(f"{name} ({cnt}x)" for name, cnt in snapshot.frequent_receipt_items[:6])
        lines.append(f"- Frequent receipt items (counts across receipts): {top_i}")

    if snapshot.receipt_records:
        # Keep follow-up context useful even if the latest message only asks for clarification.
        recent_receipts = sorted(reversed(snapshot.receipt_records), key=lambda r: r.day or date.min, reverse=True)[:4]
        lines.extend(["", "RECENT SAVED RECEIPTS (purchase details from each receipt):"])
        for receipt in recent_receipts:
            lines.extend(_receipt_lines(receipt, receipt.items, limit=8))

    if snapshot.correlations:
        lines.append("")
        lines.append("HABIT & CORRELATION CHECKS (exact Python comparisons):")
        for corr in snapshot.correlations:
            lines.append(f"- {corr.summary}")

    if any(u.event_count > 0 for u in snapshot.upcoming_days):
        lines.append("")
        lines.append("UPCOMING SCHEDULE:")
        for u in snapshot.upcoming_days[:4]:
            hl = f" [{', '.join(u.highlights)}]" if u.highlights else ""
            lines.append(
                f"- {u.day.isoformat()} ({u.weekday}): {u.event_count} events ({u.busy_minutes / 60:.1f}h busy) · "
                f"Best free window: {u.best_free_window}{hl}"
            )

    recent_slice = snapshot.daily_patterns[-max(1, recent_days):]
    if recent_slice:
        lines.append("")
        lines.append(f"RECENT DAILY TOTALS (statement or receipt spending, last {len(recent_slice)}d, newest first):")
        for r in reversed(recent_slice):
            lines.append(_fmt_daily_row(r))

    if user_prompt and storage_root is not None:
        targeted = find_targeted_evidence(
            storage_root, user_prompt, include_sample=include_sample,
            receipts=snapshot.receipt_records, as_of=snapshot.as_of,
        )
        if targeted:
            lines.extend(["", targeted])

    return "\n".join(lines)
