"""Offline tests for LLM analytics integration and upgraded Warren Chat UI."""

from __future__ import annotations

import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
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
    def test_starter_prompts_include_analyze_me_fourth_option(self) -> None:
        labels = [label for label, _ in STARTER_PROMPTS]
        self.assertEqual(len(labels), 4)
        self.assertIn("Analyze me", labels)
        analyze_prompt = dict(STARTER_PROMPTS)["Analyze me"]
        self.assertIn("[time period]", analyze_prompt)
        self.assertIn("3 brief insights", analyze_prompt)

    def test_simplified_location_dialog_and_quick_prompt_tray_in_light_and_dark(self) -> None:
        for pal in (LIGHT_PALETTE, DARK_PALETTE):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                page = MagicMock(spec=ft.Page)
                page.platform = ft.PagePlatform.ANDROID
                store = ChatStore(root / "chats" / "history.sqlite3")
                view, header, _actions, refresh_fn = create_chat_view(
                    page,
                    store,
                    lambda: "demo-key",
                    get_palette=lambda p=pal: p,
                    storage_root=root,
                )
                refresh_fn()
                _collect_texts_and_check_layout(view, self)
                _collect_texts_and_check_layout(header, self)

                # Toolbar row is view.controls[3]: [location_button, data_pill_slot, shortcuts]
                toolbar = view.controls[3]
                location_btn, data_pill_slot, shortcuts_btn = toolbar.controls
                composer = view.controls[4].controls[0]

                # 1) Open simplified location dialog
                _run_coro(location_btn.on_click(None))
                dlg = page.show_dialog.call_args.args[0]
                dlg_texts = _collect_texts_and_check_layout(dlg.content, self)
                action_labels = [getattr(a, "content", "") for a in dlg.actions]
                self.assertIn("Use device location", dlg_texts)
                self.assertIn("Set", action_labels)
                self.assertNotIn("Use city", action_labels)

                # 2) Toggle Quick Prompts tray above composer
                quick_tray_slot = view.controls[2]
                self.assertFalse(quick_tray_slot.visible)
                _run_coro(shortcuts_btn.on_click(None))
                self.assertTrue(quick_tray_slot.visible)
                tray_texts = _collect_texts_and_check_layout(quick_tray_slot, self)
                self.assertIn("QUICK PROMPTS", tray_texts)
                self.assertIn("Analyze me", tray_texts)

                # 3) Tap 'Analyze me' -> period chips appear -> tap 'Last 30 days'
                tray_col = quick_tray_slot.content.content
                prompt_row = tray_col.controls[1]
                analyze_btn = next(b for b in prompt_row.controls if getattr(b, "content", "") == "Analyze me")
                _run_coro(analyze_btn.on_click(None))
                expanded_texts = _collect_texts_and_check_layout(quick_tray_slot, self)
                self.assertIn("Last 7 days", expanded_texts)
                self.assertIn("Last 30 days", expanded_texts)
                self.assertIn("Custom period", expanded_texts)

                period_row = quick_tray_slot.content.content.controls[-1]
                last_30_btn = next(b for b in period_row.controls if getattr(b, "content", "") == "Last 30 days")
                _run_coro(last_30_btn.on_click(None))
                self.assertFalse(quick_tray_slot.visible)
                self.assertIn("last 30 days", composer.value)
                self.assertIn("3 brief insights", composer.value)

                # 4) Toggle My Data pill ON -> OFF -> ON
                self.assertEqual(data_pill_slot.content.content.value, "My Data: ON")
                _run_coro(data_pill_slot.content.on_click(None))
                self.assertEqual(data_pill_slot.content.content.value, "My Data: OFF")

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


if __name__ == "__main__":
    unittest.main()
