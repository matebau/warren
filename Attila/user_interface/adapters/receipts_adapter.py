"""Receipts & spending adapter reading ``mock_sheets/spending_log.csv``.

Implements ``Attila.shared.protocols.ReceiptProvider`` and preserves
``is_impulse_risk`` metadata for Warren's pattern analytics and coach.
"""

from __future__ import annotations

import csv
from datetime import date, datetime
from pathlib import Path
from typing import Optional

from .._paths import ensure_attila_on_path, get_mock_sheets_dir

ensure_attila_on_path()

from Attila.calendar_integration.tz_utils import get_budapest_tz
from Attila.shared.models import SpendingEntry


class CsvReceiptsAdapter:
    """Reads spending entries from CSV with impulse-risk metadata."""

    def __init__(self, csv_path: Optional[Path | str] = None) -> None:
        self.csv_path = (
            Path(csv_path) if csv_path is not None else get_mock_sheets_dir() / "spending_log.csv"
        )
        self.source_label: str = "Mock CSV (spending_log.csv)"
        self.impulse_ids: set[str] = set()

    def is_impulse(self, entry: SpendingEntry) -> bool:
        """Return True if ``entry`` was flagged as an impulse-risk purchase."""
        if entry.id in self.impulse_ids:
            return True
        if "[impulse]" in (entry.notes or "").lower():
            return True
        return entry.category.lower() in ("treats", "delivery")

    def fetch_spending(self, start: date, end: date) -> list[SpendingEntry]:
        """Return ``SpendingEntry`` rows for ``start <= entry.timestamp.date() <= end``."""
        results: list[SpendingEntry] = []
        self.impulse_ids.clear()

        if not self.csv_path.exists():
            self.source_label = "Fallback (spending_log.csv not found)"
            return results

        tz = get_budapest_tz()
        try:
            with self.csv_path.open("r", encoding="utf-8", newline="") as handle:
                reader = csv.DictReader(handle)
                for idx, row in enumerate(reader):
                    raw_date = (row.get("date") or "").strip()
                    if not raw_date:
                        continue
                    row_date = date.fromisoformat(raw_date)
                    if not (start <= row_date <= end):
                        continue
                    raw_time = (row.get("time") or "12:00").strip()
                    hour_str, minute_str = (raw_time.split(":") + ["0"])[:2]
                    ts = datetime(
                        row_date.year,
                        row_date.month,
                        row_date.day,
                        int(hour_str),
                        int(minute_str),
                        tzinfo=tz,
                    )
                    entry_id = (row.get("id") or f"sp_{idx + 1:03d}").strip()
                    merchant = (row.get("merchant") or "Unknown").strip()
                    category = (row.get("category") or "other").strip().lower()
                    amount = int(float(row.get("amount_huf") or 0))
                    is_impulse = (row.get("is_impulse_risk") or "").strip().lower() in (
                        "true",
                        "1",
                        "yes",
                    )
                    note = (row.get("note") or "").strip()
                    if is_impulse:
                        self.impulse_ids.add(entry_id)

                    results.append(
                        SpendingEntry(
                            id=entry_id,
                            timestamp=ts,
                            merchant=merchant,
                            category=category,
                            amount_huf=amount,
                            source="mock_csv",
                            notes=note,
                        )
                    )
        except Exception as exc:
            self.source_label = f"Fallback (CSV error: {type(exc).__name__})"
            return []

        results.sort(key=lambda item: item.timestamp)
        return results
