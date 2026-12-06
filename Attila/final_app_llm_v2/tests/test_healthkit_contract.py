"""Apple HealthKit (iOS) replies must satisfy the shared Health Connect contract.

The emulator below builds payloads exactly as ``ios/.../WarrenHealthConnectPlugin.swift``
emits them: one origin ``com.apple.health`` for present values and sessions, ``[]``
sources with a null value for days without data, UTC instants with ``+00:00``,
``history`` always ``ready`` and ``basic_start`` = today - 29.
"""

import asyncio
import sys
import tempfile
import unittest
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import flet as ft


APP_ROOT = Path(__file__).resolve().parents[1]
HEALTH_SRC = APP_ROOT / "extensions" / "warren_health_connect" / "src"
for _path in (str(APP_ROOT), str(HEALTH_SRC)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from warren_health_connect import HealthConnect  # noqa: E402
from warren_health_connect.contract import Metric, SourceMode, decode_read_result, matches_source  # noqa: E402
from warren_health_connect.health_view import HealthPalette, create_health_view  # noqa: E402
from warren_health_connect.health_view_model import preset_range, project_history  # noqa: E402
from warren_health_connect.history_store import HistoryRepository  # noqa: E402
from warren_health_connect.longitudinal import LongitudinalHealth  # noqa: E402
from warren_health_connect.sleep_features import derive_sleep_features  # noqa: E402


ORIGIN = "com.apple.health"
TZ = "Europe/Budapest"
ZONE = ZoneInfo(TZ)
TODAY = date(2026, 12, 6)
NOW = datetime(2026, 12, 6, 8, 0, 0, tzinfo=UTC)
DAY = timedelta(days=1)
HOUR = timedelta(hours=1)
# Argument keys the Swift handler accepts (BridgeRequest.allowed).
SWIFT_KEYS = {
    "read": {"metrics", "start_date", "end_date", "source_mode"},
    "readAggregates": {"metrics", "start_date", "end_date", "toolbox_only", "source_mode"},
    "readSleepSessions": {"start_date", "end_date", "source_mode", "authorized_start"},
    "metricStatus": {"metrics"},
    "requestPermissions": {"metrics"},
}


def _midnight(day: date) -> datetime:
    return datetime.combine(day, time.min, tzinfo=ZONE).astimezone(UTC)


def _iso(instant: datetime) -> str:
    return instant.astimezone(UTC).isoformat()


def _union_seconds(intervals) -> int | None:
    ordered = sorted(intervals)
    if not ordered:
        return None
    total, (start, end) = timedelta(0), ordered[0]
    for began, finished in ordered[1:]:
        if began > end:
            total += end - start
            start, end = began, finished
        else:
            end = max(end, finished)
    return (total + end - start) // timedelta(seconds=1)


def _clipped(intervals, day: date) -> int | None:
    lo, hi = _midnight(day), _midnight(day + DAY)
    return _union_seconds((max(s, lo), min(e, hi)) for s, e in intervals if s < hi and e > lo)


class SwiftHealthKitEmulator:
    """Python model of the Swift replies for a fixed Apple Health store."""

    def __init__(self, grants=None):
        self.grants = grants or {metric.value: "ready" for metric in Metric}
        self.calls: list[tuple[str, object]] = []
        self.steps = {TODAY - offset * DAY: 4000 + 100 * offset for offset in range(1, 91) if offset % 5}
        self.steps[TODAY - 2 * DAY] = 0  # a recorded zero stays a value
        # Asleep samples already merged into sessions (gap <= 30 min): 23:00 -> 06:30 local.
        self.nights = [
            (_midnight(TODAY - offset * DAY) - HOUR, _midnight(TODAY - offset * DAY) + 6.5 * HOUR)
            for offset in range(1, 95)
        ]
        self.workouts = [
            (_midnight(TODAY - offset * DAY) + 17 * HOUR, _midnight(TODAY - offset * DAY) + 17.75 * HOUR, 37)
            for offset in range(1, 91, 3)
        ]

    async def __call__(self, method, arguments=None, timeout=None):
        self.calls.append((method, arguments))
        if method in ("accessSnapshot", "requestHistoryPermission"):
            assert arguments is None
            return {
                "schema_version": 1, "status": "ok", "history": "ready", "timezone": TZ,
                "today": TODAY.isoformat(), "basic_start": (TODAY - 29 * DAY).isoformat(),
                "metrics": dict(self.grants),
            }
        assert set(arguments) <= SWIFT_KEYS[method], (method, arguments)
        if method in ("metricStatus", "requestPermissions"):
            return {"schema_version": 1, "status": "ok",
                    "metrics": {name: self.grants[name] for name in arguments["metrics"]}}
        if "source_mode" in arguments:
            assert arguments["source_mode"] == "healthkit"
        start = date.fromisoformat(arguments["start_date"])
        end = date.fromisoformat(arguments["end_date"])
        assert 1 <= (end - start).days <= 30 and end <= TODAY
        if method == "readSleepSessions":
            return self._sleep_sessions(start, end, arguments["authorized_start"])
        rows = {
            name: self._metric(Metric(name), start, end, aggregates_only=method == "readAggregates")
            for name in arguments["metrics"]
        }
        return {"schema_version": 1, "status": "ok", "timezone": TZ, "start_date": start.isoformat(),
                "end_date": end.isoformat(), "metrics": rows}

    def _metric(self, metric: Metric, start: date, end: date, *, aggregates_only: bool) -> dict:
        unit = "steps" if metric == Metric.STEPS else "seconds"
        if self.grants[metric.value] != "ready":
            return {"status": self.grants[metric.value], "unit": unit, "days": [], "sessions": []}
        days, sessions = [], []
        for offset in range((end - start).days):
            day = start + offset * DAY
            if metric == Metric.STEPS:
                value = self.steps.get(day)
            elif metric == Metric.SLEEP:
                value = _clipped(self.nights, day)
            else:
                value = _clipped([(s, e) for s, e, _ in self.workouts], day)
            days.append({"date": day.isoformat(), "value": value, "sources": [ORIGIN] if value is not None else []})
        lo, hi = _midnight(start), _midnight(end)
        if not aggregates_only and metric == Metric.SLEEP:
            sessions = [self._session(s, e, None) for s, e in self.nights if s < hi and e > lo]
        if not aggregates_only and metric == Metric.EXERCISE:
            sessions = [self._session(s, e, kind) for s, e, kind in self.workouts if s < hi and e > lo]
        present = bool(sessions) or any(row["value"] is not None for row in days)
        return {"status": "ok" if present else "empty", "unit": unit, "days": days, "sessions": sessions}

    def _sleep_sessions(self, start: date, end: date, authorized_start: str | None) -> dict:
        if self.grants["sleep"] != "ready":
            return {"schema_version": 1, "status": "denied"}
        span = 7 * DAY
        query_start = _midnight(start) - span
        if authorized_start is not None:
            query_start = max(query_start, _midnight(max(date.fromisoformat(authorized_start), TODAY - 29 * DAY)))
        covered = next((start + i * DAY for i in range((end - start).days)
                        if _midnight(start + i * DAY) - span >= query_start), end)
        sessions = [] if covered == end else [
            self._session(s, e, None) for s, e in self.nights
            if query_start <= s < _midnight(end) and e >= _midnight(covered) and e <= NOW and e - s <= span
        ]
        status = "limited" if covered == end else "ok" if sessions else "empty"
        return {"schema_version": 1, "status": status, "timezone": TZ, "start_date": start.isoformat(),
                "end_date": end.isoformat(), "covered_from": covered.isoformat(), "as_of": _iso(NOW),
                "sessions": sessions}

    @staticmethod
    def _session(start: datetime, end: datetime, kind: int | None) -> dict:
        return {"start": _iso(start), "end": _iso(end), "duration_seconds": int((end - start).total_seconds()),
                "source": ORIGIN, "exercise_type": kind}


def _connector(bridge: SwiftHealthKitEmulator) -> HealthConnect:
    connector = HealthConnect()
    connector._invoke_method = bridge  # type: ignore[method-assign]
    return connector


def _run(coro):
    return asyncio.run(coro)


class TestHealthKitSourceMode(unittest.TestCase):
    def test_modes_and_android_values_unchanged(self):
        self.assertEqual(SourceMode.HEALTHKIT.value, "healthkit")
        self.assertEqual(SourceMode.HEALTHKIT.package_name, ORIGIN)
        self.assertEqual(SourceMode.HEALTHKIT.provider_name, "Apple Health")
        self.assertFalse(SourceMode.HEALTHKIT.is_sample)
        self.assertEqual(SourceMode.DEMO_SEEDER.package_name, "com.warren.demoseeder")
        self.assertEqual(SourceMode.TOOLBOX.package_name, "androidx.health.connect.client.devtool")
        self.assertEqual(SourceMode.DEMO_SEEDER.provider_name, "Health Connect")

    def test_history_repository_uses_its_own_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = HistoryRepository.for_source(tmp, SourceMode.HEALTHKIT)
            self.assertEqual(repo.path.name, "healthkit-history-v1.sqlite3")
            self.assertIs(repo.source_mode, SourceMode.HEALTHKIT)
            demo = HistoryRepository.for_source(tmp, SourceMode.DEMO_SEEDER)
            self.assertEqual(demo.path.name, "demo-seeder-history-v1.sqlite3")
            self.assertIs(demo.source_mode, SourceMode.DEMO_SEEDER)


class TestHealthKitPayloads(unittest.TestCase):
    def setUp(self):
        self.bridge = SwiftHealthKitEmulator()
        self.connector = _connector(self.bridge)

    def test_read_with_sessions_decodes(self):
        start, end = TODAY - 7 * DAY, TODAY
        result = _run(self.connector.read(start, end, tuple(Metric), source_mode=SourceMode.HEALTHKIT))
        self.assertEqual(result.status, "ok")
        self.assertEqual((result.timezone, result.start_date, result.end_date), (TZ, start, end))
        steps = result.metrics[Metric.STEPS]
        self.assertEqual(steps.status, "ok")
        self.assertEqual(len(steps.days), 7)
        self.assertEqual(steps.sessions, ())
        self.assertIn(None, [day.value for day in steps.days])  # a day without samples
        self.assertTrue(all(day.sources == () for day in steps.days if day.value is None))
        sleep = result.metrics[Metric.SLEEP]
        self.assertTrue(sleep.sessions)
        self.assertTrue(all(s.exercise_type is None and s.source == ORIGIN for s in sleep.sessions))
        exercise = result.metrics[Metric.EXERCISE]
        self.assertTrue(exercise.sessions)
        self.assertEqual({s.exercise_type for s in exercise.sessions}, {37})
        self.assertTrue(all(matches_source(series, SourceMode.HEALTHKIT) for series in result.metrics.values()))
        method, args = self.bridge.calls[-1]
        self.assertEqual(method, "read")
        self.assertEqual(args["source_mode"], "healthkit")

    def test_read_aggregates_has_no_sessions(self):
        result = _run(self.connector.read_aggregates(
            TODAY - 30 * DAY, TODAY, (Metric.SLEEP, Metric.EXERCISE), source_mode=SourceMode.HEALTHKIT,
        ))
        self.assertEqual(result.status, "ok")
        for series in result.metrics.values():
            self.assertEqual(series.sessions, ())
            self.assertEqual(len(series.days), 30)
        # Calendar-day union: 06:30 of one night plus 23:00-24:00 of the next.
        sleep_day = result.metrics[Metric.SLEEP].days[-2]
        self.assertEqual(sleep_day.value, 7.5 * 3600)
        self.assertEqual(result.metrics[Metric.SLEEP].days[-1].value, 6.5 * 3600)
        self.assertEqual(sleep_day.sources, (ORIGIN,))

    def test_denied_and_empty_metrics(self):
        self.bridge.grants["exercise"] = "denied"
        self.bridge.steps.clear()
        result = _run(self.connector.read(TODAY - 3 * DAY, TODAY, (Metric.STEPS, Metric.EXERCISE),
                                          source_mode=SourceMode.HEALTHKIT))
        self.assertEqual(result.metrics[Metric.STEPS].status, "empty")
        self.assertEqual(result.metrics[Metric.EXERCISE].status, "denied")
        self.assertEqual(result.metrics[Metric.EXERCISE].days, ())

    def test_foreign_or_missing_origin_is_rejected(self):
        payload = _run(self.bridge("read", {"metrics": ["steps"], "start_date": "2026-11-29",
                                            "end_date": "2026-12-06", "source_mode": "healthkit"}))
        decode_read_result(payload, (Metric.STEPS,), source_mode=SourceMode.HEALTHKIT)
        present = next(row for row in payload["metrics"]["steps"]["days"] if row["value"] is not None)
        present["sources"] = []
        with self.assertRaises(ValueError):
            decode_read_result(payload, (Metric.STEPS,), source_mode=SourceMode.HEALTHKIT)
        present["sources"] = ["com.warren.demoseeder"]
        with self.assertRaises(ValueError):
            decode_read_result(payload, (Metric.STEPS,), source_mode=SourceMode.HEALTHKIT)

    def test_access_snapshot_and_history_request(self):
        access = _run(self.connector.access_snapshot())
        self.assertEqual((access.status, access.history, access.timezone), ("ok", "ready", TZ))
        self.assertEqual((access.today, access.basic_start), (TODAY, TODAY - 29 * DAY))
        self.assertEqual(set(access.metrics.values()), {"ready"})
        self.assertEqual(_run(self.connector.request_history_permission()), "ready")
        self.bridge.grants["sleep"] = "denied"
        self.assertEqual(_run(self.connector.access_snapshot()).metrics[Metric.SLEEP], "denied")
        states = _run(self.connector.request_permissions((Metric.SLEEP, Metric.STEPS)))
        self.assertEqual(dict(states), {Metric.SLEEP: "denied", Metric.STEPS: "ready"})

    def test_sleep_sessions_decode_and_derive(self):
        start, end = TODAY - 7 * DAY, TODAY
        raw = _run(self.connector.read_sleep_sessions(
            start, end, source_mode=SourceMode.HEALTHKIT, authorized_start=None,
        ))
        self.assertEqual(raw.status, "ok")
        self.assertEqual(raw.covered_from, start)
        self.assertEqual(raw.as_of, NOW)
        self.assertEqual(set(self.bridge.calls[-1][1]), SWIFT_KEYS["readSleepSessions"])
        days = derive_sleep_features(raw, source=ORIGIN)
        self.assertEqual(len(days), 7)
        self.assertTrue(all(day.wake_duration_seconds == 7.5 * 3600 for day in days))
        self.assertTrue(all(day.sources == (ORIGIN,) for day in days))

        limited = _run(self.connector.read_sleep_sessions(
            start, end, source_mode=SourceMode.HEALTHKIT, authorized_start=TODAY - DAY,
        ))
        self.assertEqual((limited.status, limited.sessions), ("limited", ()))


class TestHealthKitHistory(unittest.TestCase):
    def test_longitudinal_import_and_projection(self):
        bridge = SwiftHealthKitEmulator()
        with tempfile.TemporaryDirectory() as tmp:
            repo = HistoryRepository.for_source(tmp, SourceMode.HEALTHKIT)
            history = LongitudinalHealth(_connector(bridge), repo, source_mode=SourceMode.HEALTHKIT, clock=lambda: NOW)
            view = _run(history.initialize())
            self.assertEqual(view.status, "ok")
            self.assertEqual((view.start_date, view.end_date), (TODAY - 90 * DAY, TODAY))
            rows = {(row.metric, row.date): row for row in view.days}
            yesterday = TODAY - DAY
            self.assertEqual(rows[Metric.STEPS, yesterday].value, 4100)
            self.assertEqual(rows[Metric.STEPS, yesterday].sources, (ORIGIN,))
            self.assertEqual(rows[Metric.STEPS, TODAY - 2 * DAY].value, 0)
            self.assertEqual(rows[Metric.STEPS, TODAY - 5 * DAY].status, "empty")
            self.assertEqual(rows[Metric.EXERCISE, yesterday].value, 45 * 60)
            sleep = {row.date: row for row in view.sleep_features}
            self.assertEqual(sleep[yesterday].wake_duration_seconds, 7.5 * 3600)
            self.assertTrue(all(row.status in ("ok", "empty") for row in view.sleep_features))
            self.assertTrue({"readAggregates", "readSleepSessions"} <= {method for method, _ in bridge.calls})

            projection = project_history(view, preset_range(view, 7), source_mode=SourceMode.HEALTHKIT)
            self.assertEqual(projection.status, "ok")
            self.assertEqual(projection.series[Metric.SLEEP].average, 7.5 * 3600)
            self.assertEqual(projection.series[Metric.STEPS].observed_days, 6)


def _texts(control: ft.Control) -> list[str]:
    if isinstance(control, ft.Text):
        return [control.value or ""]
    children = list(getattr(control, "controls", []))
    content = getattr(control, "content", None)
    if isinstance(content, ft.Control):
        children.append(content)
    return [value for child in children for value in _texts(child)]


class TestHealthKitPresentation(unittest.TestCase):
    def test_ios_view_without_fixture(self):
        bridge = SwiftHealthKitEmulator()
        with tempfile.TemporaryDirectory() as tmp:
            repo = HistoryRepository.for_source(tmp, SourceMode.HEALTHKIT)
            history = LongitudinalHealth(_connector(bridge), repo, source_mode=SourceMode.HEALTHKIT, clock=lambda: NOW)
            view_state = _run(history.initialize())
            view = create_health_view(
                object(), object(), SimpleNamespace(source_mode=SourceMode.HEALTHKIT),
                source_mode=SourceMode.HEALTHKIT, embedded=True, get_palette=HealthPalette, fixture=None,
            )
            view._view, view._access = view_state, view_state.access
            view._render()
            report = _texts(view.control)
            self.assertIn("Health data", report)
            self.assertNotIn("Sample data", report)
            self.assertNotIn("* Partial day", report)
            self.assertNotIn("Apple Health", report)

            view._toggle_settings(None)
            details = " ".join(_texts(view.control))
            self.assertIn("Apple Health", details)
            self.assertIn("Steps requested", details)
            self.assertIn("Older history · Included", details)
            self.assertIn("Source: Apple Health", details)
            self.assertNotIn("Health Connect", details)
            self.assertNotIn("Sample recorded", details)
            labels = [c.content for c in view.control.controls[1].content.controls if isinstance(c, ft.TextButton)]
            self.assertIn("Open Health app", labels)

    def test_host_controller_on_ios(self):
        import health_host_view
        from theme import LIGHT_PALETTE

        if health_host_view.HealthConnect is None:
            self.skipTest("health extension not importable")

        async def _noop():
            return None

        with tempfile.TemporaryDirectory() as tmp:
            host = health_host_view.HealthHostController(
                object(), Path(tmp), lambda: LIGHT_PALETTE, is_android=False, is_ios=True, on_back_home=_noop,
            )
            self.assertTrue(host.is_native_ready)
            self.assertEqual(host.summary_text(), ("Ready", "Apple Health"))
            self.assertIs(host._mode, SourceMode.HEALTHKIT)
            self.assertIsNone(host._fixture)
            self.assertTrue((Path(tmp) / "healthkit-history-v1.sqlite3").is_file())

            android = health_host_view.HealthHostController(
                object(), Path(tmp), lambda: LIGHT_PALETTE, is_android=True, on_back_home=_noop,
            )
            self.assertEqual(android.summary_text(), ("Ready", "Health Connect"))
            self.assertIs(android._mode, SourceMode.DEMO_SEEDER)
            self.assertIsNotNone(android._fixture)

            desktop = health_host_view.HealthHostController(
                object(), Path(tmp), lambda: LIGHT_PALETTE, is_android=False, on_back_home=_noop,
            )
            self.assertEqual(desktop.summary_text(), ("Phone only", "Open on phone"))
            self.assertIn("Health data is available in the phone app", _texts(desktop.control))


if __name__ == "__main__":
    unittest.main()
