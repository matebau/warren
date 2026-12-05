"""Health metrics adapter reading ``mock_sheets/health_daily.csv``.

Implements ``Attila.shared.protocols.HealthProvider`` so a teammate's
Android Health Connect / Apple Health bridge can replace it in ~10 lines.
"""

from __future__ import annotations

import csv
from datetime import date
from pathlib import Path
from typing import Optional

from .._paths import ensure_attila_on_path, get_mock_sheets_dir

ensure_attila_on_path()

from Attila.shared.models import DailyHealthMetrics


class CsvHealthAdapter:
    """Reads daily steps, active minutes, workouts, and sleep from CSV."""

    def __init__(self, csv_path: Optional[Path | str] = None) -> None:
        self.csv_path = (
            Path(csv_path) if csv_path is not None else get_mock_sheets_dir() / "health_daily.csv"
        )
        self.source_label: str = "Mock CSV (health_daily.csv)"
        self.extra_by_date: dict[date, dict[str, int | str]] = {}

    def fetch_daily_metrics(self, start: date, end: date) -> list[DailyHealthMetrics]:
        """Return ``DailyHealthMetrics`` rows for ``start <= row.date <= end``."""
        results: list[DailyHealthMetrics] = []
        self.extra_by_date.clear()

        if not self.csv_path.exists():
            self.source_label = "Fallback (health_daily.csv not found)"
            return results

        try:
            with self.csv_path.open("r", encoding="utf-8", newline="") as handle:
                reader = csv.DictReader(handle)
                for row in reader:
                    raw_date = (row.get("date") or "").strip()
                    if not raw_date:
                        continue
                    row_date = date.fromisoformat(raw_date)
                    if not (start <= row_date <= end):
                        continue
                    steps = int(float(row.get("steps") or 0))
                    active_min = int(float(row.get("active_minutes") or 0))
                    workouts = int(float(row.get("workout_count") or 0))
                    sleep_h = float(row.get("sleep_hours") or 0.0)
                    src = (row.get("source") or "mock_health_connect").strip()

                    self.extra_by_date[row_date] = {
                        "active_minutes": active_min,
                        "workout_count": workouts,
                        "source": src,
                    }
                    results.append(
                        DailyHealthMetrics(
                            date=row_date,
                            sleep_hours=sleep_h,
                            steps=steps,
                            stress_level=None,
                            resting_hr=None,
                            notes=f"active_min={active_min};workouts={workouts};source={src}",
                        )
                    )
        except Exception as exc:
            self.source_label = f"Fallback (CSV error: {type(exc).__name__})"
            return []

        results.sort(key=lambda item: item.date)
        return results
