import asyncio
import sqlite3
import tempfile
import unittest
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from warren_health_connect.contract import (
    AccessSnapshot,
    DailyValue,
    Metric,
    MetricResult,
    QueryResult,
    SourceMode,
)
from warren_health_connect.longitudinal import HistoryRepository, LongitudinalHealth


TODAY = date(2026, 12, 5)
ZONE = "Europe/Budapest"
SOURCE = "example.synthetic"
ALL_METRICS = tuple(Metric)


def dates_between(start, end):
    return tuple(start + timedelta(days=index) for index in range((end - start).days))


class FixtureClock:
    def __init__(self):
        self.time = datetime(2026, 12, 5, 14, tzinfo=UTC)

    def __call__(self):
        return self.time

    def advance(self, **elapsed):
        self.time += timedelta(**elapsed)


class FakeProvider:
    def __init__(self, clock, *, history="ready", granted=ALL_METRICS):
        self.clock = clock
        self.history = history
        self.granted = set(granted)
        self.status = "ok"
        self.zone = ZONE
        self.records = {}
        self.source = SOURCE
        self.calls = []
        self.fail_on = set()
        self.changed_response_zone = None
        self.read_started = None
        self.release_read = None
        self.block_on_day = None

    @property
    def today(self):
        return self.clock().date()

    async def access_snapshot(self):
        if self.status != "ok":
            return AccessSnapshot(status=self.status, history=self.status)
        return AccessSnapshot(
            status="ok",
            history=self.history,
            timezone=self.zone,
            today=self.today,
            basic_start=self.today - timedelta(days=29),
            metrics={metric: "ready" if metric in self.granted else "denied" for metric in ALL_METRICS},
        )

    async def read_aggregates(self, start, end, metrics, *, toolbox_only=False, source_mode=None):
        metrics = tuple(metrics)
        self.calls.append((start, end, metrics, toolbox_only if source_mode is None else source_mode))
        if self.read_started is not None and (
            self.block_on_day is None or start <= self.block_on_day < end
        ):
            self.read_started.set()
            await self.release_read.wait()
        day_range = dates_between(start, end)
        results = {}
        for metric in metrics:
            unit = "steps" if metric == Metric.STEPS else "seconds"
            if any((metric, day) in self.fail_on for day in day_range):
                results[metric] = MetricResult("error", unit, (), ())
                continue
            days = tuple(
                DailyValue(
                    day, self.records.get((metric, day)),
                    (self.source,) if (metric, day) in self.records else (),
                )
                for day in day_range
            )
            status = "ok" if any(day.value is not None for day in days) else "empty"
            results[metric] = MetricResult(status, unit, days, ())
        return QueryResult("ok", 1, self.changed_response_zone or self.zone, start, end, results)

    async def request_permissions(self, metrics):
        raise AssertionError("Cache lifecycle must not request metric permissions")

    async def request_history_permission(self):
        raise AssertionError("Cache lifecycle must not request the history permission")

    def put(self, metric, days_ago, value):
        day = self.today - timedelta(days=days_ago)
        self.records[metric, day] = value
        return day

    def block_next_reads(self, day=None):
        self.read_started = asyncio.Event()
        self.release_read = asyncio.Event()
        self.block_on_day = day
        return self.read_started, self.release_read

    def queried_dates(self, metric):
        return [
            day
            for start, end, metrics, _ in self.calls if metric in metrics
            for day in dates_between(start, end)
        ]


class LongitudinalTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "health.sqlite3"
        self.clock = FixtureClock()
        self.provider = FakeProvider(self.clock)

    def open(self, **options):
        repository = HistoryRepository(self.path)
        return LongitudinalHealth(self.provider, repository, clock=self.clock, **options)

    def day(self, view, metric, date):
        return next(day for day in view.days if day.metric == metric and day.date == date)

    def assert_excluded(self, view, metric):
        self.assertFalse(any(day.metric == metric and day.value is not None for day in view.days))

    async def test_history_import_covers_ninety_complete_days_once(self):
        connector = self.open(toolbox_only=True)
        await connector.initialize()
        view = await connector.get_history()

        wanted = dates_between(TODAY - timedelta(days=90), TODAY)
        for metric in ALL_METRICS:
            self.assertCountEqual(self.provider.queried_dates(metric), wanted)
        self.assertTrue(all(1 <= (end - start).days <= 30 for start, end, _, _ in self.provider.calls))
        self.assertTrue(all(test_only for _, _, _, test_only in self.provider.calls))
        self.assertEqual((view.timezone, view.start_date, view.end_date), (ZONE, wanted[0], TODAY))
        self.assertTrue(all(day.status == "empty" and day.value is None for day in view.days))

    async def test_source_caches_isolate_consent_records_and_disconnect(self):
        toolbox = HistoryRepository.for_source(self.path.parent, SourceMode.TOOLBOX)
        seeder = HistoryRepository.for_source(self.path.parent, SourceMode.DEMO_SEEDER)
        self.assertEqual(toolbox.path.name, "toolbox-history-v1.sqlite3")
        self.assertEqual(seeder.path.name, "demo-seeder-history-v1.sqlite3")
        toolbox_connector = LongitudinalHealth(self.provider, toolbox, toolbox_only=True, clock=self.clock)
        seeder_connector = LongitudinalHealth(
            self.provider, seeder, source_mode=SourceMode.DEMO_SEEDER, clock=self.clock,
        )
        self.provider.source = SourceMode.TOOLBOX.package_name
        day = self.provider.put(Metric.STEPS, 45, 310)
        await toolbox_connector.initialize()
        self.assertEqual((await seeder_connector.get_history()).status, "disconnected")

        self.provider.calls.clear()
        self.provider.source = SourceMode.DEMO_SEEDER.package_name
        self.provider.put(Metric.STEPS, 45, 6000)
        view = await seeder_connector.initialize()
        self.assertTrue(self.provider.calls)
        self.assertTrue(all(call[3] == SourceMode.DEMO_SEEDER for call in self.provider.calls))
        self.assertEqual(self.day(view, Metric.STEPS, day).value, 6000)
        self.assertEqual(self.day(await toolbox_connector.get_history(), Metric.STEPS, day).value, 310)

        await seeder_connector.disconnect()
        self.assertEqual((await seeder_connector.get_history()).status, "disconnected")
        self.assertFalse(seeder.rows())
        self.assertEqual(self.day(await toolbox_connector.get_history(), Metric.STEPS, day).value, 310)

    async def test_rejects_mismatched_caches_and_foreign_provenance(self):
        toolbox = HistoryRepository.for_source(self.path.parent, SourceMode.TOOLBOX)
        seeder = HistoryRepository.for_source(self.path.parent, SourceMode.DEMO_SEEDER)
        with self.assertRaises(ValueError):
            LongitudinalHealth(self.provider, toolbox, source_mode=SourceMode.DEMO_SEEDER)
        with self.assertRaises(ValueError):
            LongitudinalHealth(self.provider, seeder, toolbox_only=True)
        with self.assertRaises(ValueError):
            LongitudinalHealth(self.provider, seeder)
        with self.assertRaises(ValueError):
            HistoryRepository.for_source(self.path.parent, "com.other.app")
        connector = LongitudinalHealth(self.provider, seeder, source_mode=SourceMode.DEMO_SEEDER, clock=self.clock)
        self.provider.source = SourceMode.TOOLBOX.package_name
        day = self.provider.put(Metric.STEPS, 45, 100)
        view = await connector.initialize()
        self.assertEqual(self.day(view, Metric.STEPS, day).status, "pending")
        self.assertNotIn((Metric.STEPS, day), seeder.rows())

    async def test_basic_floor_excludes_boundary_day_and_survives_reopen(self):
        self.provider.history = "denied"
        connector = self.open()
        await connector.initialize()

        first_floor = TODAY - timedelta(days=29)
        self.assertCountEqual(self.provider.queried_dates(Metric.STEPS), dates_between(first_floor, TODAY))
        view = await connector.get_history()
        excluded = self.day(view, Metric.STEPS, first_floor - timedelta(days=1))
        self.assertEqual((excluded.status, excluded.value), ("limited", None))

        self.clock.advance(days=45)
        self.provider.calls.clear()
        reopened = self.open()
        await reopened.on_resume()

        self.assertEqual(set(self.provider.queried_dates(Metric.STEPS)), set(dates_between(first_floor, self.provider.today)))
        view = await reopened.get_history()
        self.assertEqual(self.day(view, Metric.STEPS, first_floor).status, "empty")

    async def test_unsupported_history_preserves_partial_basic_grants(self):
        self.provider.history = "unsupported"
        self.provider.granted = {Metric.SLEEP}
        day = self.provider.put(Metric.SLEEP, 2, 7200)
        connector = self.open()
        await connector.initialize()
        view = await connector.get_history()

        self.assertEqual(view.access.history, "unsupported")
        self.assertTrue(self.provider.calls)
        self.assertTrue(all(metrics == (Metric.SLEEP,) for _, _, metrics, _ in self.provider.calls))
        self.assertEqual(self.day(view, Metric.SLEEP, day).value, 7200)
        self.assert_excluded(view, Metric.STEPS)
        self.assert_excluded(view, Metric.EXERCISE)

    async def test_later_history_grant_backfills_and_revoke_withholds_old_data(self):
        self.provider.history = "denied"
        recent = self.provider.put(Metric.STEPS, 10, 300)
        old = self.provider.put(Metric.STEPS, 80, 902)
        connector = self.open()
        await connector.initialize()
        initial = await connector.get_history()
        self.assertEqual(self.day(initial, Metric.STEPS, recent).value, 300)
        self.assertEqual(self.day(initial, Metric.STEPS, old).status, "limited")

        self.provider.history = "ready"
        self.provider.calls.clear()
        await connector.refresh()
        expanded = await connector.get_history()
        self.assertIn(old, self.provider.queried_dates(Metric.STEPS))
        self.assertEqual(self.day(expanded, Metric.STEPS, old).value, 902)

        self.provider.history = "denied"
        revoked = await connector.get_history()
        self.assertIsNone(self.day(revoked, Metric.STEPS, old).value)
        self.assertEqual(self.day(revoked, Metric.STEPS, old).status, "limited")

        self.provider.calls.clear()
        await connector.refresh()
        after = await self.open().get_history()
        self.assertNotIn(old, self.provider.queried_dates(Metric.STEPS))
        self.assertIsNone(self.day(after, Metric.STEPS, old).value)
        self.assertEqual(self.day(after, Metric.STEPS, recent).value, 300)

    async def test_no_granted_metrics_causes_no_import(self):
        self.provider.granted.clear()
        connector = self.open()
        await connector.initialize()
        self.assertEqual((await connector.get_history()).status, "denied")
        self.assertFalse(self.provider.calls)

    async def test_metric_revoke_purges_and_regrant_needs_fresh_read(self):
        steps_day = self.provider.put(Metric.STEPS, 2, 70)
        sleep_day = self.provider.put(Metric.SLEEP, 2, 8600)
        connector = self.open()
        await connector.initialize()

        self.provider.granted.remove(Metric.STEPS)
        view = await connector.get_history()
        self.assert_excluded(view, Metric.STEPS)
        self.assertEqual(self.day(view, Metric.SLEEP, sleep_day).value, 8600)

        self.provider.granted.add(Metric.STEPS)
        reopened = self.open()
        self.assert_excluded(await reopened.get_history(), Metric.STEPS)
        self.provider.records[Metric.STEPS, steps_day] = 71
        await reopened.refresh()
        self.assertEqual(self.day(await reopened.get_history(), Metric.STEPS, steps_day).value, 71)

    async def test_unknown_provider_status_fails_closed_even_after_reopen(self):
        day = self.provider.put(Metric.STEPS, 2, 70)
        connector = self.open()
        await connector.initialize()
        self.assertEqual(self.day(await connector.get_history(), Metric.STEPS, day).value, 70)

        self.provider.calls.clear()
        for state in ("unavailable", "update_required", "error"):
            with self.subTest(state=state):
                self.provider.status = state
                reopened = self.open()
                unavailable = await reopened.get_history()
                self.assertEqual(unavailable.status, state)
                self.assert_excluded(unavailable, Metric.STEPS)
                await reopened.refresh()
        self.assertFalse(self.provider.calls)

    async def test_failed_metric_keeps_peer_progress_and_retries_old_window(self):
        old = self.provider.put(Metric.SLEEP, 81, 8000)
        self.provider.records[Metric.STEPS, old] = 70
        self.provider.fail_on.add((Metric.SLEEP, old))
        connector = self.open()
        await connector.initialize()
        first = await connector.get_history()
        self.assertEqual(self.day(first, Metric.STEPS, old).value, 70)
        self.assertIn(self.day(first, Metric.SLEEP, old).status, ("pending", "stale"))

        self.provider.calls.clear()
        self.provider.fail_on.clear()
        reopened = self.open()
        await reopened.refresh()
        self.assertIn(old, self.provider.queried_dates(Metric.SLEEP))
        self.assertNotIn(old, self.provider.queried_dates(Metric.STEPS))
        self.assertEqual(self.day(await reopened.get_history(), Metric.SLEEP, old).value, 8000)

    async def test_failed_read_marks_zero_stale_until_authoritative_null(self):
        measured = self.provider.put(Metric.STEPS, 2, 0)
        connector = self.open()
        await connector.initialize()
        source = self.day(await connector.get_history(), Metric.STEPS, measured)
        self.assertEqual((source.status, source.value, source.sources), ("ok", 0, (SOURCE,)))
        self.assertIsNotNone(source.observed_at)

        self.provider.fail_on.add((Metric.STEPS, measured))
        del self.provider.records[Metric.STEPS, measured]
        self.clock.advance(minutes=1)
        await connector.refresh()
        stale = self.day(await connector.get_history(), Metric.STEPS, measured)
        self.assertEqual(stale.status, "stale")
        self.assertEqual(stale.observed_at, source.observed_at)

        self.provider.fail_on.clear()
        await connector.refresh()
        empty = self.day(await self.open().get_history(), Metric.STEPS, measured)
        self.assertEqual((empty.status, empty.value, empty.sources), ("empty", None, ()))
        self.assertGreater(empty.observed_at, source.observed_at)

    async def test_long_absence_prunes_expired_rows_and_catches_up_retained_days(self):
        expired = self.provider.put(Metric.STEPS, 10, 100)
        connector = self.open()
        await connector.initialize()
        self.assertEqual(self.day(await connector.get_history(), Metric.STEPS, expired).value, 100)

        self.clock.advance(days=110)
        current = self.provider.put(Metric.STEPS, 85, 360)
        self.provider.calls.clear()
        await self.open().on_resume()
        view = await self.open().get_history()

        wanted = dates_between(self.provider.today - timedelta(days=90), self.provider.today)
        self.assertCountEqual(self.provider.queried_dates(Metric.STEPS), wanted)
        self.assertNotIn(expired, [day.date for day in view.days])
        self.assertEqual(self.day(view, Metric.STEPS, current).value, 360)

    async def test_weekly_reconciliation_corrects_older_value(self):
        old = self.provider.put(Metric.STEPS, 42, 110)
        connector = self.open()
        await connector.initialize()

        self.clock.advance(days=6)
        self.provider.records[Metric.STEPS, old] = 250
        self.provider.calls.clear()
        await connector.on_resume()
        self.assertNotIn(old, self.provider.queried_dates(Metric.STEPS))
        self.assertEqual(self.day(await connector.get_history(), Metric.STEPS, old).value, 110)

        self.clock.advance(days=1, seconds=1)
        self.provider.calls.clear()
        await connector.on_resume()
        self.assertIn(old, self.provider.queried_dates(Metric.STEPS))
        self.assertEqual(self.day(await connector.get_history(), Metric.STEPS, old).value, 250)

    async def test_explicit_reconciliation_replaces_an_older_deleted_fixture_immediately(self):
        old = self.provider.put(Metric.STEPS, 10, 310)
        connector = self.open()
        await connector.initialize()
        del self.provider.records[Metric.STEPS, old]
        await connector.refresh()
        self.assertEqual(self.day(await connector.get_history(), Metric.STEPS, old).value, 310)
        view = await connector.refresh(reconcile=True)
        row = self.day(view, Metric.STEPS, old)
        self.assertEqual((row.status, row.value), ("empty", None))

    async def test_sqlite_rolls_back_the_whole_failed_batch(self):
        day = self.provider.put(Metric.STEPS, 10, 310)
        await self.open().initialize()
        store = HistoryRepository(self.path)
        with self.assertRaises(sqlite3.Error):
            store.persist(day, day + timedelta(days=2), {
                Metric.STEPS: MetricResult("ok", "steps", (
                    DailyValue(day, 23), DailyValue(day + timedelta(days=1), object()),
                ), ()),
            }, set(), self.clock())
        view = await self.open().get_history()
        self.assertEqual(self.day(view, Metric.STEPS, day).value, 310)

    async def test_parallel_refreshes_coalesce_and_manual_refresh_is_not_throttled(self):
        connector = self.open(throttle=20)
        await connector.initialize()
        self.provider.calls.clear()
        await connector.on_resume()
        self.assertFalse(self.provider.calls)

        started, release = self.provider.block_next_reads()
        first = asyncio.create_task(connector.refresh())
        await asyncio.wait_for(started.wait(), 2)
        second = asyncio.create_task(connector.refresh())
        await asyncio.sleep(0)
        release.set()
        await asyncio.wait_for(asyncio.gather(first, second), 2)
        self.assertCountEqual(
            self.provider.queried_dates(Metric.STEPS),
            dates_between(TODAY - timedelta(days=7), TODAY),
        )

    async def test_disconnect_during_native_read_blocks_late_write_and_stays_disconnected(self):
        day = self.provider.put(Metric.STEPS, 2, 70)
        connector = self.open()
        await connector.initialize()

        self.provider.records[Metric.STEPS, day] = 900
        started, release = self.provider.block_next_reads()
        refresh = asyncio.create_task(connector.refresh())
        await asyncio.wait_for(started.wait(), 2)
        disconnect = asyncio.create_task(connector.disconnect())
        await asyncio.sleep(0)
        release.set()
        await asyncio.wait_for(disconnect, 2)
        await asyncio.wait_for(asyncio.gather(refresh, return_exceptions=True), 2)

        reopened = self.open()
        self.provider.calls.clear()
        after = await reopened.get_history()
        self.assertEqual(after.status, "disconnected")
        self.assert_excluded(after, Metric.STEPS)
        await reopened.on_resume()
        self.assertFalse(self.provider.calls)

    async def test_mid_refresh_revocation_cannot_commit_values_from_earlier_grant(self):
        day = self.provider.put(Metric.STEPS, 2, 70)
        connector = self.open()
        await connector.initialize()

        self.provider.records[Metric.STEPS, day] = 730
        started, release = self.provider.block_next_reads()
        refresh = asyncio.create_task(connector.refresh())
        await asyncio.wait_for(started.wait(), 2)
        self.provider.granted.remove(Metric.STEPS)
        release.set()
        await asyncio.wait_for(refresh, 2)
        self.assert_excluded(await connector.get_history(), Metric.STEPS)

        self.provider.granted.add(Metric.STEPS)
        self.assert_excluded(await self.open().get_history(), Metric.STEPS)

    async def test_mid_refresh_history_revoke_discards_pending_older_chunk(self):
        day = self.provider.put(Metric.STEPS, 72, 200)
        connector = self.open()
        await connector.initialize()
        self.assertEqual(self.day(await connector.get_history(), Metric.STEPS, day).value, 200)

        self.clock.advance(days=8)
        self.provider.records[Metric.STEPS, day] = 900
        started, release = self.provider.block_next_reads(day)
        refresh = asyncio.create_task(connector.refresh())
        await asyncio.wait_for(started.wait(), 2)
        self.provider.history = "denied"
        release.set()
        await asyncio.wait_for(refresh, 2)

        limited = self.day(await connector.get_history(), Metric.STEPS, day)
        self.assertEqual((limited.status, limited.value), ("limited", None))
        self.provider.history = "ready"
        self.assertIsNone(self.day(await self.open().get_history(), Metric.STEPS, day).value)

    async def test_mismatched_response_timezone_does_not_replace_rows(self):
        day = self.provider.put(Metric.STEPS, 2, 70)
        connector = self.open()
        await connector.initialize()

        self.provider.records[Metric.STEPS, day] = 800
        self.provider.changed_response_zone = "Pacific/Auckland"
        await connector.refresh()
        view = await connector.get_history()
        current = self.day(view, Metric.STEPS, day)
        self.assertNotEqual(current.value, 800)
        self.assertNotEqual(view.timezone, "Pacific/Auckland")

    async def test_timezone_change_uses_new_buckets_only_after_fresh_reads(self):
        day = self.provider.put(Metric.STEPS, 2, 70)
        connector = self.open()
        await connector.initialize()
        self.assertEqual(self.day(await connector.get_history(), Metric.STEPS, day).value, 70)

        self.provider.zone = "America/Vancouver"
        self.provider.records[Metric.STEPS, day] = 170
        self.assert_excluded(await connector.get_history(), Metric.STEPS)
        await connector.refresh()
        view = await self.open().get_history()
        self.assertEqual(view.timezone, "America/Vancouver")
        self.assertEqual(self.day(view, Metric.STEPS, day).value, 170)

    async def test_cancelled_refresh_can_retry_without_partial_late_write(self):
        day = self.provider.put(Metric.STEPS, 2, 70)
        connector = self.open()
        await connector.initialize()

        self.provider.records[Metric.STEPS, day] = 770
        started, release = self.provider.block_next_reads()
        refresh = asyncio.create_task(connector.refresh())
        await asyncio.wait_for(started.wait(), 2)
        refresh.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await refresh

        release.set()
        view = await connector.get_history()
        self.assertNotEqual(self.day(view, Metric.STEPS, day).value, 770)
        await connector.refresh()
        self.assertEqual(self.day(await connector.get_history(), Metric.STEPS, day).value, 770)

    async def test_native_timeout_never_creates_confirmed_empty_days(self):
        _, release = self.provider.block_next_reads()
        connector = self.open(timeout=0.01)
        await asyncio.wait_for(connector.initialize(), 2)
        view = await connector.get_history()
        self.assertFalse(any(day.status == "empty" for day in view.days))

        release.set()
        await connector.refresh()
        view = await connector.get_history()
        self.assertEqual(self.day(view, Metric.STEPS, TODAY - timedelta(days=1)).status, "empty")


if __name__ == "__main__":
    unittest.main()
