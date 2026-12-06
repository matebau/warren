"""Offline unit tests for Attila/LLM_data_integration against real synthetic schemas."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from datetime import date
from pathlib import Path

_ATTILA_DIR = str(Path(__file__).resolve().parent.parent.parent)
if _ATTILA_DIR not in sys.path:
    sys.path.insert(0, _ATTILA_DIR)

from LLM_data_integration.analytics_engine import MIN_CORRELATION_GROUP_N, build_analytics_snapshot
from LLM_data_integration.chat_bridge import ask_warren_with_data, build_augmented_instruction
from LLM_data_integration.demo_briefing import seed_demo_storage
from LLM_data_integration.llm_context import build_llm_briefing, find_targeted_evidence
from LLM_data_integration.readers import load_health_days

DEMO_CSV = Path(__file__).resolve().parent.parent / "references" / "warren_demo_revolut_huf.csv"


class TestLlmDataIntegration(unittest.TestCase):
    def test_full_pipeline_on_225_row_fictional_revolut_csv_and_all_4_stores(self) -> None:
        self.assertTrue(DEMO_CSV.is_file(), f"Missing demo CSV at {DEMO_CSV}")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            seed_demo_storage(root, DEMO_CSV)

            snap = build_analytics_snapshot(root, as_of=date(2026, 12, 5))
            # Verified against last-financial changelog: 214 completed purchases
            self.assertGreaterEqual(snap.total_purchases, 200)
            self.assertEqual(snap.primary_currency, "HUF")
            self.assertEqual(snap.receipt_count, 2)
            self.assertGreater(snap.calendar_event_count, 10)
            self.assertEqual(snap.health_days_covered, 21)
            self.assertGreater(snap.spend_30d.get("HUF", 0), 0)
            self.assertTrue(snap.analytics_db_path is not None and snap.analytics_db_path.is_file())

            # Verify analytics.sqlite3 cache was written with aligned rows
            with closing(sqlite3.connect(snap.analytics_db_path)) as db:
                row_count = db.execute("SELECT COUNT(*) FROM daily_patterns").fetchone()[0]
                null_steps = db.execute("SELECT COUNT(*) FROM daily_patterns WHERE steps IS NULL").fetchone()[0]
            self.assertEqual(row_count, 90)
            self.assertGreater(null_steps, 0)

            # Verify NULL readings stay None (never faked as 0)
            health = load_health_days(root)
            self.assertIsNone(health[date(2026, 11, 15)].steps)
            self.assertIsNone(health[date(2026, 11, 15)].sleep_hours)

            # Verify correlations compute with real n and briefing stays compact
            keys = {c.key for c in snap.correlations}
            self.assertIn("sleep_vs_spend", keys)
            self.assertIn("calendar_vs_spend", keys)
            self.assertIn("weekend_vs_weekday", keys)

            briefing = build_llm_briefing(
                snap,
                user_prompt="How much did I spend at Lidl?",
                storage_root=root,
                recent_days=7,
            )
            self.assertIn("[WARREN LOCAL ANALYTICS", briefing)
            self.assertIn("no reading", briefing)
            self.assertIn("TARGETED QUERY MATCHES", briefing)
            self.assertIn("Lidl", briefing)
            self.assertLess(len(briefing), 6000)

    def test_small_sample_correlation_is_flagged_insufficient(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Only 2 finance days + 2 health days -> MUST be flagged insufficient_sample
            fin_db = root / "finance-statements" / "revolut-statement-personal-v1.sqlite3"
            fin_db.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(fin_db)) as db, db:
                db.execute(
                    "CREATE TABLE statement_observation (started_local TEXT, description TEXT, amount_minor INTEGER, fee_minor INTEGER, currency TEXT, classification TEXT, direction TEXT, status TEXT)"
                )
                db.execute("INSERT INTO statement_observation VALUES ('2026-12-04 10:00:00', 'Spar', -250000, 0, 'HUF', 'card', 'out', 'completed')")
                db.execute("INSERT INTO statement_observation VALUES ('2026-12-05 12:00:00', 'Lidl', -500000, 0, 'HUF', 'card', 'out', 'completed')")

            health_db = root / "demo-seeder-history-v1.sqlite3"
            with closing(sqlite3.connect(health_db)) as db, db:
                db.execute("CREATE TABLE daily (metric TEXT, day TEXT, value INTEGER, unit TEXT, sources TEXT, observed_at TEXT, stale INTEGER)")
                db.execute("INSERT INTO daily VALUES ('sleep', '2026-12-04', 21600, 'seconds', '[]', '2026-12-05T00:00:00Z', 0)")
                db.execute("INSERT INTO daily VALUES ('sleep', '2026-12-05', 28800, 'seconds', '[]', '2026-12-05T00:00:00Z', 0)")

            snap = build_analytics_snapshot(root, as_of=date(2026, 12, 5))
            sleep_corr = next(c for c in snap.correlations if c.key == "sleep_vs_spend")
            self.assertFalse(sleep_corr.sufficient)
            self.assertLess(sleep_corr.group_a_n, MIN_CORRELATION_GROUP_N)
            self.assertIn("insufficient sample", sleep_corr.summary)

    def test_empty_storage_and_chat_bridge_opt_out(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            snap = build_analytics_snapshot(root, as_of=date(2026, 12, 5))
            self.assertEqual(snap.total_purchases, 0)
            self.assertEqual(snap.receipt_count, 0)
            self.assertEqual(find_targeted_evidence(root, "Lidl"), "")

            captured: dict[str, object] = {}

            def fake_ask(prompt, history, **kwargs):
                captured["prompt"] = prompt
                captured["kwargs"] = kwargs
                return "ok"

            # Opt-out sends empty personal_context
            ask_warren_with_data("Hi", [], storage_root=root, api_key="k", include_personal_data=False, ask_gemini_fn=fake_ask)
            self.assertEqual(captured["kwargs"]["personal_context"], "")

            # Opt-in sends briefing
            ask_warren_with_data("Hi", [], storage_root=root, api_key="k", include_personal_data=True, ask_gemini_fn=fake_ask)
            self.assertIn("[WARREN LOCAL ANALYTICS", str(captured["kwargs"]["personal_context"]))

            # Augmented instruction leaves base untouched when context is empty
            self.assertEqual(build_augmented_instruction("BASE", ""), "BASE")
            self.assertIn("BASE", build_augmented_instruction("BASE", "CTX"))
            self.assertIn("CTX", build_augmented_instruction("BASE", "CTX"))


if __name__ == "__main__":
    unittest.main()
