import unittest
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta

from warren_health_connect.contract import AccessSnapshot, Metric, SourceMode
from warren_health_connect.health_view_model import (
    DateRange,
    custom_range,
    preset_range,
    project_history,
)
from warren_health_connect.longitudinal import CachedDay, CachedSleepDay, HistoryView


DAY = timedelta(days=1)
TODAY = date(2026, 12, 6)
START = TODAY - 90 * DAY
ZONE = "Europe/Budapest"
MODE = SourceMode.DEMO_SEEDER
SOURCE = (MODE.package_name,)
OBSERVED = datetime(2026, 12, 6, 10, tzinfo=UTC)
YESTERDAY = TODAY - DAY


def access_snapshot(days_end=TODAY, history="ready", **statuses):
    states = {metric: statuses.get(metric.value, "ready") for metric in Metric}
    return AccessSnapshot("ok", history, ZONE, days_end, days_end - 29 * DAY, states)


def cache(metric, day, value, *, status=None, source=SOURCE, observed_at=OBSERVED):
    return CachedDay(
        metric, day, status or ("empty" if value is None else "ok"), value,
        "steps" if metric == Metric.STEPS else "seconds", source if value is not None else (), observed_at,
    )


def fixture():
    return HistoryView(
        "partial", access_snapshot(), ZONE, START, TODAY,
        (
            cache(Metric.STEPS, YESTERDAY, 1500),
            cache(Metric.STEPS, TODAY - 2 * DAY, 0),
            cache(Metric.STEPS, TODAY - 3 * DAY, None),
            cache(Metric.STEPS, TODAY - 4 * DAY, 600),
            cache(Metric.SLEEP, YESTERDAY, 1111),
            cache(Metric.SLEEP, TODAY - 2 * DAY, 2222),
            cache(Metric.SLEEP, TODAY - 3 * DAY, 3333),
            cache(Metric.SLEEP, TODAY - 4 * DAY, 4444),
            cache(Metric.EXERCISE, YESTERDAY, 3600),
            cache(Metric.EXERCISE, TODAY - 2 * DAY, 0),
            cache(Metric.EXERCISE, TODAY - 3 * DAY, 1800),
        ),
        (
            CachedSleepDay(YESTERDAY, "ok", 1800, 3600, SOURCE, OBSERVED),
            CachedSleepDay(TODAY - 2 * DAY, "ok", 12000, 24600, SOURCE, OBSERVED),
            CachedSleepDay(TODAY - 4 * DAY, "ok", 12000, None, SOURCE, OBSERVED),
        ),
    )


class DateRangeTests(unittest.TestCase):
    def test_presets_include_previous_completed_dates_only(self):
        view = fixture()
        for days in (7, 30, 90):
            with self.subTest(days=days):
                selected = preset_range(view, days)
                self.assertEqual(selected, DateRange(TODAY - days * DAY, TODAY))
                self.assertEqual(selected.end_inclusive, YESTERDAY)
                self.assertEqual(selected.day_count, days)

    def test_inclusive_picker_end_converts_across_dst_as_local_date(self):
        first = date(2026, 10, 24)
        end_inclusive = date(2026, 10, 25)
        self.assertEqual(custom_range(fixture(), first, end_inclusive), DateRange(first, date(2026, 10, 26)))
        self.assertEqual(custom_range(fixture(), end_inclusive, end_inclusive).day_count, 1)

    def test_invalid_or_unretained_selection_is_rejected(self):
        view = fixture()
        for value in (0, 31, 120, True, "7"):
            with self.subTest(preset=value), self.assertRaises(ValueError):
                preset_range(view, value)
        for start, end in (
            (START - DAY, YESTERDAY), (YESTERDAY, START), (YESTERDAY, TODAY),
            (YESTERDAY, date.max), (OBSERVED, YESTERDAY),
        ):
            with self.subTest(start=start, end=end), self.assertRaises(ValueError):
                custom_range(view, start, end)

    def test_absence_of_authorized_bounds_cannot_use_host_clock(self):
        with self.assertRaises(ValueError):
            preset_range(HistoryView("disconnected"))


class DashboardProjectionTests(unittest.TestCase):
    def project(self, view=None, window=None, **options):
        view = view if view is not None else fixture()
        window = window if window is not None else preset_range(view)
        return project_history(view, window, source_mode=options.pop("source_mode", MODE), **options)

    def point(self, projected, metric, day):
        return next(point for point in projected.series[metric].points if point.date == day)

    def test_native_step_and_exercise_summaries_exclude_missing_but_keep_zero(self):
        result = self.project()
        step = result.series[Metric.STEPS]
        self.assertEqual((step.unit, step.observed_days, step.requested_days), ("steps", 3, 7))
        self.assertEqual((step.total, step.average), (2100, 700.0))
        self.assertEqual(self.point(result, Metric.STEPS, TODAY - 2 * DAY).value, 0)
        empty = self.point(result, Metric.STEPS, TODAY - 3 * DAY)
        self.assertEqual((empty.status, empty.value), ("empty", None))
        self.assertEqual(self.point(result, Metric.STEPS, TODAY - 5 * DAY).status, "pending")
        exercise = result.series[Metric.EXERCISE]
        self.assertEqual((exercise.unit, exercise.total, exercise.observed_days), ("seconds", 5400, 3))

    def test_sleep_projection_uses_wake_only_and_never_falls_back_to_native_or_calendar_total(self):
        result = self.project()
        sleep = result.series[Metric.SLEEP]
        self.assertEqual((sleep.unit, sleep.total, sleep.average), ("seconds", 28200, 14100))
        self.assertEqual(self.point(result, Metric.SLEEP, TODAY - 2 * DAY).value, 24600)
        native_only = self.point(result, Metric.SLEEP, TODAY - 3 * DAY)
        calendar_only = self.point(result, Metric.SLEEP, TODAY - 4 * DAY)
        self.assertEqual((native_only.status, native_only.value), ("pending", None))
        self.assertEqual((calendar_only.status, calendar_only.value), ("empty", None))

    def test_cutoff_day_remains_visible_without_affecting_each_baseline(self):
        result = self.project(observation_cutoff=datetime(2026, 12, 5, 18, tzinfo=UTC))
        self.assertEqual(result.observation_cutoff.hour, 19)
        for metric, observed_days, expected in (
            (Metric.STEPS, 2, 600), (Metric.SLEEP, 1, 24600), (Metric.EXERCISE, 2, 1800),
        ):
            with self.subTest(metric=metric):
                self.assertTrue(self.point(result, metric, YESTERDAY).is_partial)
                self.assertFalse(self.point(result, metric, YESTERDAY - DAY).is_partial)
                self.assertIsNotNone(self.point(result, metric, YESTERDAY).value)
                series = result.series[metric]
                self.assertEqual((series.observed_days, series.requested_days, series.total), (observed_days, 7, expected))
        cutoff_only = self.project(
            window=DateRange(YESTERDAY, TODAY),
            observation_cutoff=datetime(2026, 12, 5, 18, tzinfo=UTC),
        ).series[Metric.STEPS]
        self.assertEqual((cutoff_only.observed_days, cutoff_only.total, cutoff_only.average), (0, None, None))

    def test_cutoff_accepts_explicit_device_timezone_and_rejects_naive_input(self):
        result = self.project(observation_cutoff=datetime(2026, 12, 4, 23, 45, tzinfo=UTC))
        self.assertEqual(result.observation_cutoff.date(), YESTERDAY)
        with self.assertRaises(ValueError):
            self.project(observation_cutoff=datetime(2026, 12, 5, 19))
        with self.assertRaises(ValueError):
            self.project(replace(fixture(), timezone="Invalid/Zone"), observation_cutoff=OBSERVED)

    def test_last_import_is_latest_authorized_time_in_retained_history(self):
        view = fixture()
        latest = OBSERVED + timedelta(minutes=5)
        older_date = cache(Metric.STEPS, TODAY - 20 * DAY, 1100, observed_at=latest)
        view = replace(view, days=(*view.days, older_date))
        self.assertEqual(self.project(view).last_import, latest)
        permission_revoked = access_snapshot(steps="denied")
        self.assertEqual(self.project(view, current_access=permission_revoked).last_import, OBSERVED)

    def test_revocation_masks_stale_view_for_single_metric_and_keeps_other_grants(self):
        current = access_snapshot(sleep="denied")
        result = self.project(current_access=current)
        sleep = result.series[Metric.SLEEP]
        self.assertEqual((sleep.access_status, sleep.observed_days, sleep.total), ("denied", 0, None))
        self.assertTrue(all(point.status == "denied" and point.value is None for point in sleep.points))
        self.assertEqual(result.series[Metric.STEPS].total, 2100)

    def test_all_current_grants_revoked_overrides_previously_successful_view(self):
        view = replace(fixture(), status="ok")
        revoked = access_snapshot(steps="denied", sleep="denied", exercise="denied")
        result = self.project(view, current_access=revoked)
        self.assertEqual(result.status, "denied")
        self.assertIsNone(result.last_import)
        self.assertTrue(all(series.total is None for series in result.series.values()))

    def test_new_permission_does_not_unhide_values_from_previously_denied_view(self):
        view = replace(fixture(), access=access_snapshot(sleep="denied"))
        projected = self.project(view, current_access=access_snapshot())
        self.assertIsNone(projected.series[Metric.SLEEP].total)
        self.assertEqual(projected.series[Metric.SLEEP].access_status, "pending")

    def test_history_revocation_and_date_or_zone_change_withhold_old_values(self):
        for current in (
            access_snapshot(history="denied"),
            access_snapshot(days_end=TODAY + DAY),
            replace(access_snapshot(), timezone="America/New_York"),
        ):
            with self.subTest(current=current):
                result = self.project(current_access=current)
                self.assertEqual(result.status, "error")
                self.assertIsNone(result.last_import)
                self.assertTrue(all(series.total is None for series in result.series.values()))

    def test_history_denied_projection_preserves_older_limited_dates_and_recent_values(self):
        view = fixture()
        older_date = TODAY - 45 * DAY
        older = cache(Metric.STEPS, older_date, 300, status="limited")
        view = replace(view, access=access_snapshot(history="denied"), days=(*view.days, older))
        window = preset_range(view, 90)
        result = self.project(view, window)
        self.assertEqual(result.range.start_date, START)
        self.assertEqual(self.point(result, Metric.STEPS, older_date).status, "limited")
        self.assertIsNone(self.point(result, Metric.STEPS, older_date).value)
        self.assertEqual(self.point(result, Metric.STEPS, YESTERDAY).value, 1500)

    def test_provider_failure_and_disconnect_hide_values_and_observation_times(self):
        view = fixture()
        for status in ("unavailable", "update_required", "error"):
            with self.subTest(status=status):
                result = self.project(current_access=AccessSnapshot(status, status))
                self.assertEqual(result.status, status)
                self.assertIsNone(result.last_import)
                self.assertTrue(all(series.total is None for series in result.series.values()))
        disconnected = self.project(replace(view, status="disconnected"), current_access=access_snapshot())
        self.assertEqual(disconnected.status, "disconnected")
        self.assertTrue(all(series.total is None for series in disconnected.series.values()))

    def test_derived_error_and_native_stale_supply_gaps_without_numeric_values(self):
        view = fixture()
        stale = cache(Metric.STEPS, TODAY - 5 * DAY, 1200, status="stale")
        failed = CachedSleepDay(TODAY - 3 * DAY, "stale", 1800, 10000, SOURCE, OBSERVED, "error")
        result = self.project(replace(view, days=(*view.days, stale), sleep_features=(*view.sleep_features, failed)))
        self.assertEqual(self.point(result, Metric.STEPS, TODAY - 5 * DAY).status, "stale")
        self.assertIsNone(self.point(result, Metric.STEPS, TODAY - 5 * DAY).value)
        self.assertEqual(self.point(result, Metric.SLEEP, TODAY - 3 * DAY).status, "error")
        self.assertIsNone(self.point(result, Metric.SLEEP, TODAY - 3 * DAY).value)

    def test_foreign_origin_invalidates_projection_including_other_metrics(self):
        view = fixture()
        foreign = cache(Metric.STEPS, TODAY - 14 * DAY, 3111, source=("example.foreign",))
        result = self.project(replace(view, days=(*view.days, foreign)))
        self.assertEqual(result.status, "error")
        self.assertTrue(all(series.total is None for series in result.series.values()))
        self.assertIsNone(result.last_import)

    def test_toolbox_native_missing_provenance_allowed_only_with_bound_source_context(self):
        view = fixture()
        scoped = replace(view, days=(cache(Metric.STEPS, YESTERDAY, 500, source=()),), sleep_features=())
        self.assertEqual(self.project(scoped, source_mode=SourceMode.TOOLBOX).series[Metric.STEPS].total, 500)
        self.assertEqual(self.project(scoped).status, "error")


if __name__ == "__main__":
    unittest.main()
