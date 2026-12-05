import runpy
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import AsyncMock

from warren_health_connect.contract import DailyValue, Metric, MetricResult, QueryResult


EXAMPLE = runpy.run_path(str(Path(__file__).parents[1] / "examples" / "host_adapter.py"))
START = date(2025, 6, 5)
END = date(2025, 6, 7)
RESULT = QueryResult(
    "ok", 1, "Europe/Budapest", START, END,
    {
        Metric.STEPS: MetricResult("ok", "steps", (DailyValue(START, None), DailyValue(date(2025, 6, 6), 0)), ()),
        Metric.SLEEP: MetricResult("denied", "seconds", (), ()),
        Metric.EXERCISE: MetricResult(
            "ok", "seconds",
            (DailyValue(START, 90, ("example.synthetic",)), DailyValue(date(2025, 6, 6), None)), (),
        ),
    },
)


class HostAdapterRenderingTests(unittest.TestCase):
    def test_missing_and_zero_stay_distinct(self):
        display = EXAMPLE["format_health"](RESULT)
        self.assertIn("2025-06-05 · No reading", display)
        self.assertIn("2025-06-06 · 0 steps", display)

    def test_partial_denial_keeps_other_metrics_and_converts_duration(self):
        display = EXAMPLE["format_health"](RESULT)
        self.assertIn("Sleep (denied)\nExercise (ok)", display)
        self.assertIn("2025-06-05 · 1.50 min (90 s) · example.synthetic", display)
        self.assertIn("2025-06-05 to 2025-06-07 (end excluded) · Europe/Budapest", display)

    def test_sleep_hours_keep_the_underlying_seconds(self):
        result = QueryResult(
            "ok", 1, "Europe/Budapest", START, date(2025, 6, 6),
            {Metric.SLEEP: MetricResult("ok", "seconds", (DailyValue(START, 5400),), ())},
        )
        self.assertIn("1.50 h (5400 s)", EXAMPLE["format_health"](result))

    def test_provider_failure_has_no_metric_rows(self):
        result = QueryResult("unavailable", 1, None, None, None, {})
        self.assertEqual(EXAMPLE["format_health"](result), "Health Connect (unavailable)")


class HostAdapterAsyncTests(unittest.IsolatedAsyncioTestCase):
    async def test_read_awaits_provider_without_requesting_permissions(self):
        provider = AsyncMock(spec=EXAMPLE["AsyncHealthProvider"])
        provider.read.return_value = RESULT
        display = await EXAMPLE["read_for_display"](provider, START, END)
        provider.read.assert_awaited_once_with(START, END, EXAMPLE["METRICS"])
        provider.request_permissions.assert_not_awaited()
        self.assertIn("Sleep (denied)", display)
