"""Offline tests for LLM analytics integration and upgraded Warren Chat UI."""

from __future__ import annotations

import json
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock

import flet as ft

APP_ROOT = Path(__file__).resolve().parent.parent
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from chat_view import create_chat_view
from llm_analytics.chat_bridge import build_augmented_instruction, build_personal_context_for_prompt
from theme import DARK_PALETTE, LIGHT_PALETTE
from warren_chat import STARTER_PROMPTS, ChatStore


def _run_coro(coro):
    try:
        coro.send(None)
    except StopIteration as done:
        return done.value
    raise AssertionError("Coroutine unexpectedly suspended")


def _collect_texts_and_check_layout(ctrl: ft.Control, test_case: unittest.TestCase, in_scroll: bool = False) -> list[str]:
    texts: list[str] = []
    test_case.assertIsNot(getattr(ctrl, "expand", None), False, f"expand=False on {ctrl!r}")
    if isinstance(ctrl, ft.Text) and isinstance(ctrl.value, str):
        texts.append(ctrl.value)
    if isinstance(getattr(ctrl, "content", None), str):
        texts.append(ctrl.content)
    if isinstance(ctrl, ft.Column):
        now_scroll = in_scroll or (ctrl.scroll is not None)
        for child in ctrl.controls or []:
            if now_scroll:
                test_case.assertFalse(bool(getattr(child, "expand", None)))
            texts.extend(_collect_texts_and_check_layout(child, test_case, now_scroll))
    elif isinstance(ctrl, (ft.Row, ft.ListView)):
        for child in ctrl.controls or []:
            texts.extend(_collect_texts_and_check_layout(child, test_case, in_scroll))
    elif isinstance(getattr(ctrl, "content", None), ft.Control):
        texts.extend(_collect_texts_and_check_layout(ctrl.content, test_case, in_scroll))
    return texts


class TestLlmChatIntegration(unittest.TestCase):
    def test_starter_prompts_include_habit_analysis(self) -> None:
        labels = [label for label, _ in STARTER_PROMPTS]
        self.assertEqual(len(labels), 4)
        analyze_prompt = dict(STARTER_PROMPTS)["Analyze my habits"]
        self.assertIn("[time period]", analyze_prompt)
        self.assertIn("three things", analyze_prompt)

    def test_simplified_location_dialog_and_quick_prompt_tray_in_light_and_dark(self) -> None:
        for pal in (LIGHT_PALETTE, DARK_PALETTE):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                page = MagicMock(spec=ft.Page)
                page.platform = ft.PagePlatform.ANDROID
                store = ChatStore(root / "chats" / "history.sqlite3")
                view, header, actions, refresh_fn = create_chat_view(
                    page,
                    store,
                    lambda: "demo-key",
                    get_palette=lambda p=pal: p,
                    storage_root=root,
                )
                refresh_fn()
                _collect_texts_and_check_layout(view, self)
                _collect_texts_and_check_layout(header, self)

                toolbar = view.controls[3]
                data_button, location_btn, shortcuts_btn = toolbar.controls
                data_scope = view.controls[-2]
                composer = view.controls[-1].controls[0]

                self.assertFalse(location_btn.visible)
                location_item = next(item for item in actions[-1].items if item.content == "Location")
                _run_coro(location_item.on_click(None))
                dlg = page.show_dialog.call_args.args[0]
                dlg_texts = _collect_texts_and_check_layout(dlg.content, self)
                action_labels = [getattr(a, "content", "") for a in dlg.actions]
                self.assertIn("Use device location", dlg_texts)
                self.assertIn("Set", action_labels)
                self.assertIn("Warren shares this location with Gemini for local results.", dlg_texts)
                composer.value = "Find apples near me"
                _run_coro(composer.on_change(None))
                self.assertTrue(location_btn.visible)

                quick_tray_slot = view.controls[2]
                self.assertFalse(quick_tray_slot.visible)
                _run_coro(shortcuts_btn.on_click(None))
                self.assertTrue(quick_tray_slot.visible)
                tray_texts = _collect_texts_and_check_layout(quick_tray_slot, self)
                self.assertIn("Analyze my habits", tray_texts)

                tray_col = quick_tray_slot.content.content
                prompt_row = tray_col.controls[0]
                analyze_btn = next(b for b in prompt_row.controls if b.content == "Analyze my habits")
                _run_coro(analyze_btn.on_click(None))
                expanded_texts = _collect_texts_and_check_layout(quick_tray_slot, self)
                self.assertIn("Last 7 days", expanded_texts)
                self.assertIn("Last 30 days", expanded_texts)
                self.assertIn("Custom period", expanded_texts)

                self.assertEqual(data_button.content, "My Data off")
                self.assertFalse(data_scope.visible)

                period_row = quick_tray_slot.content.content.controls[-1]
                last_30_btn = next(b for b in period_row.controls if getattr(b, "content", "") == "Last 30 days")
                _run_coro(last_30_btn.on_click(None))
                self.assertFalse(quick_tray_slot.visible)
                self.assertIn("last 30 days", composer.value)
                self.assertIn("three things", composer.value)
                # Selecting an Analyze my habits period auto-enables My Data
                self.assertEqual(data_button.content, "My Data on")
                self.assertTrue(data_scope.visible)
                self.assertIn("Next message", data_scope.value)

                _run_coro(data_button.on_click(None))
                self.assertEqual(data_button.content, "My Data off")
                self.assertFalse(data_scope.visible)
                _run_coro(data_button.on_click(None))
                self.assertEqual(data_button.content, "My Data on")
                self.assertTrue(data_scope.visible)

    def test_personal_context_builder_reads_real_sqlite_stores(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fin_db = root / "finance-statements" / "revolut-statement-personal-v1.sqlite3"
            fin_db.parent.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(fin_db)) as db, db:
                db.execute(
                    "CREATE TABLE statement_observation (started_local TEXT, description TEXT, amount_minor INTEGER, fee_minor INTEGER, currency TEXT, classification TEXT, direction TEXT, status TEXT)"
                )
                db.execute("INSERT INTO statement_observation VALUES ('2026-12-04 10:00:00', 'Lidl', -450000, 0, 'HUF', 'card', 'out', 'completed')")

            ctx = build_personal_context_for_prompt(root, "How much did I spend at Lidl?")
            self.assertIn("[WARREN LOCAL ANALYTICS", ctx)
            self.assertIn("Lidl", ctx)
            merged = build_augmented_instruction("BASE", ctx)
            self.assertIn("BASE", merged)
            self.assertIn("Lidl", merged)

    def test_receipt_items_stay_with_their_own_purchase_dates_on_followup(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            directory = root / "receipts"
            directory.mkdir()
            saved = [
                {"date": "2026-12-05", "merchant": "Roni ABC", "total": 3987, "currency": "HUF", "items": [
                    {"name": "Dreher Gold", "quantity": 4, "line_total": 1800},
                    {"name": "DRS", "line_total": 200},
                ]},
                {"date": "2026-12-03", "merchant": "Lidl", "total": 2290, "currency": "HUF", "items": [
                    {"name": "Dreher Meggy", "line_total": 500},
                ]},
                {"date": None, "merchant": "SPAR", "currency": "HUF", "items": [
                    {"name": "Dreher Zero"},
                ]},
            ]
            for idx, receipt in enumerate(saved):
                (directory / f"receipt-20261206T120000Z-{idx}.json").write_text(
                    json.dumps(receipt), encoding="utf-8",
                )

            context = build_personal_context_for_prompt(
                root, "Pontosítsd az előző válaszod.", as_of=date(2026, 12, 6), persist_cache=False,
            )
            self.assertIn("218 purchases [sample data]", context)
            self.assertIn("Receipt | 2026-12-05 | Roni ABC | 3987 HUF\n  - Dreher Gold ×4 | 1800 HUF", context)
            self.assertIn("Receipt | 2026-12-03 | Lidl | 2290 HUF\n  - Dreher Meggy | 500 HUF", context)
            self.assertIn("Receipt | unknown purchase date | SPAR | unknown receipt total\n  - Dreher Zero | unknown price", context)
            self.assertNotIn("Receipt | 2026-12-06", context)

            for query in ("Milyen sört vettem 2026. december 5-én?", "Tegnap vettem sört?"):
                with self.subTest(query=query):
                    context = build_personal_context_for_prompt(
                        root, query, as_of=date(2026, 12, 6), persist_cache=False,
                    )
                    matches = context.split("Matched saved receipts", 1)[1]
                    self.assertIn("Receipt | 2026-12-05 | Roni ABC | 3987 HUF\n  - Dreher Gold ×4 | 1800 HUF", matches)
                    for unrelated in ("Dreher Meggy", "Dreher Zero", "DRS"):
                        self.assertNotIn(unrelated, matches)

    def test_grounded_history_turns_are_preserved_for_followups(self) -> None:
        from types import SimpleNamespace
        from unittest.mock import patch
        import warren_chat

        captured_contents = []

        class _FakeModels:
            def generate_content(self, *, model, contents, config):
                captured_contents.extend(contents)
                return SimpleNamespace(text="Follow-up answer", candidates=[])

        class _FakeClient:
            def __init__(self, **_kw):
                self.models = _FakeModels()

            def __enter__(self):
                return self

            def __exit__(self, *_a):
                return False

        fake_types = SimpleNamespace(
            Content=lambda **kw: kw,
            Part=SimpleNamespace(from_text=lambda text: {"text": text}),
            GenerateContentConfig=lambda **kw: kw,
            Tool=lambda **kw: kw,
            GoogleSearch=lambda: {"search": True},
            HttpOptions=lambda **kw: kw,
            HttpRetryOptions=lambda **kw: kw,
        )
        fake_genai = SimpleNamespace(Client=_FakeClient)
        history = [
            warren_chat.ChatMessage(1, "user", "Analyze my habits over the last 30 days."),
            warren_chat.ChatMessage(2, "model", "1. Insight A. 2. Insight B. 3. Insight C.", grounded=True),
        ]
        with patch.object(warren_chat, "genai", fake_genai), patch.object(warren_chat, "types", fake_types):
            reply = warren_chat.ask_gemini("Tell me more about #2", history, api_key="k", location=None)
        self.assertEqual(reply.text, "Follow-up answer")
        # Prior grounded exchange (2 entries) + new user turn (1 entry) == 3
        self.assertEqual(len(captured_contents), 3)
        self.assertEqual(captured_contents[1]["parts"][0]["text"], "1. Insight A. 2. Insight B. 3. Insight C.")

    def test_home_view_renders_real_7d_spend_and_no_pdf_label(self) -> None:
        from home_view import HomeSnapshot, create_home_view

        async def _noop(_idx: int) -> None:
            return None

        for pal in (LIGHT_PALETTE, DARK_PALETTE):
            snap = HomeSnapshot(
                has_calendar=True,
                next_event="Lunch",
                next_event_time="12:00–12:30",
                free_window="16:00–20:00",
                health="7h 12m sleep · 8,420 steps",
                spending="64,250 HUF",
            )
            home_ctrl, rebuild = create_home_view(lambda p=pal: p, lambda: snap, _noop, is_android=True)
            rebuild()
            texts = _collect_texts_and_check_layout(home_ctrl, self)
            self.assertIn("64,250 HUF", texts)
            self.assertIn("Next free window · 16:00–20:00", texts)
            self.assertIn("Lunch", texts)
            self.assertFalse(any("pdf" in t.lower() for t in texts))

    def test_empty_personal_db_falls_back_to_synthetic_db_and_anchors_out_of_window_dates(self) -> None:
        from datetime import date
        from llm_analytics.analytics_engine import build_analytics_snapshot
        from llm_analytics.llm_context import build_llm_briefing

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fin_dir = root / "finance-statements"
            fin_dir.mkdir(parents=True, exist_ok=True)
            schema = (
                "CREATE TABLE statement_observation (started_local TEXT, description TEXT, "
                "amount_minor INTEGER, fee_minor INTEGER, currency TEXT, classification TEXT, "
                "direction TEXT, status TEXT)"
            )
            # 1) Empty personal DB (previously shadowed synthetic DB!)
            with closing(sqlite3.connect(fin_dir / "revolut-statement-personal-v1.sqlite3")) as db, db:
                db.execute(schema)
            # 2) Populated synthetic DB with dates far outside 'today' (e.g. Sept-Oct 2025 vs as_of=2026-04-15)
            with closing(sqlite3.connect(fin_dir / "revolut-statement-synthetic-v1.sqlite3")) as db, db:
                db.execute(schema)
                db.execute("INSERT INTO statement_observation VALUES ('2025-09-10 12:00:00', 'Lidl', -450000, 0, 'HUF', 'card', 'out', 'completed')")
                db.execute("INSERT INTO statement_observation VALUES ('2025-10-12 15:00:00', 'Aldi', -320000, 0, 'HUF', 'card', 'out', 'completed')")

            snap = build_analytics_snapshot(root, as_of=date(2026, 4, 15))
            self.assertEqual(snap.total_purchases, 2)
            self.assertEqual(snap.spend_all_time.get("HUF"), 7700.0)
            self.assertEqual(snap.analysis_window_end, date(2025, 10, 12))
            self.assertEqual(snap.spend_30d.get("HUF"), 3200.0)
            self.assertEqual(len(snap.monthly_totals), 2)

            briefing = build_llm_briefing(snap, user_prompt="How much did I spend at Lidl?", storage_root=root)
            self.assertIn("7,700 HUF", briefing)
            self.assertIn("2025-09", briefing)
            self.assertIn("2025-10", briefing)
            self.assertIn("Lidl", briefing)

    def test_notification_tracking_has_no_15_min_timeout(self) -> None:
        capture_path = (
            APP_ROOT
            / "extensions"
            / "warren_finance_notifications"
            / "src"
            / "flutter"
            / "warren_finance_notifications"
            / "android"
            / "src"
            / "main"
            / "kotlin"
            / "com"
            / "warren"
            / "financenotifications"
            / "CaptureRuntime.kt"
        )
        if sys.platform == "win32":
            # The packaged extension path can exceed the Win32 path limit inside a checkout.
            capture_path = Path("\\\\?\\" + str(capture_path))
        capture_kt = capture_path.read_text(encoding="utf-8")
        self.assertIn("Long.MAX_VALUE", capture_kt)
        tracking_py = (APP_ROOT / "finance_tracking.py").read_text(encoding="utf-8")
        self.assertNotIn("15 min", tracking_py)
        self.assertNotIn("15 minutes", tracking_py)

    def test_fresh_storage_auto_seeds_sample_data_for_chat_while_home_excludes_sample(self) -> None:
        from llm_analytics.readers import load_finance_observations

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Home calls include_sample=False -> must stay empty when no personal statement exists
            self.assertEqual(load_finance_observations(root, include_sample=False), [])

            # Chat calls build_personal_context_for_prompt (include_sample=True) -> auto-seeds & reads sample CSV
            ctx = build_personal_context_for_prompt(
                root, "How much did I spend at Lidl in the last 30 days?"
            )
            self.assertIn("218 purchases [sample data]", ctx)
            self.assertIn("809,070 HUF", ctx)
            self.assertIn("Lidl", ctx)
            self.assertTrue((root / "finance-statements" / "revolut-statement-synthetic-v1.sqlite3").is_file())


if __name__ == "__main__":
    unittest.main()
