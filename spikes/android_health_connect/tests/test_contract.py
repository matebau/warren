import copy
import unittest
from dataclasses import FrozenInstanceError
from datetime import date, datetime, timedelta
from unittest.mock import AsyncMock, patch

from warren_health_connect import HealthConnect
from warren_health_connect.contract import (
    Metric,
    build_read_args,
    decode_read_result,
    normalize_metrics,
)


START = date(2025, 3, 29)
END = date(2025, 4, 1)
METRICS = (Metric.STEPS, Metric.SLEEP, Metric.EXERCISE)


def metric_result(status, unit, days=(), sessions=()):
    return {
        "status": status,
        "unit": unit,
        "days": [{"date": date, "value": total} for date, total in days],
        "sessions": list(sessions),
    }


def result_payload():
    return {
        "status": "ok",
        "schema_version": 1,
        "timezone": "Europe/Budapest",
        "start_date": "2025-03-29",
        "end_date": "2025-04-01",
        "metrics": {
            "steps": metric_result(
                "ok", "steps", [("2025-03-29", None), ("2025-03-30", 0), ("2025-03-31", 21)]
            ),
            "sleep": metric_result(
                "ok",
                "seconds",
                [("2025-03-29", 1800), ("2025-03-30", 19800), ("2025-03-31", None)],
                [
                    {
                        "start": "2025-03-29T22:30:00Z",
                        "end": "2025-03-30T04:30:00Z",
                        "duration_seconds": 21600,
                        "source": "dev.fixture.sleep",
                        "exercise_type": None,
                    }
                ],
            ),
            "exercise": metric_result("denied", "seconds"),
        },
    }


class ReadArgumentTests(unittest.TestCase):
    def test_explicit_bounds_are_iso_dates_and_metrics_keep_order(self):
        self.assertEqual(
            build_read_args(START, END, [Metric.SLEEP, "steps"]),
            {
                "start_date": "2025-03-29",
                "end_date": "2025-04-01",
                "metrics": ["sleep", "steps"],
            },
        )

    def test_default_does_not_send_host_local_dates(self):
        self.assertEqual(build_read_args(None, None, [Metric.STEPS]), {"metrics": ["steps"]})

    def test_normalize_metrics_accepts_a_single_pass_iterable(self):
        self.assertEqual(
            tuple(normalize_metrics(metric for metric in ("exercise", Metric.STEPS))),
            (Metric.EXERCISE, Metric.STEPS),
        )

    def test_invalid_metric_collections(self):
        invalid_values = ([], ["steps", Metric.STEPS], ["unknown"], "steps", [True], None)
        for metrics in invalid_values:
            with self.subTest(metrics=metrics), self.assertRaises((TypeError, ValueError)):
                normalize_metrics(metrics)

    def test_window_accepts_exactly_thirty_calendar_days(self):
        end = START + timedelta(days=30)
        self.assertEqual(build_read_args(START, end, METRICS)["end_date"], end.isoformat())

    def test_bad_windows_are_rejected_before_channel_call(self):
        invalid_windows = (
            (START, None),
            (None, END),
            (END, START),
            (START, START),
            (START, START + timedelta(days=31)),
            ("2025-03-29", END),
            (datetime(2025, 3, 29), END),
        )
        for start, end in invalid_windows:
            with self.subTest(start=start, end=end), self.assertRaises((TypeError, ValueError)):
                build_read_args(start, end, METRICS)


class ReadResultTests(unittest.TestCase):
    def test_partial_grants_keep_available_metric_results(self):
        result = decode_read_result(result_payload(), METRICS)
        self.assertEqual(result.status, "ok")
        self.assertEqual(result.schema_version, 1)
        self.assertEqual(result.timezone, "Europe/Budapest")
        self.assertEqual(str(result.start_date), START.isoformat())
        self.assertEqual(str(result.end_date), END.isoformat())
        self.assertEqual(result.metrics[Metric.STEPS].status, "ok")
        self.assertEqual(result.metrics[Metric.SLEEP].status, "ok")
        self.assertEqual(result.metrics[Metric.EXERCISE].status, "denied")
        self.assertEqual(result.metrics[Metric.EXERCISE].days, ())
        self.assertEqual(result.metrics[Metric.EXERCISE].sessions, ())

    def test_complete_days_are_ordered_and_preserve_missing_versus_zero(self):
        result = decode_read_result(result_payload(), METRICS)
        steps = result.metrics[Metric.STEPS]
        self.assertEqual(steps.unit, "steps")
        self.assertEqual(
            [day.date for day in steps.days],
            [date(2025, 3, 29), date(2025, 3, 30), date(2025, 3, 31)],
        )
        self.assertEqual([day.value for day in steps.days], [None, 0, 21])
        self.assertEqual(steps.sessions, ())

    def test_daily_provenance_preserves_provider_packages_only(self):
        payload = result_payload()
        steps = payload["metrics"]["steps"]["days"]
        steps[2]["sources"] = ["dev.fixture.second", "dev.fixture.first", "dev.fixture.first"]
        result = decode_read_result(payload, METRICS)
        self.assertEqual(result.metrics[Metric.STEPS].days[2].sources, ("dev.fixture.first", "dev.fixture.second"))
        self.assertEqual(result.metrics[Metric.STEPS].days[0].sources, ())
        steps[0]["sources"] = ["dev.fixture.first"]
        with self.assertRaises(ValueError):
            decode_read_result(payload, METRICS)

    def test_cross_midnight_sleep_session_preserves_instants_across_dst(self):
        result = decode_read_result(result_payload(), METRICS)
        sleep = result.metrics[Metric.SLEEP]
        self.assertEqual(sleep.unit, "seconds")
        self.assertEqual([day.value for day in sleep.days], [1800, 19800, None])
        self.assertEqual(len(sleep.sessions), 1)
        session = sleep.sessions[0]
        start = session.start
        end = session.end
        self.assertIsNotNone(start.utcoffset())
        self.assertIsNotNone(end.utcoffset())
        self.assertEqual(start, datetime.fromisoformat("2025-03-29T22:30:00Z"))
        self.assertEqual(end, datetime.fromisoformat("2025-03-30T04:30:00Z"))
        self.assertEqual(session.duration_seconds, 21600)
        self.assertEqual(session.source, "dev.fixture.sleep")
        self.assertIsNone(session.exercise_type)

    def test_autumn_dst_day_can_have_twenty_five_elapsed_hours(self):
        payload = {
            "status": "ok",
            "schema_version": 1,
            "timezone": "Europe/Budapest",
            "start_date": "2025-10-26",
            "end_date": "2025-10-27",
            "metrics": {
                "sleep": metric_result(
                    "ok",
                    "seconds",
                    [("2025-10-26", 25 * 3600)],
                    [
                        {
                            "start": "2025-10-26T00:00:00+02:00",
                            "end": "2025-10-27T00:00:00+01:00",
                            "duration_seconds": 25 * 3600,
                            "source": "dev.fixture.sleep",
                            "exercise_type": None,
                        }
                    ],
                ),
            },
        }
        sleep = decode_read_result(payload, [Metric.SLEEP]).metrics[Metric.SLEEP]
        self.assertEqual(sleep.days[0].value, 25 * 3600)
        self.assertEqual(sleep.sessions[0].end - sleep.sessions[0].start, timedelta(hours=25))

    def test_exercise_retains_native_type_without_adding_overlapping_totals(self):
        payload = result_payload()
        payload["metrics"]["exercise"] = metric_result(
            "ok",
            "seconds",
            [("2025-03-29", None), ("2025-03-30", 3600), ("2025-03-31", None)],
            [
                {
                    "start": "2025-03-30T08:00:00Z",
                    "end": "2025-03-30T09:00:00Z",
                    "duration_seconds": 3600,
                    "source": "dev.fixture.workout",
                    "exercise_type": 79,
                },
                {
                    "start": "2025-03-30T08:10:00Z",
                    "end": "2025-03-30T08:40:00Z",
                    "duration_seconds": 1800,
                    "source": "dev.fixture.another_workout",
                    "exercise_type": 79,
                },
            ],
        )
        exercise = decode_read_result(payload, METRICS).metrics[Metric.EXERCISE]
        self.assertEqual(exercise.days[1].value, 3600)
        self.assertEqual([session.duration_seconds for session in exercise.sessions], [3600, 1800])
        self.assertEqual([session.exercise_type for session in exercise.sessions], [79, 79])

    def test_two_distinct_sessions_can_have_equal_public_fields(self):
        payload = result_payload()
        sessions = payload["metrics"]["sleep"]["sessions"]
        sessions.append(dict(sessions[0]))
        sleep = decode_read_result(payload, METRICS).metrics[Metric.SLEEP]
        self.assertEqual(len(sleep.sessions), 2)
        self.assertEqual(sleep.sessions[0], sleep.sessions[1])

    def test_empty_and_error_are_distinct_from_denial(self):
        payload = result_payload()
        payload["metrics"]["sleep"] = metric_result(
            "empty",
            "seconds",
            [(day.isoformat(), None) for day in (START, START + timedelta(days=1), END - timedelta(days=1))],
        )
        payload["metrics"]["exercise"] = metric_result("error", "seconds")
        result = decode_read_result(payload, METRICS)
        self.assertEqual(result.metrics[Metric.SLEEP].status, "empty")
        self.assertEqual([day.value for day in result.metrics[Metric.SLEEP].days], [None, None, None])
        self.assertEqual(result.metrics[Metric.EXERCISE].status, "error")
        self.assertEqual(result.metrics[Metric.EXERCISE].days, ())

    def test_provider_and_request_failures_preserve_distinct_states(self):
        for status in ("invalid_input", "unavailable", "update_required", "error"):
            with self.subTest(status=status):
                result = decode_read_result({"schema_version": 1, "status": status}, METRICS)
                self.assertEqual(result.status, status)
                self.assertIsNone(result.timezone)
                self.assertIsNone(result.start_date)
                self.assertIsNone(result.end_date)
                self.assertFalse(result.metrics)

    def test_repeated_reads_are_independent_immutable_snapshots(self):
        payload = result_payload()
        first = decode_read_result(payload, METRICS)
        second = decode_read_result(copy.deepcopy(payload), METRICS)
        self.assertEqual(first, second)
        payload["metrics"]["steps"]["days"][1]["value"] = 9999
        self.assertEqual(first.metrics[Metric.STEPS].days[1].value, 0)
        self.assertEqual(second.metrics[Metric.STEPS].days[1].value, 0)
        with self.assertRaises(FrozenInstanceError):
            first.status = "error"
        with self.assertRaises(TypeError):
            first.metrics[Metric.STEPS] = first.metrics[Metric.SLEEP]

    def test_rejects_bad_schema_version_and_unknown_states(self):
        for key, value in (("schema_version", 2), ("status", "unknown")):
            with self.subTest(key=key):
                payload = result_payload()
                payload[key] = value
                with self.assertRaises(ValueError):
                    decode_read_result(payload, METRICS)

    def test_rejects_unexpected_or_omitted_metric(self):
        for replacement in ({}, {"other": {}}):
            with self.subTest(replacement=replacement):
                payload = result_payload()
                del payload["metrics"]["steps"]
                payload["metrics"].update(replacement)
                with self.assertRaises(ValueError):
                    decode_read_result(payload, METRICS)

    def test_rejects_non_chronological_or_incomplete_daily_series(self):
        days = result_payload()["metrics"]["steps"]["days"]
        for malformed_days in (days[::-1], days[:-1], [days[0], days[0], days[2]]):
            with self.subTest(days=malformed_days):
                payload = result_payload()
                payload["metrics"]["steps"]["days"] = malformed_days
                with self.assertRaises(ValueError):
                    decode_read_result(payload, METRICS)

    def test_rejects_negative_boolean_or_non_numeric_measurements(self):
        for measurement in (-1, True, "0"):
            with self.subTest(measurement=measurement):
                payload = result_payload()
                payload["metrics"]["steps"]["days"][1]["value"] = measurement
                with self.assertRaises(ValueError):
                    decode_read_result(payload, METRICS)

    def test_rejects_reversed_or_naive_session_times(self):
        examples = (
            ("2025-03-29T22:30:00", "2025-03-30T04:30:00Z"),
            ("2025-03-30T04:30:00Z", "2025-03-29T22:30:00Z"),
        )
        for start, end in examples:
            with self.subTest(start=start, end=end):
                payload = result_payload()
                payload["metrics"]["sleep"]["sessions"][0].update(start=start, end=end)
                with self.assertRaises(ValueError):
                    decode_read_result(payload, METRICS)


class ServiceChannelTests(unittest.IsolatedAsyncioTestCase):
    async def test_read_passes_arguments_without_requesting_permission(self):
        invoke = AsyncMock(return_value=result_payload())
        with patch.object(HealthConnect, "_invoke_method", invoke):
            result = await HealthConnect().read(START, END, METRICS)

        invoke.assert_awaited_once()
        method, arguments = invoke.await_args.args
        self.assertEqual(method, "read")
        self.assertEqual(arguments, build_read_args(START, END, METRICS))
        self.assertEqual(result.status, "ok")

    async def test_argument_validation_never_calls_native_channel(self):
        invoke = AsyncMock()
        with patch.object(HealthConnect, "_invoke_method", invoke):
            with self.assertRaises(ValueError):
                await HealthConnect().read(START, None, METRICS)
            with self.assertRaises(ValueError):
                await HealthConnect().request_permissions(["steps", "steps"])
        invoke.assert_not_awaited()

    async def test_permission_request_selects_only_supplied_metrics(self):
        invoke = AsyncMock(return_value={"metrics": {"sleep": "ready", "exercise": "denied"}})
        with patch.object(HealthConnect, "_invoke_method", invoke):
            grants = await HealthConnect().request_permissions([Metric.SLEEP, Metric.EXERCISE])

        self.assertEqual(grants, {Metric.SLEEP: "ready", Metric.EXERCISE: "denied"})
        invoke.assert_awaited_once()
        self.assertEqual(invoke.await_args.args, ("requestPermissions", {"metrics": ["sleep", "exercise"]}))

    async def test_read_failure_returns_no_stale_values(self):
        invoke = AsyncMock(side_effect=[result_payload(), TimeoutError("synthetic transport failure")])
        service = HealthConnect()
        with patch.object(HealthConnect, "_invoke_method", invoke):
            first = await service.read(START, END, METRICS)
            second = await service.read(START, END, METRICS)
        self.assertEqual(first.metrics[Metric.STEPS].days[-1].value, 21)
        self.assertEqual(second.status, "error")
        self.assertFalse(second.metrics)

    async def test_legacy_steps_methods_preserve_call_and_response_shape(self):
        payload = result_payload()
        payload["metrics"] = {"steps": payload["metrics"]["steps"]}
        invoke = AsyncMock(side_effect=[
            {"metrics": {"steps": "denied"}},
            {"metrics": {"steps": "ready"}},
            payload,
        ])
        service = HealthConnect()
        with patch.object(HealthConnect, "_invoke_method", invoke):
            self.assertEqual(await service.status(), {"status": "denied"})
            self.assertEqual(await service.request_steps(), {"status": "ready"})
            steps = await service.read_daily_steps()
        self.assertEqual(
            steps,
            {
                "status": "ok",
                "timezone": "Europe/Budapest",
                "days": [
                    {"date": "2025-03-29", "steps": None},
                    {"date": "2025-03-30", "steps": 0},
                    {"date": "2025-03-31", "steps": 21},
                ],
            },
        )
        self.assertEqual(
            [call.args for call in invoke.await_args_list],
            [
                ("metricStatus", {"metrics": ["steps"]}),
                ("requestPermissions", {"metrics": ["steps"]}),
                ("read", {"metrics": ["steps"]}),
            ],
        )


if __name__ == "__main__":
    unittest.main()
