"""Deterministic daily feature table (analytics.sqlite3) & habit correlation engine."""

from __future__ import annotations

import json
import sqlite3
from collections import Counter, defaultdict
from contextlib import closing
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

from .readers import (
    CalendarRecord,
    FinanceTx,
    ReceiptRecord,
    compute_free_windows,
    load_calendar_events,
    load_finance_observations_with_source,
    load_health_days,
    load_receipts,
)

MIN_CORRELATION_GROUP_N = 5


@dataclass(frozen=True, slots=True)
class DailyPattern:
    day: date
    weekday: str
    is_weekend: bool
    spend_huf: float
    spend_eur: float
    spend_usd: float
    tx_count: int
    has_finance_data: bool
    top_merchants: tuple[str, ...]
    receipt_count: int
    receipt_items: tuple[str, ...]
    busy_minutes: int
    event_count: int
    longest_free_minutes: int
    is_heavy_day: bool
    has_calendar_data: bool
    steps: int | None
    sleep_hours: float | None
    exercise_minutes: int | None


@dataclass(frozen=True, slots=True)
class CorrelationFinding:
    key: str
    label: str
    group_a_label: str
    group_a_avg: float | None
    group_a_n: int
    group_b_label: str
    group_b_avg: float | None
    group_b_n: int
    currency: str
    sufficient: bool
    summary: str


@dataclass(frozen=True, slots=True)
class UpcomingDayOutlook:
    day: date
    weekday: str
    event_count: int
    busy_minutes: int
    best_free_window: str
    highlights: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class AnalyticsSnapshot:
    as_of: date
    primary_currency: str
    finance_days_covered: int
    total_purchases: int
    receipt_count: int
    calendar_event_count: int
    health_days_covered: int
    spend_7d: dict[str, float]
    spend_30d: dict[str, float]
    top_merchants_30d: tuple[tuple[str, float, int, str], ...]  # (merchant, total, count, currency)
    frequent_receipt_items: tuple[tuple[str, int], ...]
    correlations: tuple[CorrelationFinding, ...]
    upcoming_days: tuple[UpcomingDayOutlook, ...]
    daily_patterns: tuple[DailyPattern, ...]  # Chronological (oldest -> newest)
    analytics_db_path: Path | None = None
    spend_all_time: dict[str, float] = None  # type: ignore[assignment]
    finance_date_range: tuple[date, date] | None = None
    analysis_window_end: date | None = None
    monthly_totals: tuple[tuple[str, dict[str, float], int], ...] = ()
    top_merchants_all_time: tuple[tuple[str, float, int, str], ...] = ()
    finance_source: str = "none"
    receipt_records: tuple[ReceiptRecord, ...] = ()


def _day_spend(row: DailyPattern, currency: str) -> float:
    if currency == "EUR":
        return row.spend_eur
    if currency == "USD":
        return row.spend_usd
    return row.spend_huf


def _fmt_money(amount: float, currency: str) -> str:
    if currency == "HUF":
        return f"{round(amount):,} HUF"
    return f"{amount:,.2f} {currency}"


def _compare_groups(
    *,
    key: str,
    label: str,
    group_a_label: str,
    group_a_vals: list[float],
    group_b_label: str,
    group_b_vals: list[float],
    currency: str,
    min_n: int = MIN_CORRELATION_GROUP_N,
) -> CorrelationFinding:
    na, nb = len(group_a_vals), len(group_b_vals)
    avg_a = (sum(group_a_vals) / na) if na else None
    avg_b = (sum(group_b_vals) / nb) if nb else None
    sufficient = na >= min_n and nb >= min_n
    if not sufficient:
        summary = (
            f"{label}: insufficient sample ({group_a_label} n={na}d, {group_b_label} n={nb}d; "
            f"need n>={min_n} per group — do not claim a reliable trend)."
        )
    else:
        assert avg_a is not None and avg_b is not None
        diff_pct = ((avg_a - avg_b) / avg_b * 100.0) if avg_b > 0 else 0.0
        direction = "higher" if avg_a >= avg_b else "lower"
        summary = (
            f"{label}: {group_a_label} avg {_fmt_money(avg_a, currency)}/day (n={na}d) vs "
            f"{group_b_label} avg {_fmt_money(avg_b, currency)}/day (n={nb}d) "
            f"({abs(diff_pct):.0f}% {direction})."
        )
    return CorrelationFinding(
        key=key,
        label=label,
        group_a_label=group_a_label,
        group_a_avg=avg_a,
        group_a_n=na,
        group_b_label=group_b_label,
        group_b_avg=avg_b,
        group_b_n=nb,
        currency=currency,
        sufficient=sufficient,
        summary=summary,
    )


def _persist_daily_patterns(db_path: Path, rows: list[DailyPattern]) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(db_path)) as db, db:
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS daily_patterns (
                day TEXT PRIMARY KEY,
                weekday TEXT NOT NULL,
                is_weekend INTEGER NOT NULL,
                spend_huf REAL NOT NULL,
                spend_eur REAL NOT NULL,
                spend_usd REAL NOT NULL,
                tx_count INTEGER NOT NULL,
                has_finance_data INTEGER NOT NULL,
                top_merchants_json TEXT NOT NULL,
                receipt_count INTEGER NOT NULL,
                receipt_items_json TEXT NOT NULL,
                busy_minutes INTEGER NOT NULL,
                event_count INTEGER NOT NULL,
                longest_free_minutes INTEGER NOT NULL,
                is_heavy_day INTEGER NOT NULL,
                has_calendar_data INTEGER NOT NULL,
                steps INTEGER,
                sleep_hours REAL,
                exercise_minutes INTEGER
            )
            """
        )
        db.execute("DELETE FROM daily_patterns")
        db.executemany(
            """
            INSERT INTO daily_patterns VALUES (
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
            )
            """,
            [
                (
                    r.day.isoformat(),
                    r.weekday,
                    1 if r.is_weekend else 0,
                    r.spend_huf,
                    r.spend_eur,
                    r.spend_usd,
                    r.tx_count,
                    1 if r.has_finance_data else 0,
                    json.dumps(list(r.top_merchants), ensure_ascii=False),
                    r.receipt_count,
                    json.dumps(list(r.receipt_items), ensure_ascii=False),
                    r.busy_minutes,
                    r.event_count,
                    r.longest_free_minutes,
                    1 if r.is_heavy_day else 0,
                    1 if r.has_calendar_data else 0,
                    r.steps,
                    r.sleep_hours,
                    r.exercise_minutes,
                )
                for r in rows
            ],
        )


def build_analytics_snapshot(
    storage_root: Path,
    *,
    as_of: date | None = None,
    lookback_days: int = 365,
    persist_cache: bool = True,
    include_sample: bool = True,
) -> AnalyticsSnapshot:
    """Join all 4 local stores by YYYY-MM-DD across full history, cache into analytics.sqlite3, and compute stats."""
    finance_rows, finance_source = load_finance_observations_with_source(
        storage_root, include_sample=include_sample
    )
    receipts = load_receipts(storage_root)
    cal_events = load_calendar_events(storage_root)
    health_by_day = load_health_days(storage_root, include_sample=include_sample)

    outflows = [tx for tx in finance_rows if tx.is_completed_outflow]

    # Device date vs smart data anchor (so statements outside [today-30d, today] are NEVER invisible!)
    device_today = as_of or date.today()
    finance_min_day = min((tx.day for tx in finance_rows), default=None)
    finance_max_day = max((tx.day for tx in finance_rows), default=None)
    receipt_days = [r.day for r in receipts if r.day is not None]
    latest_spend_day = max(
        [d for d in (finance_max_day, max(receipt_days, default=None)) if d is not None],
        default=None,
    )
    earliest_spend_day = min(
        [d for d in (finance_min_day, min(receipt_days, default=None)) if d is not None],
        default=None,
    )
    recent_30_cutoff = device_today - timedelta(days=29)
    has_recent_spend = any(recent_30_cutoff <= tx.day <= device_today for tx in outflows) or any(
        recent_30_cutoff <= d <= device_today for d in receipt_days
    )
    ref_day = device_today if (has_recent_spend or latest_spend_day is None) else latest_spend_day

    # Span full imported history (capped at lookback_days so SQLite stays fast)
    if earliest_spend_day is not None and earliest_spend_day < ref_day:
        span_days = min(max(lookback_days, 90), (ref_day - earliest_spend_day).days + 1)
    else:
        span_days = max(1, min(lookback_days, 90))
    start_day = ref_day - timedelta(days=span_days - 1)

    tx_by_day: dict[date, list[FinanceTx]] = defaultdict(list)
    currency_totals: Counter[str] = Counter()
    for tx in outflows:
        tx_by_day[tx.day].append(tx)
        currency_totals[tx.currency] += tx.amount_major

    receipts_by_day: dict[date, list[ReceiptRecord]] = defaultdict(list)
    for rec in receipts:
        if rec.day is not None:
            receipts_by_day[rec.day].append(rec)
            if rec.total is not None and not finance_rows:
                currency_totals[rec.currency] += rec.total

    primary_currency = currency_totals.most_common(1)[0][0] if currency_totals else "HUF"

    cal_by_day: dict[date, list[CalendarRecord]] = defaultdict(list)
    for ev in cal_events:
        cal_by_day[ev.start.date()].append(ev)
    cal_min_day = min(cal_by_day.keys(), default=None)
    cal_max_day = max(cal_by_day.keys(), default=None)

    daily_rows: list[DailyPattern] = []
    cur = start_day
    while cur <= ref_day:
        day_txs = tx_by_day.get(cur, [])
        day_recs = receipts_by_day.get(cur, [])
        day_cals = cal_by_day.get(cur, [])
        h = health_by_day.get(cur)

        spend_huf = sum(t.amount_major for t in day_txs if t.currency == "HUF")
        spend_eur = sum(t.amount_major for t in day_txs if t.currency == "EUR")
        spend_usd = sum(t.amount_major for t in day_txs if t.currency == "USD")

        # If no bank statement covers this day, fall back to receipt totals on this day
        in_statement_window = (
            finance_min_day is not None and finance_max_day is not None and finance_min_day <= cur <= finance_max_day
        )
        if not in_statement_window and day_recs:
            spend_huf += sum(r.total or 0.0 for r in day_recs if r.currency == "HUF")
            spend_eur += sum(r.total or 0.0 for r in day_recs if r.currency == "EUR")
            spend_usd += sum(r.total or 0.0 for r in day_recs if r.currency == "USD")

        has_finance = in_statement_window or bool(day_txs) or bool(day_recs)
        merchant_totals: Counter[str] = Counter()
        for t in day_txs:
            merchant_totals[t.merchant] += t.amount_major
        for r in day_recs:
            merchant_totals[r.merchant] += r.total or 0.0
        top_day_merchants = tuple(m for m, _ in merchant_totals.most_common(3))

        day_items = tuple(item.name for r in day_recs for item in r.items)[:8]

        busy_mins = sum(ev.duration_minutes for ev in day_cals if not ev.is_all_day)
        free_wins = compute_free_windows(day_cals, cur, min_minutes=45)
        longest_free = max((w.duration_minutes for w in free_wins), default=0)
        has_cal = bool(day_cals) or (
            cal_min_day is not None and cal_max_day is not None and cal_min_day <= cur <= cal_max_day
        )

        daily_rows.append(
            DailyPattern(
                day=cur,
                weekday=cur.strftime("%a"),
                is_weekend=cur.weekday() >= 5,
                spend_huf=round(spend_huf, 2),
                spend_eur=round(spend_eur, 2),
                spend_usd=round(spend_usd, 2),
                tx_count=len(day_txs) + (len(day_recs) if not in_statement_window else 0),
                has_finance_data=has_finance,
                top_merchants=top_day_merchants,
                receipt_count=len(day_recs),
                receipt_items=day_items,
                busy_minutes=busy_mins,
                event_count=len(day_cals),
                longest_free_minutes=longest_free,
                is_heavy_day=busy_mins >= 360,
                has_calendar_data=has_cal,
                steps=h.steps if h else None,
                sleep_hours=h.sleep_hours if h else None,
                exercise_minutes=h.exercise_minutes if h else None,
            )
        )
        cur += timedelta(days=1)

    analytics_db: Path | None = None
    if persist_cache:
        analytics_db = storage_root / "analytics" / "analytics.sqlite3"
        _persist_daily_patterns(analytics_db, daily_rows)

    # 7d & 30d totals
    def _window_totals(days: int) -> dict[str, float]:
        cutoff = ref_day - timedelta(days=days - 1)
        sub = [r for r in daily_rows if r.day >= cutoff]
        totals = {
            "HUF": round(sum(r.spend_huf for r in sub), 2),
            "EUR": round(sum(r.spend_eur for r in sub), 2),
            "USD": round(sum(r.spend_usd for r in sub), 2),
        }
        return {k: v for k, v in totals.items() if v > 0}

    spend_7d = _window_totals(7)
    spend_30d = _window_totals(30)

    # Full-history all-time totals, monthly breakdown, and all-time top merchants (NO 30-day limit!)
    all_time_by_cur: dict[str, float] = defaultdict(float)
    monthly_map: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))
    monthly_counts: Counter[str] = Counter()
    all_merch_sum: dict[tuple[str, str], float] = defaultdict(float)
    all_merch_cnt: Counter[tuple[str, str]] = Counter()
    if outflows:
        for tx in outflows:
            all_time_by_cur[tx.currency] += tx.amount_major
            ym = tx.day.strftime("%Y-%m")
            monthly_map[ym][tx.currency] += tx.amount_major
            monthly_counts[ym] += 1
            key = (tx.merchant, tx.currency)
            all_merch_sum[key] += tx.amount_major
            all_merch_cnt[key] += 1
    else:
        for r in receipts:
            if r.day is not None and r.total is not None:
                all_time_by_cur[r.currency] += r.total
                ym = r.day.strftime("%Y-%m")
                monthly_map[ym][r.currency] += r.total
                monthly_counts[ym] += 1
                key = (r.merchant, r.currency)
                all_merch_sum[key] += r.total
                all_merch_cnt[key] += 1

    spend_all_time = {k: round(v, 2) for k, v in all_time_by_cur.items() if v > 0}
    monthly_totals = tuple(
        (ym, {c: round(a, 2) for c, a in monthly_map[ym].items() if a > 0}, monthly_counts[ym])
        for ym in sorted(monthly_map.keys())
    )
    top_merchants_all_time = tuple(
        (m, round(tot, 2), all_merch_cnt[(m, c)], c)
        for (m, c), tot in sorted(all_merch_sum.items(), key=lambda kv: kv[1], reverse=True)[:8]
    )
    finance_date_range = None
    if outflows and finance_min_day is not None and finance_max_day is not None:
        finance_date_range = (finance_min_day, finance_max_day)
    elif receipt_days:
        finance_date_range = (min(receipt_days), max(receipt_days))

    # Top merchants in last 30d
    cutoff_30 = ref_day - timedelta(days=29)
    merch_sum: dict[tuple[str, str], float] = defaultdict(float)
    merch_cnt: Counter[tuple[str, str]] = Counter()
    for tx in outflows:
        if cutoff_30 <= tx.day <= ref_day:
            key = (tx.merchant, tx.currency)
            merch_sum[key] += tx.amount_major
            merch_cnt[key] += 1
    if not outflows:
        for r in receipts:
            if r.day is not None and cutoff_30 <= r.day <= ref_day and r.total is not None:
                key = (r.merchant, r.currency)
                merch_sum[key] += r.total
                merch_cnt[key] += 1
    top_merchants_30d = tuple(
        (m, round(tot, 2), merch_cnt[(m, c)], c)
        for (m, c), tot in sorted(merch_sum.items(), key=lambda kv: kv[1], reverse=True)[:5]
    )

    # Frequent receipt items
    item_counter: Counter[str] = Counter()
    for r in receipts:
        for it in r.items:
            item_counter[it.name] += 1
    frequent_items = tuple(item_counter.most_common(8))

    # Deterministic correlations (ONLY on days where finance data AND the paired metric exist!)
    fin_days = [r for r in daily_rows if r.has_finance_data]
    correlations: list[CorrelationFinding] = []

    # 1. Sleep (<6.5h vs >=7.0h) <-> Spend
    short_sleep = [_day_spend(r, primary_currency) for r in fin_days if r.sleep_hours is not None and r.sleep_hours < 6.5]
    rested_sleep = [_day_spend(r, primary_currency) for r in fin_days if r.sleep_hours is not None and r.sleep_hours >= 7.0]
    if short_sleep or rested_sleep:
        correlations.append(
            _compare_groups(
                key="sleep_vs_spend",
                label="Sleep vs Spending",
                group_a_label="Short sleep (<6.5h)",
                group_a_vals=short_sleep,
                group_b_label="Well-rested (>=7.0h)",
                group_b_vals=rested_sleep,
                currency=primary_currency,
            )
        )

    # 2. Calendar load (>=6h busy vs <4h busy) <-> Spend
    heavy_cal = [_day_spend(r, primary_currency) for r in fin_days if r.has_calendar_data and r.busy_minutes >= 360]
    light_cal = [_day_spend(r, primary_currency) for r in fin_days if r.has_calendar_data and r.busy_minutes < 240]
    if heavy_cal or light_cal:
        correlations.append(
            _compare_groups(
                key="calendar_vs_spend",
                label="Schedule Load vs Spending",
                group_a_label="Heavy days (>=6h booked)",
                group_a_vals=heavy_cal,
                group_b_label="Light days (<4h booked)",
                group_b_vals=light_cal,
                currency=primary_currency,
            )
        )

    # 3. Activity (<5,000 steps vs >=8,000 steps) <-> Spend
    low_steps = [_day_spend(r, primary_currency) for r in fin_days if r.steps is not None and r.steps < 5000]
    high_steps = [_day_spend(r, primary_currency) for r in fin_days if r.steps is not None and r.steps >= 8000]
    if low_steps or high_steps:
        correlations.append(
            _compare_groups(
                key="steps_vs_spend",
                label="Activity vs Spending",
                group_a_label="Low-step days (<5k)",
                group_a_vals=low_steps,
                group_b_label="Active days (>=8k)",
                group_b_vals=high_steps,
                currency=primary_currency,
            )
        )

    # 4. Weekend vs Weekday spend
    wknd = [_day_spend(r, primary_currency) for r in fin_days if r.is_weekend]
    wkdy = [_day_spend(r, primary_currency) for r in fin_days if not r.is_weekend]
    if wknd or wkdy:
        correlations.append(
            _compare_groups(
                key="weekend_vs_weekday",
                label="Weekend vs Weekday Spending",
                group_a_label="Weekends",
                group_a_vals=wknd,
                group_b_label="Weekdays",
                group_b_vals=wkdy,
                currency=primary_currency,
            )
        )

    # Upcoming 5-day calendar outlook (always anchored to real device_today)
    upcoming: list[UpcomingDayOutlook] = []
    for offset in range(5):
        d = device_today + timedelta(days=offset)
        evs = cal_by_day.get(d, [])
        busy = sum(e.duration_minutes for e in evs if not e.is_all_day)
        slots = compute_free_windows(evs, d, min_minutes=45)
        if slots:
            best = max(slots, key=lambda s: s.duration_minutes)
            best_str = f"{best.start.strftime('%H:%M')}-{best.end.strftime('%H:%M')} ({best.duration_minutes // 60}h {best.duration_minutes % 60}m)"
        else:
            best_str = "Open day" if not evs else "Fully booked"
        upcoming.append(
            UpcomingDayOutlook(
                day=d,
                weekday=d.strftime("%a"),
                event_count=len(evs),
                busy_minutes=busy,
                best_free_window=best_str,
                highlights=tuple(e.title for e in evs[:3]),
            )
        )

    return AnalyticsSnapshot(
        as_of=device_today,
        primary_currency=primary_currency,
        finance_days_covered=len(fin_days),
        total_purchases=len(outflows),
        receipt_count=len(receipts),
        calendar_event_count=len(cal_events),
        health_days_covered=len(health_by_day),
        spend_7d=spend_7d,
        spend_30d=spend_30d,
        top_merchants_30d=top_merchants_30d,
        frequent_receipt_items=frequent_items,
        correlations=tuple(correlations),
        upcoming_days=tuple(upcoming),
        daily_patterns=tuple(daily_rows),
        analytics_db_path=analytics_db,
        spend_all_time=spend_all_time,
        finance_date_range=finance_date_range,
        analysis_window_end=ref_day,
        monthly_totals=monthly_totals,
        top_merchants_all_time=top_merchants_all_time,
        finance_source=finance_source,
        receipt_records=tuple(receipts),
    )
