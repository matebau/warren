"""Health report presentation with a source-bound, partially observed week."""

import sys
import unittest
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import flet as ft


HEALTH_SRC = Path(__file__).resolve().parents[1] / "extensions" / "warren_health_connect" / "src"
sys.path.insert(0, str(HEALTH_SRC))
try:
    from warren_health_connect.contract import AccessSnapshot, Metric, SourceMode
    from warren_health_connect.health_view import FixtureCoverage, HealthPalette, create_health_view
    from warren_health_connect.longitudinal import CachedDay, HistoryView
finally:
    sys.path.remove(str(HEALTH_SRC))


def _text(control: ft.Control) -> list[str]:
    if isinstance(control, ft.Text):
        return [control.value or ""]
    children = list(getattr(control, "controls", []))
    content = getattr(control, "content", None)
    if isinstance(content, ft.Control):
        children.append(content)
    return [value for child in children for value in _text(child)]


class TestHealthPresentation(unittest.TestCase):
    def test_summary_excludes_partial_day_and_moves_source_details(self):
        mode = SourceMode.DEMO_SEEDER
        today = date(2026, 12, 6)
        first = today - timedelta(days=7)
        partial = today - timedelta(days=1)
        imported = datetime(2026, 12, 6, 8, tzinfo=UTC)
        access = AccessSnapshot(
            "ok", "ready", "UTC", today, first, metrics={metric: "ready" for metric in Metric},
        )
        history = HistoryView("ok", access, "UTC", first, today, days=(
            CachedDay(Metric.STEPS, first, "ok", 0, "steps", (mode.package_name,), imported),
            CachedDay(Metric.EXERCISE, first, "ok", 3240, "seconds", (mode.package_name,), imported),
            CachedDay(Metric.EXERCISE, partial, "ok", 3600, "seconds", (mode.package_name,), imported),
        ))
        palette = HealthPalette(surface="#122038", text="#ECEFFE")
        view = create_health_view(
            object(), object(), SimpleNamespace(source_mode=mode), source_mode=mode, embedded=True,
            get_palette=lambda: palette, fixture=FixtureCoverage(datetime(2026, 12, 5, 19, tzinfo=UTC)),
        )
        view._view, view._access = history, access
        view._render()
        report = _text(view.control)
        self.assertIn("Sample data", report)
        self.assertIn("54 min", report)
        self.assertIn("0 steps", report)
        self.assertIn("1 of 7 days recorded", report)
        self.assertIn("* Partial day", report)
        self.assertNotIn("60 min", report)
        self.assertNotIn("Health Connect", report)
        self.assertEqual(view.control.controls[-1].bgcolor, palette.surface)

        view._toggle_settings(None)
        details = " ".join(_text(view.control))
        self.assertIn("Health Connect", details)
        self.assertIn("Warren Demo Seeder", details)
        self.assertIn("Last synced", details)
        self.assertIn("A zero is a recorded value", details)
        self.assertIn("excluded from averages", details)
