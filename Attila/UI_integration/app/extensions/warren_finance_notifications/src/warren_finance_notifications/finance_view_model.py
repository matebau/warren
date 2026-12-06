"""Date, coverage and display projections for the Financial Data view."""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from financial_ledger import LedgerView, Transaction


DAY = timedelta(days=1)
MAX_DAYS = 366
PRESETS = (7, 30, 90)


@dataclass(frozen=True, slots=True)
class DateRange:
    start: date
    end: date

    def __post_init__(self):
        if not 1 <= (self.end - self.start).days <= MAX_DAYS:
            raise ValueError("invalid_date_range")

    @property
    def last(self) -> date:
        return self.end - DAY


def preset_range(days: int, today: date) -> DateRange:
    if days not in PRESETS:
        raise ValueError("invalid_preset")
    return DateRange(today - timedelta(days=days - 1), today + DAY)


def picker_date(value: date | datetime, zone: ZoneInfo) -> date:
    if isinstance(value, datetime):
        return value.date() if value.tzinfo is None else value.astimezone(zone).date()
    if type(value) is date:
        return value
    raise ValueError("invalid_picker_value")


@dataclass(frozen=True, slots=True)
class DailySpend:
    day: date
    currency: str | None
    confirmed_minor: int | None = field(repr=False)
    provisional_minor: int | None = field(repr=False)
    partial_today: bool = False


@dataclass(frozen=True, slots=True)
class CurrencyTotal:
    currency: str
    confirmed_minor: int | None = field(repr=False)
    confirmed_fees_minor: int | None = field(repr=False)
    provisional_minor: int | None = field(repr=False)
    refund_credit_minor: int | None = field(repr=False)
    confirmed_count: int | None
    review_count: int


@dataclass(frozen=True, slots=True)
class Projection:
    days: tuple[DailySpend, ...]
    totals: tuple[CurrencyTotal, ...]
    transactions: tuple[Transaction, ...] = field(repr=False)


def matches_activity(item: Transaction, activity: str) -> bool:
    if activity == "all":
        return True
    if activity == "purchases":
        return item.classification == "card_purchase"
    if activity == "provisional":
        return item.confidence == "provisional"
    if activity == "review":
        return item.confidence == "ambiguous"
    return activity == "other" and item.classification != "card_purchase"


def project(
    view: LedgerView, *, today: date, activity: str = "all", selected_currency: str | None = None,
) -> Projection:
    items = tuple(item for item in view.transactions if selected_currency is None or item.currency == selected_currency)
    summaries = tuple(item for item in view.spending_summary() if selected_currency is None or item.currency == selected_currency)
    currencies = tuple(sorted({item.currency for item in items})) or (selected_currency,)
    statement_days = {(item.local_date, item.currency) for item in items
                      if any(ref.source == "statement" for ref in item.observation_refs)}
    notifications = {(item.local_date, item.currency) for item in items if item.confidence == "provisional"}
    by_day = {(item.period_start, item.currency): item for item in summaries}
    by_currency = defaultdict(list)
    for summary in summaries:
        by_currency[summary.currency].append(summary)

    days = []
    for offset in range((view.end_date - view.start_date).days):
        day = view.start_date + timedelta(days=offset)
        for currency in currencies:
            key = day, currency
            summary = by_day.get(key)
            days.append(DailySpend(
                day, currency,
                summary.confirmed_principal_minor if key in statement_days else None,
                summary.provisional_principal_minor if key in notifications else None,
                day == today,
            ))

    totals = []
    for currency, values in sorted(by_currency.items()):
        refs = {ref for item in items if item.currency == currency for ref in item.observation_refs}
        totals.append(CurrencyTotal(
            currency,
            sum(item.confirmed_principal_minor for item in values) if view.statement.read_complete else None,
            sum(item.confirmed_purchase_fees_minor for item in values) if view.statement.read_complete else None,
            sum(item.provisional_principal_minor for item in values) if view.notification.read_complete else None,
            sum(item.refund_credit_minor for item in values) if view.statement.read_complete else None,
            sum(item.confirmed_purchase_count for item in values) if view.statement.read_complete else None,
            sum(not refs.isdisjoint(group.observation_refs) for group in view.review_groups),
        ))

    transactions = sorted(
        (item for item in items if matches_activity(item, activity)),
        key=lambda item: (item.local_date, item.initiated_at or item.observed_at or item.known_at, item.canonical_id),
        reverse=True,
    )
    return Projection(tuple(days), tuple(totals), tuple(transactions))


def format_minor(amount: int | None, currency: str) -> str:
    if amount is None:
        return "Unavailable"
    whole, minor = divmod(abs(amount), 100)
    sign = "−" if amount < 0 else ""
    if currency == "HUF" and minor == 0:
        return f"{sign}{whole:,} {currency}"
    return f"{sign}{whole:,}.{minor:02d} {currency}"
