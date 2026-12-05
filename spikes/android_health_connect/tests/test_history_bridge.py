import unittest
from datetime import date
from unittest.mock import AsyncMock, patch

from warren_health_connect import HealthConnect, Metric, SourceMode


def snapshot(history):
    return {
        "schema_version": 1,
        "status": "ok",
        "history": history,
        "timezone": "Europe/Budapest",
        "today": "2026-03-30",
        "basic_start": "2026-03-01",
        "metrics": {"steps": "ready", "sleep": "denied", "exercise": "denied"},
    }


class HistoryBridgeTests(unittest.IsolatedAsyncioTestCase):
    async def test_access_checks_never_invoke_a_permission_request(self):
        with patch.object(HealthConnect, "_invoke_method", new_callable=AsyncMock) as call:
            for history in ("denied", "ready", "unsupported"):
                call.return_value = snapshot(history)
                access = await HealthConnect().access_snapshot()
                self.assertEqual(access.history, history)
                self.assertEqual(access.metrics[Metric.SLEEP], "denied")
                self.assertEqual(access.basic_start, date(2026, 3, 1))
            self.assertTrue(all(request.args == ("accessSnapshot",) for request in call.await_args_list))

    async def test_history_prompt_is_separate_from_selected_basic_permissions(self):
        with patch.object(HealthConnect, "_invoke_method", new_callable=AsyncMock) as call:
            service = HealthConnect()
            call.return_value = snapshot("denied")
            await service.request_permissions((Metric.STEPS, Metric.EXERCISE))
            call.assert_awaited_once_with("requestPermissions", {"metrics": ["steps", "exercise"]}, timeout=180)
            call.reset_mock(return_value=True)
            call.return_value = snapshot("ready")
            self.assertEqual(await service.request_history_permission(), "ready")
            call.assert_awaited_once_with("requestHistoryPermission", timeout=180)

    async def test_provider_failures_and_malformed_access_fail_closed(self):
        with patch.object(HealthConnect, "_invoke_method", new_callable=AsyncMock) as call:
            for state in ("update_required", "unavailable", "error"):
                call.return_value = {"schema_version": 1, "status": state}
                access = await HealthConnect().access_snapshot()
                self.assertEqual(access.history, state)
                self.assertEqual(dict(access.metrics), {})
            call.return_value = {**snapshot("ready"), "today": None}
            self.assertEqual(await HealthConnect().history_status(), "error")

    async def test_aggregate_read_passes_bounds_without_raw_session_request(self):
        start, end = date(2026, 3, 1), date(2026, 3, 30)
        with patch.object(HealthConnect, "_invoke_method", new_callable=AsyncMock) as call:
            call.return_value = {"schema_version": 1, "status": "error"}
            await HealthConnect().read_aggregates(start, end, (Metric.STEPS,), toolbox_only=True)
            call.assert_awaited_once_with("readAggregates", {
                "metrics": ["steps"], "start_date": "2026-03-01", "end_date": "2026-03-30", "toolbox_only": True,
            }, timeout=90)

    async def test_explicit_mode_reaches_live_and_aggregate_queries(self):
        start, end = date(2026, 3, 1), date(2026, 3, 2)
        with patch.object(HealthConnect, "_invoke_method", new_callable=AsyncMock) as call:
            service = HealthConnect()
            call.return_value = {"schema_version": 1, "status": "error"}
            await service.read(start, end, (Metric.SLEEP,), source_mode=SourceMode.DEMO_SEEDER)
            await service.read_aggregates(start, end, (Metric.SLEEP,), source_mode=SourceMode.TOOLBOX)
            first, second = call.await_args_list
            self.assertEqual(first.args, ("read", {
                "metrics": ["sleep"], "start_date": "2026-03-01", "end_date": "2026-03-02",
                "source_mode": "demo_seeder",
            }))
            self.assertEqual(second.args, ("readAggregates", {
                "metrics": ["sleep"], "start_date": "2026-03-01", "end_date": "2026-03-02",
                "source_mode": "toolbox",
            }))

    async def test_arbitrary_and_conflicting_origins_never_reach_bridge(self):
        start, end = date(2026, 3, 1), date(2026, 3, 2)
        with patch.object(HealthConnect, "_invoke_method", new_callable=AsyncMock) as call:
            service = HealthConnect()
            for selection in ("com.warren.demoseeder", "all", ""):
                with self.assertRaises(ValueError):
                    await service.read(start, end, (Metric.STEPS,), source_mode=selection)
            with self.assertRaises(ValueError):
                await service.read_aggregates(
                    start, end, (Metric.STEPS,), source_mode=SourceMode.DEMO_SEEDER, toolbox_only=True,
                )
            call.assert_not_awaited()

    async def test_seeder_rejects_mixed_or_missing_provenance(self):
        start, end = date(2026, 3, 1), date(2026, 3, 2)
        seeder = SourceMode.DEMO_SEEDER.package_name
        toolbox = SourceMode.TOOLBOX.package_name
        day = {"date": start.isoformat(), "value": 3600, "sources": [seeder]}
        session = {
            "start": "2026-03-01T10:00:00+00:00", "end": "2026-03-01T11:00:00+00:00",
            "duration_seconds": 3600, "source": seeder, "exercise_type": None,
        }
        metric = {"status": "ok", "unit": "seconds", "days": [day], "sessions": [session]}
        payload = {
            "schema_version": 1, "status": "ok", "timezone": "Europe/Budapest",
            "start_date": start.isoformat(), "end_date": end.isoformat(), "metrics": {"sleep": metric},
        }
        with patch.object(HealthConnect, "_invoke_method", new_callable=AsyncMock, return_value=payload):
            service = HealthConnect()
            exact = await service.read(start, end, (Metric.SLEEP,), source_mode=SourceMode.DEMO_SEEDER)
            self.assertEqual(exact.status, "ok")
            for sources in ([toolbox], [seeder, toolbox], []):
                day["sources"] = sources
                result = await service.read(start, end, (Metric.SLEEP,), source_mode=SourceMode.DEMO_SEEDER)
                self.assertEqual(result.status, "error")
            day["sources"] = [seeder]
            session["source"] = toolbox
            result = await service.read(start, end, (Metric.SLEEP,), source_mode=SourceMode.DEMO_SEEDER)
            self.assertEqual(result.status, "error")
            metric.update(days=[{"date": start.isoformat(), "value": None, "sources": []}], sessions=[], status="empty")
            empty = await service.read(start, end, (Metric.SLEEP,), source_mode=SourceMode.DEMO_SEEDER)
            self.assertEqual(empty.metrics[Metric.SLEEP].status, "empty")

    async def test_explicit_toolbox_preserves_aggregates_when_provider_omits_provenance(self):
        start, end = date(2026, 3, 1), date(2026, 3, 2)
        day = {"date": start.isoformat(), "value": 100, "sources": []}
        payload = {
            "schema_version": 1, "status": "ok", "timezone": "Europe/Budapest",
            "start_date": start.isoformat(), "end_date": end.isoformat(),
            "metrics": {"steps": {"status": "ok", "unit": "steps", "days": [day], "sessions": []}},
        }
        with patch.object(HealthConnect, "_invoke_method", new_callable=AsyncMock, return_value=payload):
            service = HealthConnect()
            args = (start, end, (Metric.STEPS,))
            result = await service.read_aggregates(*args, source_mode=SourceMode.TOOLBOX)
            self.assertEqual(result.metrics[Metric.STEPS].days[0].value, 100)
            day["sources"] = [SourceMode.DEMO_SEEDER.package_name]
            self.assertEqual((await service.read_aggregates(*args, source_mode=SourceMode.TOOLBOX)).status, "error")
