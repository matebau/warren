"""Runnable local demo: builds real analytics from the team's 225-row fictional Revolut CSV
plus synthetic Receipts, Calendar, and Health SQLite stores, and prints the EXACT LLM briefing."""

from __future__ import annotations

import csv
import json
import sqlite3
import sys
import tempfile
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path

_ATTILA_DIR = str(Path(__file__).resolve().parent.parent)
if _ATTILA_DIR not in sys.path:
    sys.path.insert(0, _ATTILA_DIR)

from LLM_data_integration.analytics_engine import build_analytics_snapshot
from LLM_data_integration.llm_context import build_llm_briefing


def seed_demo_storage(storage_root: Path, demo_csv_path: Path) -> None:
    """Populate a realistic local storage_root using the exact real schemas of all 4 stores."""
    # 1. Finance SQLite (exact statement_observation schema from statement_import/store.py)
    fin_db = storage_root / "finance-statements" / "revolut-statement-personal-v1.sqlite3"
    fin_db.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(fin_db)) as db, db:
        db.execute(
            """
            CREATE TABLE statement_observation (
                _id INTEGER PRIMARY KEY AUTOINCREMENT,
                started_local TEXT NOT NULL,
                description TEXT NOT NULL,
                amount_minor INTEGER NOT NULL,
                fee_minor INTEGER NOT NULL,
                currency TEXT NOT NULL,
                classification TEXT NOT NULL,
                direction TEXT NOT NULL,
                status TEXT NOT NULL
            )
            """
        )
        with demo_csv_path.open("r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            rows = []
            for row in reader:
                amt = float(row["Amount"])
                fee = float(row.get("Fee") or 0)
                state = (row.get("State") or "").strip().lower()
                direction = "out" if amt < 0 else "in"
                rows.append((
                    row["Started Date"].strip(),
                    row["Description"].strip(),
                    int(round(amt * 100)),
                    int(round(abs(fee) * 100)),
                    row["Currency"].strip().upper(),
                    row["Type"].strip().lower(),
                    direction,
                    state,
                ))
        db.executemany(
            "INSERT INTO statement_observation (started_local, description, amount_minor, fee_minor, currency, classification, direction, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            rows,
        )

    # 2. Receipts JSON (exact read_receipt.py schema)
    rec_dir = storage_root / "receipts"
    rec_dir.mkdir(parents=True, exist_ok=True)
    sample_receipts = [
        {
            "merchant": "Lidl",
            "date": "2026-12-04",
            "total": 4890.0,
            "currency": "HUF",
            "items": [
                {"name": "Tej 1.5%", "quantity": 2, "unit": "db", "unit_price": 499, "line_total": 998},
                {"name": "Csirkemell filé", "quantity": 1, "unit": "kg", "unit_price": 2190, "line_total": 2190},
                {"name": "Banán", "quantity": 1.2, "unit": "kg", "unit_price": 699, "line_total": 839},
            ],
        },
        {
            "merchant": "Aldi",
            "date": "2026-12-01",
            "total": 3150.0,
            "currency": "HUF",
            "items": [
                {"name": "Tej 1.5%", "quantity": 1, "unit": "db", "unit_price": 479, "line_total": 479},
                {"name": "Zabpehely", "quantity": 1, "unit": "db", "unit_price": 599, "line_total": 599},
            ],
        },
    ]
    for i, rec in enumerate(sample_receipts, start=1):
        (rec_dir / f"receipt-demo-{i}.json").write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf-8")

    # 3. Calendar SQLite (exact calendar_sync.py schema)
    cal_db = storage_root / "calendar" / "calendar.sqlite3"
    cal_db.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(cal_db)) as db, db:
        db.execute(
            """
            CREATE TABLE calendar_events (
                id TEXT PRIMARY KEY, title TEXT NOT NULL, start_iso TEXT NOT NULL,
                end_iso TEXT NOT NULL, is_all_day INTEGER NOT NULL, location TEXT NOT NULL, source TEXT NOT NULL
            )
            """
        )
        cal_rows = []
        base = date(2026, 11, 15)
        for offset in range(25):
            d = base + timedelta(days=offset)
            if d.weekday() in (0, 2, 4):  # Heavy days (6.5h booked)
                cal_rows.append((f"c1-{d}", "Lab & Lectures", f"{d}T09:00:00+01:00", f"{d}T15:30:00+01:00", 0, "Campus", "phone"))
            elif d.weekday() in (1, 3):  # Light days (2h booked)
                cal_rows.append((f"c2-{d}", "Team Standup", f"{d}T10:00:00+01:00", f"{d}T12:00:00+01:00", 0, "Online", "phone"))
        db.executemany("INSERT INTO calendar_events VALUES (?, ?, ?, ?, ?, ?, ?)", cal_rows)

    # 4. Health Connect SQLite (exact history_store.py schema with intentional NULL gaps)
    health_db = storage_root / "demo-seeder-history-v1.sqlite3"
    with closing(sqlite3.connect(health_db)) as db, db:
        db.execute(
            "CREATE TABLE daily (metric TEXT NOT NULL, day TEXT NOT NULL, value INTEGER, unit TEXT NOT NULL, sources TEXT NOT NULL, observed_at TEXT NOT NULL, stale INTEGER NOT NULL, PRIMARY KEY (metric, day))"
        )
        db.execute(
            "CREATE TABLE derived_sleep (day TEXT PRIMARY KEY, calendar_overlap_seconds INTEGER, wake_duration_seconds INTEGER, sources TEXT NOT NULL, observed_at TEXT NOT NULL, status TEXT NOT NULL)"
        )
        base = date(2026, 11, 15)
        for offset in range(21):
            d = base + timedelta(days=offset)
            if offset % 5 == 0:
                # Intentional missing reading (NULL, NOT 0!)
                db.execute("INSERT INTO daily VALUES ('steps', ?, NULL, 'steps', '[]', '2026-12-05T19:00:00Z', 0)", (d.isoformat(),))
                db.execute("INSERT INTO derived_sleep VALUES (?, NULL, NULL, '[]', '2026-12-05T19:00:00Z', 'empty')", (d.isoformat(),))
            else:
                steps = 4100 if d.weekday() in (0, 2, 4) else 9400
                sleep_sec = int(5.9 * 3600) if d.weekday() in (0, 2, 4) else int(7.6 * 3600)
                ex_sec = 0 if d.weekday() in (0, 2, 4) else 40 * 60
                db.execute("INSERT INTO daily VALUES ('steps', ?, ?, 'steps', '[]', '2026-12-05T19:00:00Z', 0)", (d.isoformat(), steps))
                db.execute("INSERT INTO daily VALUES ('exercise', ?, ?, 'seconds', '[]', '2026-12-05T19:00:00Z', 0)", (d.isoformat(), ex_sec))
                db.execute("INSERT INTO derived_sleep VALUES (?, ?, ?, '[]', '2026-12-05T19:00:00Z', 'ok')", (d.isoformat(), sleep_sec, sleep_sec))


def main() -> None:
    demo_csv = Path(__file__).resolve().parent / "references" / "warren_demo_revolut_huf.csv"
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        seed_demo_storage(root, demo_csv)
        snap = build_analytics_snapshot(root, as_of=date(2026, 12, 5))
        briefing = build_llm_briefing(
            snap,
            user_prompt="How much did I spend at Lidl and is there any link between my sleep and spending?",
            storage_root=root,
            recent_days=7,
        )
        print(briefing)
        print(f"\n--- Approx briefing size: {len(briefing)} chars (~{len(briefing) // 4} tokens) ---")


if __name__ == "__main__":
    main()
