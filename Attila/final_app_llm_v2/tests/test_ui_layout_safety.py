"""Flet 1.1.4 layout safety linter across Light & Dark modes for Warren UI_integration."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock

import flet as ft

APP_ROOT = Path(__file__).resolve().parent.parent
if str(APP_ROOT) not in sys.path:
    sys.path.insert(0, str(APP_ROOT))

from calendar_sync import CalendarConfig, CalendarStore, local_tz, parse_ics_text
from calendar_view import create_calendar_view
from chat_view import create_chat_view
from finance_host_view import FinanceHostController
from health_host_view import HealthHostController
from home_view import HomeSnapshot, create_home_view
from theme import DARK_PALETTE, LIGHT_PALETTE, ThemePalette, build_brand_title, build_card, build_pill_button
from warren_chat import ChatStore

SAMPLE_ICS = (
    "BEGIN:VCALENDAR\r\n"
    "VERSION:2.0\r\n"
    "BEGIN:VEVENT\r\n"
    "UID:evt-1@warren\r\n"
    "DTSTART;TZID=Europe/Budapest:20261206T090000\r\n"
    "DTEND;TZID=Europe/Budapest:20261206T110000\r\n"
    "SUMMARY:Projekt megbeszélés\r\n"
    "LOCATION:Budapest\r\n"
    "END:VEVENT\r\n"
    "END:VCALENDAR\r\n"
)


class TestUiLayoutSafety(unittest.TestCase):
    def _assert_layout_safe(self, ctrl: ft.Control, *, in_scroll: bool = False) -> list[str]:
        """Assert zero expand=False and zero expand=True inside scrollable Columns."""
        texts: list[str] = []
        self.assertIsNot(getattr(ctrl, "expand", None), False, f"expand=False found on {ctrl!r}")
        if isinstance(ctrl, ft.Text) and isinstance(ctrl.value, str):
            texts.append(ctrl.value)
        if isinstance(getattr(ctrl, "content", None), str):
            texts.append(ctrl.content)
        if isinstance(ctrl, ft.Column):
            now_scroll = in_scroll or (ctrl.scroll is not None)
            for child in ctrl.controls or []:
                if now_scroll:
                    self.assertFalse(
                        bool(getattr(child, "expand", None)),
                        f"Unbounded expand=True child {child!r} inside scrollable Column",
                    )
                texts.extend(self._assert_layout_safe(child, in_scroll=now_scroll))
        elif isinstance(ctrl, (ft.Row, ft.ListView)):
            for child in ctrl.controls or []:
                texts.extend(self._assert_layout_safe(child, in_scroll=in_scroll))
        elif isinstance(getattr(ctrl, "content", None), ft.Control):
            texts.extend(self._assert_layout_safe(ctrl.content, in_scroll=in_scroll))
        return texts

    def test_theme_helpers_never_emit_expand_false(self) -> None:
        for pal in (LIGHT_PALETTE, DARK_PALETTE):
            btn = build_pill_button("Test", pal, expand=False)
            self.assertIsNone(btn.expand)
            card = build_card(ft.Text("Body"), pal, expand=False)
            self.assertIsNone(card.expand)
            header = build_brand_title("Home", pal)
            self._assert_layout_safe(header)

    def test_home_health_finance_and_calendar_views_safe_in_light_and_dark(self) -> None:
        async def _noop(*_args) -> None:
            return None

        mock_page = MagicMock(spec=ft.Page)
        mock_picker = MagicMock(spec=ft.FilePicker)

        for pal in (LIGHT_PALETTE, DARK_PALETTE):
            with tempfile.TemporaryDirectory() as tmp:
                tmp_path = Path(tmp)
                get_pal = lambda p=pal: p  # noqa: E731

                # 1) Home view
                snap = HomeSnapshot(
                    has_calendar=True,
                    next_event="Project meeting",
                    next_event_time="12:00–13:00",
                    free_window="14:00–17:30",
                    health="4,800 steps",
                    spending="8,200 HUF",
                )
                home_ctrl, rebuild_home = create_home_view(get_pal, lambda: snap, _noop, is_android=True)
                rebuild_home()
                home_texts = self._assert_layout_safe(home_ctrl)
                self.assertIn("Today", home_texts)
                self.assertIn("Ask Warren", home_texts)
                self.assertIn("Scan receipt", home_texts)

                # 2) Calendar view (empty & populated)
                cal_store = CalendarStore(tmp_path / "calendar.sqlite3")
                cal_cfg = CalendarConfig()
                cal_ctrl, reload_cal = create_calendar_view(
                    mock_page,
                    cal_store,
                    lambda: cal_cfg,
                    _noop,
                    _noop,
                    _noop,
                    is_android=True,
                    get_palette=get_pal,
                )
                reload_cal()
                empty_texts = self._assert_layout_safe(cal_ctrl)
                self.assertIn("Connect calendar", empty_texts)

                cal_cfg = CalendarConfig(use_device_calendar=True)
                ics = SAMPLE_ICS.replace("20261206", datetime.now(local_tz()).strftime("%Y%m%d"))
                cal_store.replace_events(parse_ics_text(ics, source="phone"))
                reload_cal("Synced 1 event")
                pop_texts = self._assert_layout_safe(cal_ctrl)
                self.assertIn("Projekt megbeszélés", pop_texts)

                # 3) Health host wrapper (desktop fallback mode)
                health_host = HealthHostController(
                    mock_page, tmp_path, get_pal, is_android=False, on_back_home=_noop
                )
                self._assert_layout_safe(health_host.control)

                # 4) Finance host wrapper (desktop fallback mode)
                finance_host = FinanceHostController(
                    mock_page, tmp_path, mock_picker, get_pal, is_android=False, on_open_import=_noop
                )
                self._assert_layout_safe(finance_host.control)

                # 5) Warren Chat view (standalone Gemini UI)
                chat_store = ChatStore(tmp_path / "chat.sqlite3")
                chat_ctrl, chat_header, _actions, refresh_chat = create_chat_view(
                    mock_page, chat_store, lambda: "", get_palette=get_pal
                )
                refresh_chat()
                chat_texts = self._assert_layout_safe(chat_ctrl)
                self._assert_layout_safe(chat_header)
                self.assertIn("What would you like to ask?", chat_texts)


def _run_coro(coro):
    """Drive an immediately-resolving coroutine without OS socketpair (sandbox-safe on Windows)."""
    try:
        coro.send(None)
    except StopIteration as done:
        return done.value
    raise AssertionError("Coroutine unexpectedly yielded a pending future during offline boot test")


class TestFullAppBootAndDrawer(unittest.TestCase):
    def test_main_boots_walks_all_7_drawer_sections_and_toggles_theme(self) -> None:
        from types import SimpleNamespace
        from unittest.mock import patch
        import main

        async def _noop_async(*_a, **_kw) -> None:
            return None

        with tempfile.TemporaryDirectory() as tmp:
            page = MagicMock(spec=ft.Page)
            page.platform = ft.PagePlatform.WINDOWS
            page.views = [ft.View()]
            page.show_drawer = _noop_async
            page.close_drawer = _noop_async

            with patch.object(main, "OUTPUT_DIR", Path(tmp)), patch.object(main, "fss", None):
                _run_coro(main.main(page))
                # Starts on Home (selected_index == 0) in Light Security Print mode
                self.assertEqual(page.drawer.selected_index, 0)
                self.assertEqual(page.theme_mode, ft.ThemeMode.LIGHT)

                # Walk all 7 Hamburger Drawer destinations
                for idx in range(7):
                    _run_coro(page.drawer.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=idx))))
                    self.assertEqual(page.drawer.selected_index, idx)

                root = page.add.call_args.args[0]
                profile = root.content.controls[0].content.content.content
                switch = next(control for control in profile.controls if isinstance(control, ft.Switch))
                self.assertEqual(page.appbar.actions, [])
                _run_coro(switch.on_change(SimpleNamespace(control=SimpleNamespace(value=True))))
                self.assertEqual(page.theme_mode, ft.ThemeMode.DARK)
                self.assertEqual(page.drawer.controls[0].content.controls[-1].color, DARK_PALETTE.ink)
                self.assertEqual(page.drawer.controls[1].color, DARK_PALETTE.line)
                for idx in range(7):
                    _run_coro(page.drawer.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=idx))))
                    self.assertEqual(page.drawer.selected_index, idx)
                _run_coro(switch.on_change(SimpleNamespace(control=SimpleNamespace(value=False))))
                self.assertEqual(page.theme_mode, ft.ThemeMode.LIGHT)
                self.assertEqual(page.drawer.controls[0].content.controls[-1].color, LIGHT_PALETTE.ink)
                self.assertEqual(page.drawer.controls[1].color, LIGHT_PALETTE.line)


class TestCalendarProfile(unittest.IsolatedAsyncioTestCase):
    async def test_sync_now_keeps_the_selected_account(self) -> None:
        from types import SimpleNamespace
        from unittest.mock import AsyncMock, patch
        import main

        page = MagicMock(spec=ft.Page)
        page.platform = ft.PagePlatform.ANDROID
        page.views = [ft.View()]
        page.close_drawer = AsyncMock()
        device = SimpleNamespace(
            request_permission=AsyncMock(return_value="granted"),
            read_events=AsyncMock(return_value={"status": "ok", "events": []}),
        )
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(os.environ, {"FLET_APP_STORAGE_DATA": tmp}),
            patch.object(main, "fss", None),
            patch.object(main, "DeviceCalendar", return_value=device),
        ):
            await main.main(page)
            await page.drawer.on_change(SimpleNamespace(control=SimpleNamespace(selected_index=6)))
            root = page.add.call_args.args[0]
            profile = root.content.controls[0].content.content.content
            connect = profile.controls[-1].controls[0]
            await connect.on_click(None)
            chooser = page.show_dialog.call_args.args[0]
            chooser.content.controls[0].value = "selected@example.com"
            await chooser.actions[-1].on_click(None)
            self.assertEqual(connect.content, "Sync now")
            await connect.on_click(None)
            self.assertEqual(
                [call.kwargs["account_email"] for call in device.read_events.await_args_list],
                ["selected@example.com", "selected@example.com"],
            )


if __name__ == "__main__":
    unittest.main()
