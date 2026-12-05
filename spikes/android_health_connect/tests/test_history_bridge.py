import unittest
from datetime import date
from unittest.mock import AsyncMock, patch

from warren_health_connect import HealthConnect, Metric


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
