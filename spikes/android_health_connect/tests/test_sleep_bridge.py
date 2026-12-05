import unittest
from datetime import UTC, date, datetime, timedelta
from unittest.mock import AsyncMock, patch

from warren_health_connect import HealthConnect, SourceMode


START = date(2026, 10, 25)
END = START + timedelta(days=1)
SEEDER = SourceMode.DEMO_SEEDER


def payload(status="ok", **fields):
    session = {
        "start": "2026-10-24T18:00:00Z", "end": "2026-10-24T22:00:00Z", "duration_seconds": 14400,
        "source": SEEDER.package_name, "exercise_type": None,
    }
    return {
        "schema_version": 1, "status": status, "timezone": "Europe/Budapest",
        "start_date": START.isoformat(), "end_date": END.isoformat(), "covered_from": START.isoformat(),
        "as_of": "2026-12-05T19:00:00Z", "sessions": [session] if status == "ok" else [], **fields,
    }


class SleepBridgeTests(unittest.IsolatedAsyncioTestCase):
    async def read(self, service, *, source=SEEDER, basic_floor=None):
        return await service.read_sleep_sessions(START, END, source_mode=source, authorized_start=basic_floor)

    async def test_native_call_preserves_exact_source_floor_and_midnight_end(self):
        with patch.object(HealthConnect, "_invoke_method", new_callable=AsyncMock, return_value=payload()) as call:
            floor = START - timedelta(days=12)
            result = await self.read(HealthConnect(), basic_floor=floor)
            call.assert_awaited_once_with("readSleepSessions", {
                "start_date": START.isoformat(), "end_date": END.isoformat(), "source_mode": SEEDER.value,
                "authorized_start": floor.isoformat(),
            }, timeout=90)
            self.assertEqual((result.status, result.covered_from), ("ok", START))
            self.assertEqual(result.sessions[0].end, datetime(2026, 10, 24, 22, tzinfo=UTC))
            self.assertEqual(result.as_of, datetime(2026, 12, 5, 19, tzinfo=UTC))

    async def test_empty_limited_and_permission_failures_are_distinct(self):
        with patch.object(HealthConnect, "_invoke_method", new_callable=AsyncMock) as call:
            service = HealthConnect()
            call.return_value = payload("empty")
            empty = await self.read(service)
            self.assertEqual((empty.status, empty.covered_from), ("empty", START))
            call.return_value = payload("limited", covered_from=END.isoformat())
            limited = await self.read(service)
            self.assertEqual((limited.status, limited.covered_from), ("limited", END))
            for status in ("denied", "unsupported", "unavailable", "update_required", "invalid_input", "error"):
                call.return_value = {"schema_version": 1, "status": status}
                failed = await self.read(service)
                self.assertEqual(failed.status, status)
                self.assertEqual(failed.sessions, ())
                self.assertIsNone(failed.covered_from)

    async def test_malformed_coverage_foreign_origin_and_future_sessions_fail_closed(self):
        wrong_origin = payload()
        wrong_origin["sessions"][0]["source"] = SourceMode.TOOLBOX.package_name
        with patch.object(HealthConnect, "_invoke_method", new_callable=AsyncMock) as call:
            service = HealthConnect()
            for malformed in (
                wrong_origin, payload(as_of="2026-10-24T21:59:00Z"), payload(as_of="2026-12-05T19:00:00"),
                payload("limited"), payload(covered_from=END.isoformat()), payload(start_date="2026-10-24"),
            ):
                call.return_value = malformed
                result = await self.read(service)
                self.assertEqual((result.status, result.sessions), ("error", ()))

    async def test_unscoped_calls_and_oversize_windows_never_reach_native(self):
        with patch.object(HealthConnect, "_invoke_method", new_callable=AsyncMock) as call:
            service = HealthConnect()
            for source in (None, "com.warren.demoseeder", "unfiltered"):
                with self.assertRaises(ValueError):
                    await self.read(service, source=source)
            with self.assertRaises(ValueError):
                await service.read_sleep_sessions(
                    START, START + timedelta(days=31), source_mode=SEEDER, authorized_start=None,
                )
            call.assert_not_awaited()
