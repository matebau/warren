from datetime import date
from decimal import Decimal

from warren_statements.models import Transaction
from warren_statements.storage import TransactionStore


def _tx(d: date, amount: str, merchant: str = "Tesco", direction: str = "out") -> Transaction:
    return Transaction(
        date=d,
        amount=Decimal(amount),
        currency="HUF",
        direction=direction,  # type: ignore[arg-type]
        merchant=merchant,
        kind="card",
    )


def test_insert_and_read_back():
    with TransactionStore(":memory:") as store:
        n = store.add_many([_tx(date(2026, 1, 5), "1234.50"), _tx(date(2026, 1, 3), "99")], source_bank="otp")
        assert n == 2
        rows = store.all()
        assert [r.date for r in rows] == [date(2026, 1, 3), date(2026, 1, 5)]  # ordered by date
        assert rows[1].merchant == "Tesco"
        assert rows[1].kind == "card"


def test_dedupe_returns_only_new_rows():
    with TransactionStore(":memory:") as store:
        a = _tx(date(2026, 1, 5), "100")
        b = _tx(date(2026, 1, 6), "200")
        assert store.add_many([a], source_bank="otp") == 1
        assert store.add_many([a, b], source_bank="otp") == 1
        assert len(store.all()) == 2


def test_date_filter_is_inclusive():
    with TransactionStore(":memory:") as store:
        store.add_many(
            [
                _tx(date(2026, 1, 1), "1"),
                _tx(date(2026, 1, 15), "2"),
                _tx(date(2026, 2, 1), "3"),
            ],
            source_bank="otp",
        )
        got = store.all(start=date(2026, 1, 15), end=date(2026, 1, 31))
        assert [r.amount for r in got] == [Decimal("2")]
        assert len(store.all(start=date(2026, 1, 15))) == 2
        assert len(store.all(end=date(2026, 1, 15))) == 2


def test_decimal_round_trip_is_exact(tmp_path):
    path = tmp_path / "t.db"
    with TransactionStore(path) as store:
        store.add_many([_tx(date(2026, 3, 1), "0.10"), _tx(date(2026, 3, 2), "1234567.89")], source_bank="revolut")
    with TransactionStore(path) as store:
        amounts = [r.amount for r in store.all()]
        assert amounts == [Decimal("0.10"), Decimal("1234567.89")]
        assert [str(a) for a in amounts] == ["0.10", "1234567.89"]


def test_only_allowed_columns_are_stored(tmp_path):
    path = tmp_path / "t.db"
    with TransactionStore(path) as store:
        store.add_many([_tx(date(2026, 3, 1), "5")], source_bank="otp")
    import sqlite3

    conn = sqlite3.connect(path)
    cols = [row[1] for row in conn.execute("PRAGMA table_info(bank_transactions)")]
    conn.close()
    assert cols == [
        "id",
        "date",
        "amount",
        "currency",
        "direction",
        "merchant",
        "kind",
        "source_bank",
        "imported_at",
    ]
