"""Offline unit, adapter-contract, and Flet UI smoke tests for Warren UI (v004).

Covers ``Attila/user_interface/`` and ``Attila/user_interface/mock_sheets/``
using Python's stdlib ``unittest`` (also auto-discovered by ``pytest``).
Runs 100% offline with zero Google credentials, zero network calls, and no GUI window.
"""

from __future__ import annotations

import ast
import csv
import dataclasses
import io
import json
import re
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from datetime import date, datetime
from pathlib import Path

import flet as ft
from PIL import Image

# Ensure repository root is importable regardless of working directory.
_TESTS_DIR = Path(__file__).resolve().parent
_ATTILA_DIR = _TESTS_DIR.parent
_REPO_ROOT = _ATTILA_DIR.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from Attila.calendar_integration.tz_utils import get_budapest_tz
from Attila.shared.models import (
    DailyHealthMetrics,
    DealRecommendation,
    PublicEvent,
    SpendingEntry,
    StressPeriod,
    WorkDaySummary,
)
from Attila.shared.protocols import (
    DealsProvider,
    EventsProvider,
    HealthProvider,
    ReceiptProvider,
)
from Attila.user_interface._paths import get_mock_sheets_dir
from Attila.user_interface.adapters import (
    CalendarAdapter,
    CalendarLoadResult,
    CoachContext,
    CoachProvider,
    CoachReply,
    CsvDealsAdapter,
    CsvEventsAdapter,
    CsvHealthAdapter,
    CsvReceiptsAdapter,
    FinancialPlan,
    FixedBill,
    MatchedPublicEvent,
    MockCoachProvider,
    PlannerStore,
    ProfileStore,
    UserProfile,
    build_compact_context,
)
from Attila.user_interface.app import build_view_for_index
from Attila.user_interface.charts import (
    build_brand_wave_png,
    build_brand_wave_svg,
    build_overlay_chart_png,
    build_overlay_chart_svg,
    build_savings_trend_png,
    build_savings_trend_svg,
    build_spending_trend_png,
    build_spending_trend_svg,
    build_stacked_subplots_png,
    build_stacked_subplots_svg,
)
from Attila.user_interface.state import (
    AppState,
    CorrelationStats,
    DayRecord,
    compute_daily_savings_series,
)
from Attila.user_interface.theme import (
    DARK_THEME,
    LIGHT_THEME,
    WarrenTheme,
    get_brand_logo_path,
    get_theme,
)
from Attila.user_interface.views import (
    build_coach_view,
    build_dashboard_view,
    build_profile_view,
    build_schedule_view,
    build_settings_view,
    build_spending_deals_view,
)

SIXTY_DAY_START = date(2026, 11, 1)
SIXTY_DAY_END = date(2026, 12, 30)
SIXTY_DAY_COUNT = 60

_EXTERNAL_URL_RE = re.compile(
    r"(?:https?://|//(?:cdn|fonts|unpkg|jsdelivr|cdnjs))",
    re.IGNORECASE,
)
_IMAGE_EXT_RE = re.compile(r"\.(?:png|jpe?g|gif|webp|bmp|ico)\b", re.IGNORECASE)
_HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


class TestMockSheets(unittest.TestCase):
    """Verify the 4 mock CSV datasets under ``Attila/user_interface/mock_sheets/``."""

    def setUp(self) -> None:
        self.sheets_dir = get_mock_sheets_dir()
        self.assertTrue(self.sheets_dir.is_dir(), f"Missing mock_sheets dir: {self.sheets_dir}")

    def _read_csv_rows(self, filename: str) -> tuple[list[str], list[dict[str, str]]]:
        path = self.sheets_dir / filename
        self.assertTrue(path.is_file(), f"Missing mock sheet: {path}")
        with path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            fieldnames = list(reader.fieldnames or [])
            rows = list(reader)
        return fieldnames, rows

    def test_health_daily_csv_has_60_days_in_range(self) -> None:
        fieldnames, rows = self._read_csv_rows("health_daily.csv")
        self.assertIn("date", fieldnames)
        self.assertIn("steps", fieldnames)
        self.assertIn("sleep_hours", fieldnames)
        self.assertEqual(len(rows), SIXTY_DAY_COUNT)

        dates = [date.fromisoformat(r["date"]) for r in rows]
        self.assertEqual(min(dates), SIXTY_DAY_START)
        self.assertEqual(max(dates), SIXTY_DAY_END)
        self.assertEqual(len(set(dates)), SIXTY_DAY_COUNT)

        for r in rows:
            self.assertGreater(int(r["steps"]), 0)
            self.assertGreater(float(r["sleep_hours"]), 0.0)

    def test_spending_log_csv_has_90_plus_rows_and_impulse_spikes(self) -> None:
        fieldnames, rows = self._read_csv_rows("spending_log.csv")
        for col in ("id", "date", "time", "merchant", "category", "amount_huf", "is_impulse_risk"):
            self.assertIn(col, fieldnames)
        self.assertGreaterEqual(len(rows), 90)

        impulse_rows = [
            r for r in rows if (r.get("is_impulse_risk") or "").strip().lower() == "true"
        ]
        self.assertGreater(len(impulse_rows), 0, "Expected is_impulse_risk=true spikes in spending_log.csv")

        for r in rows:
            d = date.fromisoformat(r["date"])
            self.assertGreaterEqual(d, SIXTY_DAY_START)
            self.assertLessEqual(d, SIXTY_DAY_END)
            self.assertGreater(int(float(r["amount_huf"])), 0)

    def test_deals_list_csv_is_text_only_and_has_10_plus_rows(self) -> None:
        fieldnames, rows = self._read_csv_rows("deals_list.csv")
        for col in ("id", "item_name", "usual_store", "usual_price_huf", "best_store", "best_price_huf"):
            self.assertIn(col, fieldnames)
        self.assertGreaterEqual(len(rows), 10)

        raw_text = (self.sheets_dir / "deals_list.csv").read_text(encoding="utf-8")
        self.assertIsNone(
            _EXTERNAL_URL_RE.search(raw_text),
            "deals_list.csv must not contain external URLs",
        )
        self.assertIsNone(
            _IMAGE_EXT_RE.search(raw_text),
            "deals_list.csv must be text/price only with no image asset references",
        )

        for r in rows:
            usual_p = int(float(r["usual_price_huf"]))
            best_p = int(float(r["best_price_huf"]))
            self.assertGreater(best_p, 0)
            self.assertLess(best_p, usual_p)

    def test_public_events_csv_has_8_plus_rows_including_free_food_pizza(self) -> None:
        fieldnames, rows = self._read_csv_rows("public_events.csv")
        for col in ("id", "date", "start_time", "end_time", "title", "location", "cost_huf", "perk"):
            self.assertIn(col, fieldnames)
        self.assertGreaterEqual(len(rows), 8)

        free_events = [r for r in rows if int(float(r["cost_huf"])) == 0]
        self.assertGreater(len(free_events), 0)

        pizza_or_free_food = [
            r
            for r in free_events
            if "pizza" in f"{r['title']} {r['perk']}".lower()
            or "free" in r["perk"].lower()
        ]
        self.assertTrue(
            any("pizza" in f"{r['title']} {r['perk']}".lower() for r in free_events),
            "Expected at least one free-pizza event in public_events.csv",
        )
        self.assertGreater(len(pizza_or_free_food), 0)


class TestUIAdapters(unittest.TestCase):
    """Contract and behavior tests for all UI plug-in adapters."""

    def test_adapters_satisfy_runtime_checkable_protocols(self) -> None:
        self.assertIsInstance(CsvHealthAdapter(), HealthProvider)
        self.assertIsInstance(CsvReceiptsAdapter(), ReceiptProvider)
        self.assertIsInstance(CsvDealsAdapter(), DealsProvider)
        self.assertIsInstance(CsvEventsAdapter(), EventsProvider)
        self.assertIsInstance(MockCoachProvider(), CoachProvider)

    def test_csv_data_adapters_return_typed_records(self) -> None:
        health = CsvHealthAdapter().fetch_daily_metrics(SIXTY_DAY_START, SIXTY_DAY_END)
        self.assertEqual(len(health), SIXTY_DAY_COUNT)
        self.assertTrue(all(isinstance(m, DailyHealthMetrics) for m in health))

        receipts_adapter = CsvReceiptsAdapter()
        spending = receipts_adapter.fetch_spending(SIXTY_DAY_START, SIXTY_DAY_END)
        self.assertGreaterEqual(len(spending), 90)
        self.assertTrue(all(isinstance(s, SpendingEntry) for s in spending))
        self.assertTrue(any(receipts_adapter.is_impulse(s) for s in spending))

        deals_adapter = CsvDealsAdapter()
        deals = deals_adapter.fetch_deals()
        self.assertGreaterEqual(len(deals), 10)
        self.assertTrue(all(isinstance(d, DealRecommendation) for d in deals))
        self.assertTrue(all(d.url == "" for d in deals))

        tz = get_budapest_tz()
        events = CsvEventsAdapter().fetch_public_events(
            datetime(2026, 11, 1, 0, 0, tzinfo=tz),
            datetime(2026, 12, 30, 23, 59, tzinfo=tz),
        )
        self.assertGreaterEqual(len(events), 8)
        self.assertTrue(all(isinstance(e, PublicEvent) for e in events))

    def test_calendar_adapter_mock_mode_loads_60_days_and_2_stress_periods(self) -> None:
        adapter = CalendarAdapter()
        result = adapter.load_schedule(mode="mock")
        self.assertIsInstance(result, CalendarLoadResult)
        self.assertEqual(result.requested_mode, "mock")
        self.assertEqual(result.active_mode, "mock")
        self.assertFalse(result.used_fallback)
        self.assertEqual(len(result.summaries), SIXTY_DAY_COUNT)
        self.assertTrue(all(isinstance(s, WorkDaySummary) for s in result.summaries))
        self.assertGreaterEqual(len(result.stress_periods), 2)
        self.assertTrue(all(isinstance(sp, StressPeriod) for sp in result.stress_periods))

    def test_calendar_adapter_google_mode_without_credentials_falls_back_to_mock(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            adapter = CalendarAdapter(
                credentials_path=Path(tmpdir) / "missing_credentials.json",
                token_path=Path(tmpdir) / "missing_token.json",
                db_path=":memory:",
            )
            result = adapter.load_schedule(mode="google")

        self.assertEqual(result.requested_mode, "google")
        self.assertEqual(result.active_mode, "mock")
        self.assertTrue(result.used_fallback)
        self.assertIn("fallback", result.status_message.lower())
        self.assertEqual(len(result.summaries), SIXTY_DAY_COUNT)
        self.assertGreaterEqual(len(result.stress_periods), 2)

    def test_events_adapter_matches_events_to_real_calendar_free_slots(self) -> None:
        cal_result = CalendarAdapter().load_schedule(mode="mock")
        events_adapter = CsvEventsAdapter()
        tz = get_budapest_tz()
        events = events_adapter.fetch_public_events(
            datetime(2026, 11, 1, 0, 0, tzinfo=tz),
            datetime(2026, 12, 30, 23, 59, tzinfo=tz),
        )
        matched = events_adapter.match_events_to_free_slots(events, cal_result.summaries)

        self.assertEqual(len(matched), len(events))
        self.assertTrue(all(isinstance(m, MatchedPublicEvent) for m in matched))

        fitting = [m for m in matched if m.fits_free_slot]
        self.assertGreater(len(fitting), 0, "Expected at least one event to fit a real FreeSlot")
        for m in fitting:
            self.assertIsNotNone(m.matching_slot)
            assert m.matching_slot is not None
            self.assertLessEqual(m.matching_slot.start, m.event.start)
            self.assertLessEqual(m.event.end, m.matching_slot.end)

        self.assertTrue(any(m.is_free_pizza for m in matched))

    def test_coach_context_is_compact_and_mock_coach_cites_real_numbers(self) -> None:
        state = AppState()
        ctx = build_compact_context(state)
        self.assertIsInstance(ctx, CoachContext)

        serialized = json.dumps(dataclasses.asdict(ctx), ensure_ascii=False)
        self.assertLess(
            len(serialized),
            4000,
            f"CoachContext must stay compact (<4000 chars), got {len(serialized)}",
        )

        coach = MockCoachProvider()

        # Check-purchase while stressed -> PAUSE or SWAP citing real context stats
        stressed_reply = coach.check_purchase(
            item="Late-night burger",
            price_huf=3400,
            mood="Stressed",
            context=ctx,
        )
        self.assertIsInstance(stressed_reply, CoachReply)
        self.assertEqual(stressed_reply.verdict, "PAUSE")
        self.assertTrue(stressed_reply.headline)
        self.assertTrue(stressed_reply.message)
        self.assertIn(f"{ctx.treat_cap_huf:,}", stressed_reply.message)
        self.assertIn(f"{ctx.stress_avg_steps:,}", stressed_reply.message)
        self.assertTrue(len(stressed_reply.cited_metrics) >= 2)

        # Check-purchase when planned -> GO AHEAD
        planned_reply = coach.check_purchase(
            item="Weekly oats & chicken",
            price_huf=2500,
            mood="Planned",
            context=ctx,
        )
        self.assertEqual(planned_reply.verdict, "GO AHEAD")
        self.assertIn(f"{ctx.weekly_budget_huf:,}", planned_reply.message)

        # Ask questions across all intent branches
        for question in (
            "Why did I spend more in December?",
            "When is my next free window or pizza event?",
            "How are my steps linked to spending?",
            "Give me a summary",
        ):
            ans = coach.ask(question, ctx)
            self.assertIsInstance(ans, CoachReply)
            self.assertTrue(ans.verdict)
            self.assertTrue(ans.headline)
            self.assertTrue(ans.message)
            self.assertTrue(ans.alternative)
            self.assertTrue(ans.cited_metrics)

        nudge = coach.generate_daily_nudge(ctx)
        self.assertTrue(nudge)
        self.assertIn(f"{ctx.treat_cap_huf:,}", nudge)

        plain_reply = coach.reply("Why did I spend more during exams?", ctx)
        self.assertIn(f"{ctx.stress_avg_steps:,}", plain_reply)


class TestAppStateAndTheme(unittest.TestCase):
    """Verify ``AppState`` 60-day loading, stress correlations, and ``WarrenTheme`` palettes."""

    def test_app_state_loads_60_days_and_computes_behavioral_correlations(self) -> None:
        state = AppState()
        self.assertEqual(len(state.days), SIXTY_DAY_COUNT)
        self.assertEqual(len(state.summaries), SIXTY_DAY_COUNT)
        self.assertEqual(len(state.health_metrics), SIXTY_DAY_COUNT)
        self.assertGreaterEqual(len(state.spending_entries), 90)
        self.assertGreaterEqual(len(state.deals), 10)
        self.assertGreaterEqual(len(state.public_events), 8)
        self.assertGreaterEqual(len(state.stress_periods), 2)
        self.assertTrue(state.daily_nudge)
        self.assertTrue(all(isinstance(d, DayRecord) for d in state.days))

        corr = state.correlation
        self.assertIsInstance(corr, CorrelationStats)
        self.assertGreater(corr.normal_days, 0)
        self.assertGreater(corr.stress_days, 0)
        self.assertEqual(corr.normal_days + corr.stress_days, SIXTY_DAY_COUNT)

        # Negative steps change during stress/exam periods
        self.assertLess(corr.stress_avg_steps, corr.normal_avg_steps)
        self.assertGreater(corr.steps_drop_pct, 0.0)

        # Positive impulse-spending surge during stress/exam periods
        self.assertGreater(corr.stress_daily_impulse_huf, corr.normal_daily_impulse_huf)
        self.assertGreater(corr.impulse_increase_pct, 0.0)

        # Window slicing & theme toggling helpers
        state.window_days = 7
        self.assertEqual(len(state.get_window_days()), 7)
        state.window_days = 30
        self.assertEqual(len(state.get_window_days()), 30)
        state.window_days = 60
        self.assertEqual(len(state.get_window_days()), 60)
        self.assertEqual(len(state.get_week_days(1)), 7)

        self.assertEqual(state.theme_mode, "light")
        state.toggle_theme()
        self.assertEqual(state.theme_mode, "dark")
        state.toggle_theme()
        self.assertEqual(state.theme_mode, "light")

        statuses = state.get_plugin_statuses()
        self.assertEqual(len(statuses), 5)

    def test_light_and_dark_theme_palettes_have_valid_hex_and_distinct_surfaces(self) -> None:
        self.assertIsInstance(LIGHT_THEME, WarrenTheme)
        self.assertIsInstance(DARK_THEME, WarrenTheme)
        self.assertEqual(get_theme("light"), LIGHT_THEME)
        self.assertEqual(get_theme("dark"), DARK_THEME)
        self.assertFalse(LIGHT_THEME.is_dark)
        self.assertTrue(DARK_THEME.is_dark)

        hex_fields = (
            "bg",
            "surface",
            "surface_alt",
            "rail_bg",
            "border",
            "text_primary",
            "text_secondary",
            "text_muted",
            "navy",
            "blue_primary",
            "blue_bright",
            "lime",
            "lime_text",
            "lime_soft",
            "stress_low",
            "stress_moderate",
            "stress_high",
            "stress_critical",
            "chart_grid",
            "chart_axis",
            "chart_bar_normal",
            "chart_bar_impulse",
            "chip_bg",
            "danger_bg",
            "warning_bg",
            "success_bg",
        )
        for palette in (LIGHT_THEME, DARK_THEME):
            for field_name in hex_fields:
                value = getattr(palette, field_name)
                self.assertRegex(
                    value,
                    _HEX_COLOR_RE,
                    f"{palette.mode}.{field_name} has invalid hex color: {value!r}",
                )

        self.assertNotEqual(LIGHT_THEME.bg, DARK_THEME.bg)
        self.assertNotEqual(LIGHT_THEME.surface, DARK_THEME.surface)
        self.assertNotEqual(LIGHT_THEME.text_primary, DARK_THEME.text_primary)

    def test_brand_logo_path_resolves_to_existing_image(self) -> None:
        logo_path = get_brand_logo_path()
        self.assertIsNotNone(logo_path, "get_brand_logo_path() must resolve to an existing logo image")
        assert logo_path is not None
        self.assertTrue(logo_path.is_file(), f"Logo path does not exist: {logo_path}")
        self.assertIn(logo_path.name, ("warren_logo_extracted.png", "warren-logo.png"))

    def test_everyday_tone_has_zero_elte_or_critical_risk_window(self) -> None:
        forbidden_re = re.compile(r"elte|critical\s+risk\s+window", re.IGNORECASE)
        csv_files = sorted(get_mock_sheets_dir().glob("*.csv"))
        self.assertGreaterEqual(len(csv_files), 4)

        ui_dir = _ATTILA_DIR / "user_interface"
        top_level_py = [
            ui_dir / name for name in ("app.py", "state.py", "theme.py", "charts.py")
        ]
        for path in top_level_py:
            self.assertTrue(path.is_file(), f"Missing promoted UI file: {path}")

        adapter_py = sorted(
            p for p in (ui_dir / "adapters").glob("*.py") if "__pycache__" not in p.parts
        )
        view_py = sorted(
            p for p in (ui_dir / "views").glob("*.py") if "__pycache__" not in p.parts
        )
        self.assertGreater(len(adapter_py), 0)
        self.assertGreater(len(view_py), 0)

        py_files = [*top_level_py, *adapter_py, *view_py]
        for file_path in [*csv_files, *py_files]:
            text = file_path.read_text(encoding="utf-8")
            match = forbidden_re.search(text)
            if match is not None:
                self.fail(f"Forbidden term {match.group(0)!r} found in {file_path}")

    def test_no_nested_duplicate_directories_in_promoted_ui(self) -> None:
        ui_dir = _ATTILA_DIR / "user_interface"
        self.assertFalse(
            (ui_dir / "views" / "views").exists(),
            "Nested duplicate directory Attila/user_interface/views/views must not exist",
        )
        self.assertFalse(
            (ui_dir / "adapters" / "adapters").exists(),
            "Nested duplicate directory Attila/user_interface/adapters/adapters must not exist",
        )

    def test_phone_default_layout_subview_modes_and_layout_toggle(self) -> None:
        state = AppState()
        self.assertEqual(state.layout_mode, "phone")
        self.assertTrue(state.is_phone)
        self.assertEqual(state.dashboard_mode, "dashboard")
        self.assertEqual(state.spending_mode, "overview")

        state.toggle_layout_mode()
        self.assertEqual(state.layout_mode, "laptop")
        self.assertFalse(state.is_phone)

        state.toggle_layout_mode()
        self.assertEqual(state.layout_mode, "phone")
        self.assertTrue(state.is_phone)

    def test_estimated_savings_positive_and_matches_daily_series(self) -> None:
        state = AppState()
        self.assertGreater(state.estimated_savings_huf, 0)

        cumulative, breakdown = compute_daily_savings_series(
            state.days, state.deals, state.matched_events
        )
        self.assertEqual(len(cumulative), len(state.days))
        self.assertEqual(cumulative[-1], state.estimated_savings_huf)
        self.assertEqual(breakdown, state.savings_breakdown)
        self.assertEqual(sum(breakdown.values()), state.estimated_savings_huf)
        for idx in range(1, len(cumulative)):
            self.assertGreaterEqual(cumulative[idx], cumulative[idx - 1])

        win_total, win_breakdown = state.get_window_savings(state.days)
        self.assertEqual(win_total, state.estimated_savings_huf)
        self.assertEqual(win_breakdown, state.savings_breakdown)

    def test_open_coach_from_bubble_switches_to_coach_and_populates_greeting(self) -> None:
        state = AppState()
        state.active_nav_index = 0
        state.coach_checkin_dismissed = True
        self.assertEqual(state.chat_history, [])

        state.open_coach_from_bubble()
        self.assertEqual(state.active_nav_index, 3)
        self.assertFalse(state.coach_checkin_dismissed)
        self.assertEqual(len(state.chat_history), 1)

        user_prompt, greeting_reply = state.chat_history[0]
        self.assertTrue(user_prompt)
        self.assertIsInstance(greeting_reply, CoachReply)
        self.assertTrue(greeting_reply.headline)
        self.assertTrue(greeting_reply.message)

        ctrl = build_view_for_index(state.active_nav_index, state, lambda: None)
        self.assertIsInstance(ctrl, ft.Control)


class TestSvgCharts(unittest.TestCase):
    """Validate pure-Python SVG charts as well-formed XML with zero external URLs."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.state = AppState()
        cls.days = cls.state.get_window_days()

    def _assert_valid_offline_svg(self, svg_str: str, expected_color: str) -> None:
        self.assertIsInstance(svg_str, str)
        self.assertTrue(svg_str.startswith("<svg"))
        self.assertIn(expected_color, svg_str)
        # Allow the standard W3C SVG XML namespace URI; forbid any external URLs/CDNs.
        svg_without_ns = svg_str.replace('xmlns="http://www.w3.org/2000/svg"', "")
        self.assertIsNone(
            _EXTERNAL_URL_RE.search(svg_without_ns),
            "SVG output must not reference any external CDN or URL",
        )
        root = ET.fromstring(svg_str)
        self.assertTrue(root.tag.endswith("svg"))

    def test_overlay_stacked_and_brand_wave_svgs_valid_xml_in_light_and_dark(self) -> None:
        for theme in (LIGHT_THEME, DARK_THEME):
            with self.subTest(theme=theme.mode):
                overlay = build_overlay_chart_svg(self.days, theme)
                self._assert_valid_offline_svg(overlay, theme.surface)

                stacked = build_stacked_subplots_svg(self.days, theme)
                self._assert_valid_offline_svg(stacked, theme.surface)

                wave = build_brand_wave_svg(theme)
                self._assert_valid_offline_svg(wave, theme.blue_primary)

    def test_empty_days_svg_fallback_still_valid_xml(self) -> None:
        for theme in (LIGHT_THEME, DARK_THEME):
            overlay_empty = build_overlay_chart_svg([], theme)
            self._assert_valid_offline_svg(overlay_empty, theme.surface)

            stacked_empty = build_stacked_subplots_svg([], theme)
            self._assert_valid_offline_svg(stacked_empty, theme.surface)

    def test_spending_and_savings_trend_svgs_valid_xml_across_themes_and_layouts(self) -> None:
        for theme in (LIGHT_THEME, DARK_THEME):
            for compact in (True, False):
                with self.subTest(theme=theme.mode, compact=compact):
                    spending_svg = build_spending_trend_svg(
                        self.days, theme, compact=compact
                    )
                    self._assert_valid_offline_svg(spending_svg, theme.surface)

                    savings_svg = build_savings_trend_svg(
                        self.days,
                        self.state.deals,
                        self.state.matched_events,
                        theme,
                        compact=compact,
                    )
                    self._assert_valid_offline_svg(savings_svg, theme.surface)

                    spending_empty = build_spending_trend_svg([], theme, compact=compact)
                    self._assert_valid_offline_svg(spending_empty, theme.surface)

                    savings_empty = build_savings_trend_svg(
                        [],
                        self.state.deals,
                        self.state.matched_events,
                        theme,
                        compact=compact,
                    )
                    self._assert_valid_offline_svg(savings_empty, theme.surface)


class TestPngCharts(unittest.TestCase):
    """Validate 2x HiDPI Pillow PNG charts decode cleanly across themes, layouts, and empty data."""

    _PNG_MAGIC = b"\x89PNG\r\n\x1a\n"

    @classmethod
    def setUpClass(cls) -> None:
        cls.state = AppState(
            profile_store=ProfileStore(":memory:"),
            planner_store=PlannerStore(":memory:"),
        )
        cls.days = cls.state.get_window_days()

    def _assert_valid_png(self, data: bytes) -> None:
        self.assertIsInstance(data, bytes)
        self.assertTrue(data.startswith(self._PNG_MAGIC), "PNG output must start with PNG magic bytes")
        with Image.open(io.BytesIO(data)) as img:
            self.assertEqual(img.format, "PNG")
            self.assertGreater(img.width, 0)
            self.assertGreater(img.height, 0)
            img.load()

    def test_all_5_png_charts_valid_across_themes_and_layouts(self) -> None:
        for theme in (LIGHT_THEME, DARK_THEME):
            for compact in (True, False):
                with self.subTest(theme=theme.mode, compact=compact):
                    self._assert_valid_png(
                        build_overlay_chart_png(self.days, theme, compact=compact)
                    )
                    self._assert_valid_png(
                        build_stacked_subplots_png(self.days, theme, compact=compact)
                    )
                    self._assert_valid_png(
                        build_spending_trend_png(self.days, theme, compact=compact)
                    )
                    self._assert_valid_png(
                        build_savings_trend_png(
                            self.days,
                            self.state.deals,
                            self.state.matched_events,
                            theme,
                            compact=compact,
                        )
                    )
                    self._assert_valid_png(
                        build_brand_wave_png(theme, compact=compact)
                    )

    def test_empty_days_png_charts_still_valid(self) -> None:
        for theme in (LIGHT_THEME, DARK_THEME):
            for compact in (True, False):
                with self.subTest(theme=theme.mode, compact=compact):
                    self._assert_valid_png(
                        build_overlay_chart_png([], theme, compact=compact)
                    )
                    self._assert_valid_png(
                        build_stacked_subplots_png([], theme, compact=compact)
                    )
                    self._assert_valid_png(
                        build_spending_trend_png([], theme, compact=compact)
                    )
                    self._assert_valid_png(
                        build_savings_trend_png(
                            [],
                            self.state.deals,
                            self.state.matched_events,
                            theme,
                            compact=compact,
                        )
                    )


class TestProfileStore(unittest.TestCase):
    """Verify SQLite ``ProfileStore`` Guest Mode default, registration, login, and validation."""

    def test_guest_mode_default_in_store_and_app_state(self) -> None:
        store = ProfileStore(":memory:")
        guest = store.get_guest_profile()
        self.assertIsInstance(guest, UserProfile)
        self.assertTrue(guest.is_guest)
        self.assertEqual(guest.id, "guest")
        self.assertEqual(store.list_profiles(), [])

        state = AppState(profile_store=store, planner_store=PlannerStore(":memory:"))
        self.assertTrue(state.current_profile.is_guest)
        self.assertEqual(state.current_profile.id, "guest")

    def test_register_login_list_and_rejection_paths(self) -> None:
        store = ProfileStore(":memory:")

        created = store.register("Alex Nagy", "Alex@Example.com", "secret123")
        self.assertIsInstance(created, UserProfile)
        self.assertFalse(created.is_guest)
        self.assertEqual(created.name, "Alex Nagy")
        self.assertEqual(created.email, "alex@example.com")

        logged_in = store.login("alex@example.com", "secret123")
        self.assertEqual(logged_in.id, created.id)
        self.assertEqual(logged_in.email, created.email)
        self.assertFalse(logged_in.is_guest)

        with self.assertRaises(ValueError):
            store.login("alex@example.com", "wrong-password")

        with self.assertRaises(ValueError):
            store.login("missing@example.com", "secret123")

        with self.assertRaises(ValueError):
            store.register("Duplicate User", "alex@example.com", "otherpass")

        second = store.register("Bela Kiss", "bela@example.com", "pass5678")
        profiles = store.list_profiles()
        self.assertEqual(len(profiles), 2)
        self.assertEqual([p.email for p in profiles], [created.email, second.email])


class TestPlannerStoreAndCoach(unittest.TestCase):
    """Verify ``PlannerStore`` persistence, profile isolation, and ``CoachContext`` wiring."""

    def test_default_starter_plan_has_positive_metrics(self) -> None:
        store = PlannerStore(":memory:")
        plan = store.load_plan("guest")

        self.assertIsInstance(plan, FinancialPlan)
        self.assertEqual(plan.profile_id, "guest")
        self.assertGreater(plan.monthly_income_huf, 0)
        self.assertGreater(len(plan.fixed_bills), 0)
        self.assertTrue(all(isinstance(b, FixedBill) for b in plan.fixed_bills))
        self.assertGreater(plan.total_fixed_bills_huf, 0)
        self.assertGreater(plan.disposable_income_huf, 0)
        self.assertGreater(plan.daily_safe_spend_huf, 0)

    def test_save_plan_and_fixed_bills_persist_and_isolate_by_profile(self) -> None:
        store = PlannerStore(":memory:")

        alpha = store.load_plan("usr_alpha")
        beta_initial = store.load_plan("usr_beta")
        initial_bill_count = len(alpha.fixed_bills)

        alpha.monthly_income_huf = 450_000
        alpha.monthly_savings_goal_huf = 90_000
        store.save_plan(alpha)

        added_bill = store.add_fixed_bill("usr_alpha", "Gym Membership", 15_000, due_day=5)
        self.assertIsInstance(added_bill, FixedBill)
        self.assertEqual(added_bill.name, "Gym Membership")

        alpha_reloaded = store.load_plan("usr_alpha")
        self.assertEqual(alpha_reloaded.monthly_income_huf, 450_000)
        self.assertEqual(alpha_reloaded.monthly_savings_goal_huf, 90_000)
        self.assertEqual(len(alpha_reloaded.fixed_bills), initial_bill_count + 1)
        self.assertIn("Gym Membership", [b.name for b in alpha_reloaded.fixed_bills])
        self.assertEqual(
            alpha_reloaded.disposable_income_huf,
            450_000 - alpha_reloaded.total_fixed_bills_huf - 90_000,
        )
        self.assertEqual(
            alpha_reloaded.daily_safe_spend_huf,
            alpha_reloaded.disposable_income_huf // 30,
        )

        # Profile isolation: usr_beta must remain unaffected by usr_alpha edits
        beta_reloaded = store.load_plan("usr_beta")
        self.assertEqual(beta_reloaded.monthly_income_huf, beta_initial.monthly_income_huf)
        self.assertEqual(beta_reloaded.monthly_savings_goal_huf, beta_initial.monthly_savings_goal_huf)
        self.assertNotIn("Gym Membership", [b.name for b in beta_reloaded.fixed_bills])

        # Delete bill and confirm persistence across reload
        store.delete_fixed_bill(added_bill.id)
        alpha_after_delete = store.load_plan("usr_alpha")
        self.assertEqual(len(alpha_after_delete.fixed_bills), initial_bill_count)
        self.assertNotIn("Gym Membership", [b.name for b in alpha_after_delete.fixed_bills])

    def test_build_compact_context_includes_planner_metrics_and_stays_compact(self) -> None:
        planner_store = PlannerStore(":memory:")
        state = AppState(
            profile_store=ProfileStore(":memory:"),
            planner_store=planner_store,
        )
        plan = state.financial_plan
        plan.monthly_income_huf = 420_000
        plan.monthly_savings_goal_huf = 70_000
        state.financial_plan = planner_store.save_plan(plan)

        ctx = build_compact_context(state)
        self.assertEqual(ctx.monthly_income_huf, state.financial_plan.monthly_income_huf)
        self.assertEqual(ctx.total_fixed_bills_huf, state.financial_plan.total_fixed_bills_huf)
        self.assertEqual(ctx.disposable_income_huf, state.financial_plan.disposable_income_huf)
        self.assertEqual(ctx.daily_safe_spend_huf, state.financial_plan.daily_safe_spend_huf)

        serialized = json.dumps(dataclasses.asdict(ctx), ensure_ascii=False)
        self.assertLess(
            len(serialized),
            4000,
            f"CoachContext must stay compact (<4000 chars), got {len(serialized)}",
        )


class TestFletViewsSmoke(unittest.TestCase):
    """Headless Flet 1.1.4 control-tree smoke tests for all 5 views."""

    def test_all_5_views_build_cleanly_in_light_and_dark_modes_and_chart_modes(self) -> None:
        state = AppState()
        # Populate coach state too so coach_view renders reply cards & chat history
        ctx = build_compact_context(state)
        coach = MockCoachProvider()
        state.last_check_reply = coach.check_purchase("Bubble tea", 1900, "Tired", ctx)
        state.chat_history.append(("Why did I spend more in December?", coach.ask("Why did I spend more in December?", ctx)))
        state.show_receipt_plugin_notice = True

        noop_refresh = lambda: None  # noqa: E731

        builders = [
            ("dashboard_view", build_dashboard_view),
            ("schedule_view", build_schedule_view),
            ("spending_deals_view", build_spending_deals_view),
            ("coach_view", build_coach_view),
            ("settings_view", build_settings_view),
        ]

        for theme_mode in ("light", "dark"):
            state.theme_mode = theme_mode
            for chart_mode in ("overlay", "stacked"):
                state.chart_mode = chart_mode
                for view_name, builder in builders:
                    with self.subTest(
                        theme=theme_mode,
                        chart_mode=chart_mode,
                        view=view_name,
                    ):
                        ctrl = builder(state, noop_refresh)
                        self.assertIsInstance(ctrl, ft.Control)

        # Also smoke-test router helper across all NavigationRail indices 0..4
        for idx in range(5):
            ctrl = build_view_for_index(idx, state, noop_refresh)
            self.assertIsInstance(ctrl, ft.Control)

    def test_all_5_views_smoke_across_phone_laptop_themes_and_submodes(self) -> None:
        state = AppState()
        ctx = build_compact_context(state)
        coach = MockCoachProvider()
        state.chat_history.append(
            ("How did my last 7 days look?", coach.ask("How did my last 7 days look?", ctx))
        )
        state.show_receipt_plugin_notice = True

        noop_refresh = lambda: None  # noqa: E731
        builders = [
            ("dashboard_view", build_dashboard_view),
            ("schedule_view", build_schedule_view),
            ("spending_deals_view", build_spending_deals_view),
            ("coach_view", build_coach_view),
            ("settings_view", build_settings_view),
        ]

        for layout_mode in ("phone", "laptop"):
            state.layout_mode = layout_mode
            for theme_mode in ("light", "dark"):
                state.theme_mode = theme_mode
                for dashboard_mode in ("dashboard", "graphs"):
                    state.dashboard_mode = dashboard_mode
                    chart_modes = ("overlay", "stacked") if dashboard_mode == "graphs" else ("overlay",)
                    for chart_mode in chart_modes:
                        state.chart_mode = chart_mode
                        for spending_mode in ("overview", "graphs"):
                            state.spending_mode = spending_mode
                            for view_name, builder in builders:
                                with self.subTest(
                                    layout_mode=layout_mode,
                                    theme=theme_mode,
                                    dashboard_mode=dashboard_mode,
                                    chart_mode=chart_mode,
                                    spending_mode=spending_mode,
                                    view=view_name,
                                ):
                                    ctrl = builder(state, noop_refresh)
                                    self.assertIsInstance(ctrl, ft.Control)

            for idx in range(5):
                with self.subTest(layout_mode=layout_mode, nav_index=idx):
                    ctrl = build_view_for_index(idx, state, noop_refresh)
                    self.assertIsInstance(ctrl, ft.Control)

    def test_coach_view_does_not_contain_should_i_buy_this(self) -> None:
        coach_view_path = (
            _ATTILA_DIR / "user_interface" / "views" / "coach_view.py"
        )
        self.assertTrue(coach_view_path.is_file(), f"Missing {coach_view_path}")
        source_text = coach_view_path.read_text(encoding="utf-8")
        self.assertNotIn("should i buy this?", source_text.lower())
        self.assertNotIn("should i buy this", source_text.lower())

    def test_schedule_view_does_not_contain_60_day_heatmap_block(self) -> None:
        schedule_view_path = (
            _ATTILA_DIR / "user_interface" / "views" / "schedule_view.py"
        )
        self.assertTrue(schedule_view_path.is_file(), f"Missing {schedule_view_path}")
        source_text = schedule_view_path.read_text(encoding="utf-8")
        lowered = source_text.lower()
        self.assertNotIn("60-day schedule heatmap", lowered)
        self.assertNotIn("60-day heatmap", lowered)
        self.assertIsNone(
            re.search(r"heatmap_tiles|heatmap_card|heatmap_header", source_text, re.IGNORECASE),
            "schedule_view.py must not contain legacy heatmap UI block variables",
        )

        # Strip leading module docstring (which may mention the v004 removal) and ensure no heatmap code remains.
        module_ast = ast.parse(source_text)
        body_start_line = 1
        if (
            module_ast.body
            and isinstance(module_ast.body[0], ast.Expr)
            and isinstance(module_ast.body[0].value, ast.Constant)
            and isinstance(module_ast.body[0].value.value, str)
        ):
            body_start_line = (module_ast.body[0].end_lineno or 1) + 1
        code_without_docstring = "\n".join(source_text.splitlines()[body_start_line - 1 :])
        self.assertNotIn("heatmap", code_without_docstring.lower())

        state = AppState(
            profile_store=ProfileStore(":memory:"),
            planner_store=PlannerStore(":memory:"),
        )
        for tab in ("schedule", "events"):
            state.schedule_tab = tab
            root = build_schedule_view(state, lambda: None)
            for node in self._walk_controls(root):
                if isinstance(node, ft.Text):
                    self.assertNotIn("heatmap", (node.value or "").lower())

    @staticmethod
    def _iter_control_children(ctrl: ft.Control) -> list[ft.Control]:
        children: list[ft.Control] = []
        for attr in (
            "controls",
            "actions",
            "tabs",
            "destinations",
            "rows",
            "columns",
            "cells",
            "segments",
        ):
            val = getattr(ctrl, attr, None)
            if isinstance(val, (list, tuple)):
                for item in val:
                    if isinstance(item, ft.Control):
                        children.append(item)
        for attr in ("content", "leading", "trailing", "title", "subtitle", "icon", "label"):
            val = getattr(ctrl, attr, None)
            if isinstance(val, ft.Control):
                children.append(val)
        return children

    @classmethod
    def _walk_controls(cls, root: ft.Control) -> list[ft.Control]:
        nodes: list[ft.Control] = []
        stack: list[ft.Control] = [root]
        while stack:
            current = stack.pop()
            nodes.append(current)
            children = cls._iter_control_children(current)
            # Push reversed so traversal order stays deterministic top-to-bottom.
            stack.extend(reversed(children))
        return nodes

    def _lint_phone_control_tree(
        self,
        root: ft.Control,
        context_label: str,
        *,
        is_coach: bool = False,
    ) -> None:
        self.assertIsInstance(root, ft.Control)
        all_nodes = self._walk_controls(root)

        for node in all_nodes:
            if not isinstance(node, ft.Row):
                continue

            row_children = list(node.controls or [])

            # Rule A: ft.Row(wrap=True) must never have a direct child with expand set.
            if node.wrap:
                expanded_in_wrap = [
                    c
                    for c in row_children
                    if bool(getattr(c, "expand", None))
                ]
                self.assertEqual(
                    expanded_in_wrap,
                    [],
                    f"Rule A violation in {context_label}: ft.Row(wrap=True) has expanded children {expanded_in_wrap}",
                )

            # Rule B: In Phone mode, a Row with >=2 expanded children may only hold compact KPI cards.
            expanded_children = [
                c
                for c in row_children
                if bool(getattr(c, "expand", None))
            ]
            if len(expanded_children) >= 2:
                for child in expanded_children:
                    subtree = self._walk_controls(child)
                    has_input = any(
                        isinstance(s, (ft.TextField, ft.Dropdown))
                        for s in subtree
                    )
                    self.assertFalse(
                        has_input,
                        f"Rule B violation in {context_label}: side-by-side expanded Row child contains TextField/Dropdown",
                    )
                    text_count = sum(
                        1 for s in subtree if isinstance(s, ft.Text)
                    )
                    self.assertLessEqual(
                        text_count,
                        4,
                        f"Rule B violation in {context_label}: side-by-side expanded Row child has {text_count} (>4) Text controls",
                    )

        # Rule C: In Phone mode coach_view (nav index 3), verify compact IconButton + expand=True TextField.
        if is_coach:
            input_rows = [
                n
                for n in all_nodes
                if isinstance(n, ft.Row)
                and any(
                    isinstance(c, ft.TextField)
                    for c in (n.controls or [])
                )
            ]
            self.assertGreater(
                len(input_rows),
                0,
                "Rule C violation: coach_view in phone mode must render a Row with a TextField",
            )
            for input_row in input_rows:
                row_children = list(input_row.controls or [])
                text_fields = [
                    c for c in row_children if isinstance(c, ft.TextField)
                ]
                icon_buttons = [
                    c for c in row_children if isinstance(c, ft.IconButton)
                ]
                self.assertTrue(
                    any(tf.expand is True for tf in text_fields),
                    "Rule C violation: coach_view phone TextField must set expand=True",
                )
                self.assertGreater(
                    len(icon_buttons),
                    0,
                    "Rule C violation: coach_view phone send control must be a compact ft.IconButton",
                )

    def test_phone_layout_tree_linter(self) -> None:
        state = AppState(
            profile_store=ProfileStore(":memory:"),
            planner_store=PlannerStore(":memory:"),
        )
        ctx = build_compact_context(state)
        coach = MockCoachProvider()
        state.chat_history.append(
            ("How did my last 7 days look?", coach.ask("How did my last 7 days look?", ctx))
        )
        state.show_receipt_plugin_notice = True
        state.layout_mode = "phone"
        noop_refresh = lambda: None  # noqa: E731

        for theme_mode in ("light", "dark"):
            state.theme_mode = theme_mode
            for dashboard_mode in ("dashboard", "graphs"):
                state.dashboard_mode = dashboard_mode
                for spending_mode in ("overview", "graphs"):
                    state.spending_mode = spending_mode
                    for idx in range(5):
                        with self.subTest(
                            theme=theme_mode,
                            dashboard_mode=dashboard_mode,
                            spending_mode=spending_mode,
                            nav_index=idx,
                        ):
                            root = build_view_for_index(idx, state, noop_refresh)
                            self._lint_phone_control_tree(
                                root,
                                f"view {idx}",
                                is_coach=(idx == 3),
                            )

            # Schedule revamped 2-way tabs (schedule <-> events)
            for sched_tab in ("schedule", "events"):
                state.schedule_tab = sched_tab
                with self.subTest(theme=theme_mode, schedule_tab=sched_tab):
                    sched_root = build_schedule_view(state, noop_refresh)
                    self._lint_phone_control_tree(
                        sched_root,
                        f"schedule_view[{sched_tab}]",
                    )

            # Spending 3-way sub-tabs (spending <-> planner <-> deals)
            for spend_tab in ("spending", "planner", "deals"):
                state.spending_tab = spend_tab
                modes = ("overview", "graphs") if spend_tab == "spending" else ("overview",)
                for s_mode in modes:
                    state.spending_mode = s_mode
                    with self.subTest(
                        theme=theme_mode,
                        spending_tab=spend_tab,
                        spending_mode=s_mode,
                    ):
                        spend_root = build_spending_deals_view(state, noop_refresh)
                        self._lint_phone_control_tree(
                            spend_root,
                            f"spending_deals_view[{spend_tab}/{s_mode}]",
                        )

            # Profile view in Phone + Light / Dark (signin & register modes)
            for auth_mode in ("signin", "register"):
                state.profile_auth_mode = auth_mode
                with self.subTest(theme=theme_mode, profile_auth_mode=auth_mode):
                    prof_root = build_profile_view(state, noop_refresh)
                    self._lint_phone_control_tree(
                        prof_root,
                        f"profile_view[{theme_mode}/{auth_mode}]",
                    )


if __name__ == "__main__":
    unittest.main()
