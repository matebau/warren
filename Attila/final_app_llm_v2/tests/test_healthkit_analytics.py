"""Warren Chat analytics must see Apple Health (iOS) history, not only Health Connect."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from datetime import date
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[1]
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from llm_analytics.readers import load_health_days


def _write_daily(db_path: Path, rows: list[tuple[str, str, int]]) -> None:
    with closing(sqlite3.connect(db_path)) as db:
        db.execute("CREATE TABLE daily (metric TEXT, day TEXT, value INTEGER)")
        db.executemany("INSERT INTO daily VALUES (?, ?, ?)", rows)
        db.commit()


class HealthKitAnalyticsTest(unittest.TestCase):
    def test_healthkit_history_is_read_before_sample_data(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_daily(root / "healthkit-history-v1.sqlite3", [("steps", "2026-12-04", 8123)])
            _write_daily(root / "demo-seeder-history-v1.sqlite3", [("steps", "2026-12-04", 1)])
            days = load_health_days(root)
            self.assertEqual(days[date(2026, 12, 4)].steps, 8123)

    def test_healthkit_history_counts_as_personal_data(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_daily(root / "healthkit-history-v1.sqlite3", [("exercise", "2026-12-03", 1800)])
            days = load_health_days(root, include_sample=False)
            self.assertEqual(days[date(2026, 12, 3)].exercise_minutes, 30)


if __name__ == "__main__":
    unittest.main()
