"""Local exact-money projections for the Finance dashboard."""

import hashlib
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, timedelta
from importlib.resources import files
from pathlib import Path
from tempfile import TemporaryDirectory

from financial_ledger import DEMO_SCOPE, LedgerView, Transaction
from statement_import import StatementError, StatementStore


DEMO_TIMEZONE = "Europe/Budapest"
DEMO_START = date(2026, 9, 1)
DEMO_END = date(2026, 12, 6)
_DEMO_NAME = "warren_demo_revolut_huf.csv"
_DEMO_HASH = "bbf5bbae2bcecadf487bd0e4a7c2dee1fd11b37f724001e11b4a685f66861fc2"
_SEEDED = "finance-sample-v1.initialized"

_MERCHANTS = {
    "Groceries": (
        "lidl", "aldi", "spar", "interspar", "tesco", "auchan", "penny", "penny market",
        "roni abc", "roni elelmiszer", "cba", "cba prima", "coop", "real elelmiszer", "kifli hu",
        "example market",
    ),
    "Dining & takeaway": (
        "university canteen", "university buffet", "campus bistro", "wolt", "foodora",
        "mcdonalds", "mcdonald s", "kfc", "burger king", "pizza hut", "padthai wokbar",
        "example takeaway", "example restaurant", "example sandwich bar", "example bistro",
    ),
    "Coffee & snacks": (
        "campus cafe", "lipoti pekseg", "fornetti", "starbucks", "costa coffee", "cafe frei",
        "example tea house", "example vending",
    ),
    "Transport": (
        "bkk", "bkk automata", "budapestgo", "mav", "mav start", "mav app", "jegy mav hu",
        "volanbusz", "bolt taxi", "uber trip",
    ),
    "Fuel": ("mol", "mol kut", "omv", "shell", "lukoil"),
    "Sports": ("decathlon", "intersport", "hervis", "example sports shop"),
    "Entertainment": ("cinema city", "art mozi", "example cinema"),
    "Household": ("dm", "dm drogerie markt", "rossmann", "mueller", "muller", "ikea", "jysk", "example household shop"),
    "Pharmacy": ("benu", "benu gyogyszertar", "alma gyogyszertar", "pingvin patika"),
    "Shopping": ("h m", "zara", "reserved", "aliexpress", "emag", "mediamarkt", "media markt"),
    "Education": ("libri", "bookline", "example bookshop"),
    "Subscriptions": (
        "spotify", "spotify premium", "netflix", "netflix com", "disney plus",
        "example mobile plan", "example music subscription",
    ),
}
_CATEGORY_BY_MERCHANT = {merchant: category for category, merchants in _MERCHANTS.items() for merchant in merchants}
_MERCHANT_SUFFIX = re.compile(
    r" (?:[0-9]+|(?:uzlet|aruhaz) (?:szam )?[0-9]+|"
    r"budapest(?: (?:[ivxlcdm]{1,6}|[0-9]{1,2})(?: kerulet)?)?|debrecen|szeged|pecs|gyor|miskolc|nyiregyhaza|"
    r"szekesfehervar|kecskemet|szombathely|sopron|veszprem|siofok|"
    r"magyarorszag|hungary|hun|hu|kft|zrt|nyrt|bt|kkt)$"
)


def seed_sample(store: StatementStore, storage_root: Path) -> None:
    """Import the designated sample once, without re-seeding a cleared database."""
    marker = Path(storage_root) / _SEEDED
    if marker.is_file():
        return
    Path(storage_root).mkdir(parents=True, exist_ok=True)
    # A previous version clears rows in place and leaves its existing database intact.
    previously_created = (store.directory / "revolut-statement-synthetic-v1.sqlite3").is_file()
    if not previously_created and not store.list_import_batches(DEMO_SCOPE):
        asset = files("warren_finance_notifications").joinpath("assets", _DEMO_NAME)
        content = asset.read_bytes()
        if hashlib.sha256(content).hexdigest() != _DEMO_HASH:
            raise StatementError("sample_checksum_mismatch")
        with TemporaryDirectory(prefix="finance-sample-", dir=storage_root) as work:
            snapshot = Path(work) / _DEMO_NAME
            snapshot.write_bytes(content)
            preview = store.preview_statement(snapshot, timezone=DEMO_TIMEZONE, scope=DEMO_SCOPE)
            store.commit_import(preview, confirmed=True)
    try:
        marker.touch(exist_ok=False)
    except FileExistsError:
        pass


def merchant_category(description: str) -> str:
    """Classify a recognized merchant with optional location, branch ID or legal suffix."""
    normalized = unicodedata.normalize("NFKD", description.casefold())
    plain = "".join(character for character in normalized if not unicodedata.combining(character))
    plain = re.sub(r"^\s*(?:paypal|sq|sumup)\s*\*\s*", "", plain)
    name = " ".join(re.findall(r"[^\W_]+", plain.replace("'", "").replace("’", "")))
    while name not in _CATEGORY_BY_MERCHANT:
        shorter = _MERCHANT_SUFFIX.sub("", name)
        if shorter == name:
            return "Uncategorized"
        name = shorter
    return _CATEGORY_BY_MERCHANT[name]


def transaction_category(item: Transaction) -> str:
    if item.classification == "card_purchase":
        return merchant_category(item.description)
    if item.classification == "unknown":
        return "Uncategorized"
    return item.classification.replace("_", " ").capitalize()


def format_money(minor: int | None, currency: str) -> str:
    if minor is None:
        return "—"
    whole, remainder = divmod(abs(minor), 100)
    sign = "−" if minor < 0 else ""
    if currency == "HUF" and remainder == 0:
        return f"{sign}{whole:,} {currency}"
    return f"{sign}{whole:,}.{remainder:02d} {currency}"


@dataclass(frozen=True, slots=True)
class DaySpend:
    day: date
    confirmed_minor: int | None = field(repr=False)


@dataclass(frozen=True, slots=True)
class CategorySpend:
    name: str
    amount_minor: int = field(repr=False)


@dataclass(frozen=True, slots=True)
class DashboardProjection:
    confirmed_minor: int | None = field(repr=False)
    fee_minor: int | None = field(repr=False)
    refund_minor: int | None = field(repr=False)
    provisional_minor: int | None = field(repr=False)
    purchase_count: int
    days: tuple[DaySpend, ...]
    categories: tuple[CategorySpend, ...]
    transactions: tuple[Transaction, ...] = field(repr=False)
    complete: bool


def dashboard_projection(view: LedgerView, currency: str) -> DashboardProjection:
    """Project one currency and the ledger's selected interval."""
    observed = [item for item in view.transactions if item.currency == currency]
    statement_days = {
        item.local_date for item in observed if any(ref.source == "statement" for ref in item.observation_refs)
    }
    complete = view.statement.read_complete
    by_day = {
        summary.period_start: summary for summary in view.spending_summary() if summary.currency == currency
    }
    days = tuple(
        DaySpend(day, by_day[day].confirmed_principal_minor if complete and day in statement_days else None)
        for offset in range((view.end_date - view.start_date).days)
        for day in (view.start_date + timedelta(days=offset),)
    )
    category_amounts: Counter[str] = Counter()
    if complete:
        for item in view.purchase_series():
            if item.currency == currency and item.confidence == "confirmed":
                category_amounts[transaction_category(item)] -= item.amount_minor

    daily_values = [day.confirmed_minor for day in days if day.confirmed_minor is not None]
    confirmed = sum(daily_values) if daily_values else None
    fees = sum(summary.confirmed_purchase_fees_minor or 0 for summary in by_day.values()) if daily_values else None
    refunds = sum(summary.refund_credit_minor or 0 for summary in by_day.values()) if daily_values else None
    provisional = None
    if view.notification.read_complete:
        provisional = sum(summary.provisional_principal_minor or 0 for summary in by_day.values())
    categories = tuple(CategorySpend(name, amount) for name, amount in
                       sorted(category_amounts.items(), key=lambda pair: (-pair[1], pair[0])))
    transactions = tuple(sorted(
        observed, key=lambda item: (item.local_date, item.initiated_at or item.observed_at or item.known_at, item.canonical_id),
        reverse=True,
    ))
    count = sum((summary.confirmed_purchase_count or 0) for summary in by_day.values()) if complete else 0
    return DashboardProjection(confirmed, fees, refunds, provisional, count, days, categories, transactions, complete)
