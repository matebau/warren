"""Builds the compact, PII-safe Personal Pattern Briefing & targeted evidence for Gemini."""

from __future__ import annotations

import re
from pathlib import Path

from .analytics_engine import AnalyticsSnapshot, DailyPattern
from .readers import load_finance_observations, load_receipts

_STOPWORDS = frozenset({
    "and", "the", "for", "are", "any", "did", "how", "was", "were", "can", "could", "should",
    "you", "our", "all", "day", "days", "yes", "not", "but", "there", "here", "does", "have",
    "what", "when", "where", "which", "much", "many", "spend", "spent", "spending",
    "money", "this", "that", "with", "from", "about", "last", "week", "month",
    "year", "today", "tomorrow", "yesterday", "sleep", "steps", "health", "calendar",
    "schedule", "free", "time", "deals", "cheaper", "find", "show", "tell", "give",
    "your", "mine", "more", "less", "than", "between", "link", "pattern", "habits",
    "hogy", "van", "egy", "meg", "nem", "mennyit", "koltottem", "mult", "heten",
    "honapban", "vasaroltam", "mikor",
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
) -> str:
    """Match specific merchant names, receipt items, or months mentioned in `user_prompt`."""
    prompt_lower = user_prompt.lower()
    tokens = [
        tok for tok in re.findall(r"[a-zA-Z0-9áéíóöőúüűÁÉÍÓÖŐÚÜŰ]{3,}", prompt_lower)
        if tok not in _STOPWORDS
    ]
    mentioned_months = {m for word, m in _MONTH_MAP.items() if re.search(rf"\b{re.escape(word)}\b", prompt_lower)}
    if not tokens and not mentioned_months:
        return ""

    outflows = [
        tx for tx in load_finance_observations(storage_root, include_sample=include_sample)
        if tx.is_completed_outflow
    ]
    receipts = load_receipts(storage_root)

    matched_txs = []
    for tx in outflows:
        m_low = tx.merchant.lower()
        tok_hit = any(tok in m_low for tok in tokens)
        month_hit = tx.day.month in mentioned_months
        if tok_hit or (month_hit and not tokens):
            matched_txs.append(tx)
        elif tok_hit and month_hit:
            matched_txs.append(tx)

    # If both a merchant token AND a month were mentioned, narrow to both
    if tokens and mentioned_months:
        both = [tx for tx in matched_txs if tx.day.month in mentioned_months and any(tok in tx.merchant.lower() for tok in tokens)]
        if both:
            matched_txs = both

    matched_items: list[str] = []
    for rec in receipts:
        rec_merch_low = rec.merchant.lower()
        for it in rec.items:
            it_low = it.name.lower()
            if any(tok in it_low or tok in rec_merch_low for tok in tokens):
                price_str = f"{it.line_total:g} {rec.currency}" if it.line_total is not None else "price n/a"
                d_str = rec.day.isoformat() if rec.day else "unknown date"
                matched_items.append(f"{d_str} | {rec.merchant} | {it.name} ({price_str})")

    lines: list[str] = []
    if matched_txs:
        total_by_cur: dict[str, float] = {}
        for tx in matched_txs:
            total_by_cur[tx.currency] = round(total_by_cur.get(tx.currency, 0.0) + tx.amount_major, 2)
        lines.append(
            f"Matched transactions ({len(matched_txs)} rows, total {_fmt_totals(total_by_cur)}):"
        )
        for tx in matched_txs[-max_rows:]:
            amt = f"{round(tx.amount_major):,} HUF" if tx.currency == "HUF" else f"{tx.amount_major:.2f} {tx.currency}"
            lines.append(f"  - {tx.day.isoformat()} | {tx.merchant} | {amt}")
    if matched_items:
        lines.append(f"Matched receipt items ({len(matched_items)} rows):")
        for entry in matched_items[-max_rows:]:
            lines.append(f"  - {entry}")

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
    lines: list[str] = [
        "[WARREN LOCAL ANALYTICS — COMPUTED BY PYTHON ON DEVICE]",
        (
            "Rules for using this data: Cite only the numbers below. Never invent transactions or readings. "
            "Treat 'no reading' / 'no data' as missing (never as zero). "
            "If Finance is marked [sample data], use those sample transactions directly to answer the user's question "
            "and note briefly that they come from the sample dataset. "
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
        "SPENDING SUMMARY (FULL HISTORY + RECENT WINDOWS):",
        f"- All imported data ({range_str}): {_fmt_totals(snapshot.spend_all_time or {})}",
        f"- Latest 7 days{window_note}: {_fmt_totals(snapshot.spend_7d)}",
        f"- Latest 30 days{window_note}: {_fmt_totals(snapshot.spend_30d)}",
    ]

    if snapshot.monthly_totals:
        month_parts = [f"{ym}: {_fmt_totals(tots)} ({cnt} tx)" for ym, tots, cnt in snapshot.monthly_totals]
        lines.append(f"- Monthly breakdown: {' | '.join(month_parts)}")

    merchants_to_show = snapshot.top_merchants_all_time or snapshot.top_merchants_30d
    if merchants_to_show:
        top_m = ", ".join(
            f"{m} ({round(tot):,} HUF, {cnt}x)" if cur == "HUF" else f"{m} ({tot:.2f} {cur}, {cnt}x)"
            for m, tot, cnt, cur in merchants_to_show
        )
        lines.append(f"- Top merchants (all imported): {top_m}")

    if snapshot.frequent_receipt_items:
        top_i = ", ".join(f"{name} ({cnt}x)" for name, cnt in snapshot.frequent_receipt_items[:6])
        lines.append(f"- Frequent receipt items: {top_i}")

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
        lines.append(f"RECENT ALIGNED DAYS (last {len(recent_slice)}d, newest first):")
        for r in reversed(recent_slice):
            lines.append(_fmt_daily_row(r))

    if user_prompt and storage_root is not None:
        targeted = find_targeted_evidence(storage_root, user_prompt, include_sample=include_sample)
        if targeted:
            lines.append("")
            lines.append(targeted)

    return "\n".join(lines)
