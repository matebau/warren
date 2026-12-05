import asyncio
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from test_longitudinal import FakeProvider, FixtureClock
from warren_health_connect.contract import Metric, Session, SourceMode
from warren_health_connect.longitudinal import HistoryRepository, LongitudinalHealth
from warren_health_connect.sleep_features import MAX_SLEEP_SPAN, RawSleepResult


DAY = timedelta(days=1)
MODE = SourceMode.DEMO_SEEDER
SOURCE = MODE.package_name


class SleepProvider(FakeProvider):
    def __init__(self, clock):
        super().__init__(clock)
        self.source = SOURCE
        self.sessions = []
        self.sleep_calls = []
        self.failure = None
        self.raw_started = None
        self.release_raw = None

    def midnight(self, day):
        return datetime.combine(day, datetime.min.time(), ZoneInfo(self.zone)).astimezone(UTC)

    async def read_sleep_sessions(self, start, end, *, source_mode, authorized_start):
        self.sleep_calls.append((start, end, source_mode, authorized_start))
        if self.raw_started is not None:
            self.raw_started.set()
            await self.release_raw.wait()
        if self.failure:
            return RawSleepResult(self.failure)
        lookback = MAX_SLEEP_SPAN
        coverage = start
        if authorized_start is not None:
            earliest = self.midnight(authorized_start)
            while coverage < end and self.midnight(coverage) - lookback < earliest:
                coverage += DAY
        if coverage >= end:
            return RawSleepResult("limited", self.zone, start, end, end, (), self.clock())
        records = tuple(
            session for session in self.sessions
            if self.midnight(coverage) - lookback <= session.start < self.midnight(end)
            and session.end >= self.midnight(coverage) and session.end <= self.clock()
        )
        return RawSleepResult("ok" if records else "empty", self.zone, start, end, coverage, records, self.clock())

    def add_night(self, day, *, source=SOURCE):
        start = self.midnight(day) - timedelta(hours=1)
        end = self.midnight(day) + timedelta(hours=7)
        self.sessions.append(Session(start, end, 28800, source, None))


class SleepHistoryTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name)
        self.clock = FixtureClock()
        self.provider = SleepProvider(self.clock)
        self.repository = HistoryRepository.for_source(self.path, MODE)
        self.health = LongitudinalHealth(self.provider, self.repository, source_mode=MODE, clock=self.clock)

    def days(self, view):
        return {day.date: day for day in view.sleep_features}

    async def test_native_values_and_both_features_across_chunk_boundary(self):
        first = self.provider.today - 90 * DAY
        join = first + 30 * DAY
        self.provider.add_night(first)
        self.provider.add_night(join)
        self.provider.add_night(self.provider.today)
        self.provider.put(Metric.STEPS, 60, 321)
        self.provider.put(Metric.EXERCISE, 60, 600)
        view = await self.health.initialize()
        self.assertEqual(len(view.sleep_features), 90)
        self.assertEqual([(a, b) for a, b, _, _ in self.provider.sleep_calls],
                         [(first, join), (join, join + 30 * DAY), (join + 30 * DAY, view.end_date)])
        rows = self.days(view)
        self.assertEqual(rows[first].wake_duration_seconds, 28800)
        self.assertEqual((rows[join - DAY].calendar_overlap_seconds, rows[join - DAY].wake_duration_seconds),
                         (3600, None))
        self.assertEqual((rows[join].calendar_overlap_seconds, rows[join].wake_duration_seconds), (25200, 28800))
        self.assertEqual((rows[view.end_date - DAY].calendar_overlap_seconds,
                          rows[view.end_date - DAY].wake_duration_seconds), (3600, None))
        self.assertNotIn(view.end_date, rows)
        native = {day.metric: day.value for day in view.days if day.date == join}
        self.assertEqual(native, {Metric.STEPS: 321, Metric.SLEEP: None, Metric.EXERCISE: 600})
        self.assertEqual(rows[join].sources, (SOURCE,))

    async def test_v1_migration_preserves_native_rows_and_consent_then_restart(self):
        day = self.provider.put(Metric.SLEEP, 2, 3960)
        await self.health.initialize()
        with closing(sqlite3.connect(self.repository.path)) as db, db:
            db.execute("DROP TABLE derived_sleep")
            db.execute("PRAGMA user_version=1")
        self.repository = HistoryRepository.for_source(self.path, MODE)
        self.health = LongitudinalHealth(self.provider, self.repository, source_mode=MODE, clock=self.clock)
        after = await self.health.get_history()
        self.assertTrue(self.repository.enabled())
        self.assertEqual(self.days(after)[day].status, "pending")
        self.assertEqual(next(row.value for row in after.days if row.metric == Metric.SLEEP and row.date == day), 3960)
        self.provider.add_night(day)
        await self.health.refresh()
        restarted = LongitudinalHealth(
            self.provider, HistoryRepository.for_source(self.path, MODE), source_mode=MODE, clock=self.clock,
        )
        self.assertEqual(self.days(await restarted.get_history())[day].wake_duration_seconds, 28800)
        with closing(sqlite3.connect(self.repository.path)) as db:
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 2)

    async def test_basic_boundary_with_uncovered_prefix_and_grant(self):
        self.provider.history = "denied"
        floor = self.provider.today - 29 * DAY
        self.provider.add_night(floor + DAY)
        view = await self.health.initialize()
        self.assertEqual(self.provider.sleep_calls, [(floor, self.provider.today, MODE, floor)])
        self.assertEqual(self.days(view)[floor + DAY].status, "limited")
        self.assertEqual(self.days(view)[floor + MAX_SLEEP_SPAN].status, "empty")
        self.provider.history = "ready"
        refreshed = await self.health.refresh()
        self.assertEqual(self.days(refreshed)[floor + DAY].wake_duration_seconds, 28800)

    async def test_error_hides_only_derived_rows_and_reconcile_removes_deleted_night(self):
        day = self.provider.put(Metric.SLEEP, 2, 1000)
        self.provider.add_night(day)
        await self.health.initialize()
        self.provider.failure = "unsupported"
        stale = await self.health.refresh()
        row = self.days(stale)[day]
        self.assertEqual((row.status, row.failure, row.wake_duration_seconds), ("stale", "unsupported", None))
        self.assertEqual(next(row.value for row in stale.days if row.metric == Metric.SLEEP and row.date == day), 1000)
        self.provider.failure = None
        self.provider.sessions.clear()
        empty = self.days(await self.health.refresh(reconcile=True))
        self.assertEqual((empty[day].status, empty[day - DAY].status), ("empty", "empty"))

    async def test_foreign_source_and_separate_toolbox_consent(self):
        day = self.provider.today - DAY
        toolbox = HistoryRepository.for_source(self.path, SourceMode.TOOLBOX)
        self.provider.add_night(day, source=SourceMode.TOOLBOX.package_name)
        rejected = self.days(await self.health.initialize())[day]
        self.assertEqual((rejected.status, rejected.failure, rejected.sources), ("stale", "error", ()))
        self.assertFalse(toolbox.enabled())
        self.assertEqual(toolbox.sleep_rows(), {})
        self.provider.source = SourceMode.TOOLBOX.package_name
        toolbox_health = LongitudinalHealth(self.provider, toolbox, toolbox_only=True, clock=self.clock)
        admitted = self.days(await toolbox_health.initialize())[day]
        self.assertEqual(admitted.sources, (SourceMode.TOOLBOX.package_name,))
        self.assertEqual(self.days(await self.health.get_history())[day].status, "stale")

    async def test_revocation_during_raw_read_clears_derived_data(self):
        day = self.provider.today - 2 * DAY
        self.provider.add_night(day)
        await self.health.initialize()
        self.provider.raw_started = asyncio.Event()
        self.provider.release_raw = asyncio.Event()
        reading = asyncio.create_task(self.health.refresh(reconcile=True))
        await self.provider.raw_started.wait()
        self.provider.granted.remove(Metric.SLEEP)
        self.provider.release_raw.set()
        self.assertFalse((await reading).sleep_features)
        self.assertEqual(self.repository.sleep_rows(), {})
        self.assertTrue(any(row.metric == Metric.STEPS for row in (await self.health.get_history()).days))

    async def test_history_revocation_pruning_timezone_change_and_disconnect(self):
        first = self.provider.today - 90 * DAY
        self.provider.add_night(first)
        await self.health.initialize()
        self.clock.advance(days=1)
        self.assertNotIn(first, self.days(await self.health.get_history()))
        self.assertNotIn(first, self.repository.sleep_rows())
        self.provider.history = "denied"
        denied = await self.health.get_history()
        self.assertEqual(denied.sleep_features[0].status, "limited")
        self.assertEqual(self.repository.sleep_rows(), {})
        await self.health.refresh()
        self.assertTrue(self.repository.sleep_rows())
        self.provider.zone = "Europe/London"
        await self.health.get_history()
        self.assertEqual(self.repository.sleep_rows(), {})
        await self.health.disconnect()
        self.assertFalse((await self.health.get_history()).sleep_features)
        self.assertFalse(self.repository.enabled())
