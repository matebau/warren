import runpy
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

from warren_health_connect.contract import DailyValue, Metric, MetricResult, Session


with patch("flet.run"):
    HARNESS = runpy.run_path(str(Path(__file__).parents[1] / "app" / "src" / "main.py"))


def sleep_fixture(offset: timedelta, totals: tuple[int, int], source: str = HARNESS["TOOLBOX"]):
    start = datetime.fromisoformat("2026-12-02T23:30+01:00") + offset
    end = start + timedelta(hours=7, minutes=30)
    days = tuple(
        DailyValue(HARNESS["START"] + timedelta(days=index), value)
        for index, value in enumerate((None, None, None, None, *totals, None))
    )
    return MetricResult("ok", "seconds", days, (Session(start, end, 27000, source, None),))


class ToolboxPrecisionTests(unittest.TestCase):
    def test_exact_minutes_match_the_nominal_calendar_split(self):
        result = sleep_fixture(timedelta(), (1800, 25200))
        self.assertTrue(all(HARNESS["fixture_checks"](Metric.SLEEP, result, "Europe/Budapest").values()))

    def test_hidden_subminute_precision_changes_the_native_split(self):
        offset = timedelta(seconds=16, milliseconds=125)
        result = sleep_fixture(offset, (1783, 25216))
        self.assertTrue(all(HARNESS["fixture_checks"](Metric.SLEEP, result, "Europe/Budapest").values()))
        wrong_daily_total = sleep_fixture(offset, (1784, 25216))
        checks = HARNESS["fixture_checks"](Metric.SLEEP, wrong_daily_total, "Europe/Budapest")
        self.assertFalse(checks["daily totals"])

    def test_other_sources_and_times_outside_the_entered_minute_fail(self):
        wrong_source = sleep_fixture(timedelta(), (1800, 25200), "example.other")
        wrong_time = sleep_fixture(timedelta(minutes=1), (1740, 25260))
        self.assertFalse(HARNESS["fixture_checks"](Metric.SLEEP, wrong_source, "Europe/Budapest")["Toolbox source"])
        self.assertFalse(HARNESS["fixture_checks"](Metric.SLEEP, wrong_time, "Europe/Budapest")["start minute"])
