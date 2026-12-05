"""Small data-access layer for redacted transactions.

Only the columns in ``SCHEMA`` are ever stored: no file names, no raw statement
text, no account data. Everything goes through ``TransactionStore`` so that a
PostgreSQL backend can later replace the SQLite one with the same methods.
"""

from __future__ import annotations

import sqlite3
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Iterable

from .models import Transaction

SCHEMA = """
CREATE TABLE IF NOT EXISTS bank_transactions (
    id          TEXT PRIMARY KEY,
    date        TEXT NOT NULL,
    amount      TEXT NOT NULL,
    currency    TEXT NOT NULL,
    direction   TEXT NOT NULL,
    merchant    TEXT NOT NULL,
    kind        TEXT NOT NULL,
    source_bank TEXT NOT NULL,
    imported_at TEXT NOT NULL
)
"""

_INSERT = """
INSERT OR IGNORE INTO bank_transactions
    (id, date, amount, currency, direction, merchant, kind, source_bank, imported_at)
VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
"""


class TransactionStore:
    """SQLite-backed store for ``Transaction`` rows. ``":memory:"`` is allowed."""

    def __init__(self, path: str | Path = ":memory:") -> None:
        self._conn = sqlite3.connect(str(path))
        with self._conn:
            self._conn.execute(SCHEMA)

    def add_many(self, txs: Iterable[Transaction], source_bank: str) -> int:
        """Insert rows, skipping ids already stored. Returns how many were actually inserted."""
        imported_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        inserted = 0
        with self._conn:
            for tx in txs:
                cur = self._conn.execute(
                    _INSERT,
                    (
                        tx.id,
                        tx.date.isoformat(),
                        str(tx.amount),
                        tx.currency,
                        tx.direction,
                        tx.merchant,
                        tx.kind,
                        source_bank,
                        imported_at,
                    ),
                )
                inserted += cur.rowcount
        return inserted

    def all(self, start: date | None = None, end: date | None = None) -> list[Transaction]:
        """All rows ordered by date, optionally limited to ``start``..``end`` (both inclusive)."""
        sql = "SELECT date, amount, currency, direction, merchant, kind FROM bank_transactions"
        clauses: list[str] = []
        params: list[str] = []
        if start is not None:
            clauses.append("date >= ?")
            params.append(start.isoformat())
        if end is not None:
            clauses.append("date <= ?")
            params.append(end.isoformat())
        if clauses:
            sql += " WHERE " + " AND ".join(clauses)
        sql += " ORDER BY date, rowid"
        rows = self._conn.execute(sql, params).fetchall()
        return [
            Transaction(
                date=date.fromisoformat(d),
                amount=Decimal(amount),
                currency=currency,
                direction=direction,  # type: ignore[arg-type]
                merchant=merchant,
                kind=kind,  # type: ignore[arg-type]
            )
            for d, amount, currency, direction, merchant, kind in rows
        ]

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "TransactionStore":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()
