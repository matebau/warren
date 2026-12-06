from collections.abc import Iterable, Mapping
from datetime import date, datetime, timedelta
from types import MappingProxyType
from typing import Literal, Required, TypedDict

import flet as ft

from .contract import (
    AccessSnapshot, HistoryStatus, Metric, PermissionStatus, QueryResult, build_read_args, decode_read_result,
    MAX_DAYS, SCHEMA_VERSION, SourceMode, _decode_session, normalize_metrics,
)
from .sleep_features import MAX_SLEEP_SPAN, RawSleepResult


class StepDay(TypedDict):
    date: str
    steps: int | None


class StepsResult(TypedDict, total=False):
    status: Required[Literal["ready", "denied", "unavailable", "update_required", "empty", "ok", "error"]]
    timezone: str
    days: list[StepDay]


@ft.control("WarrenHealthConnect")
class HealthConnect(ft.Service):
    """Local, read-only on-device health access for a Flet page.

    Android answers from Health Connect, iOS from Apple HealthKit, over the same
    method channel and reply contract (see ``contract.py`` and the iOS plugin).
    """

    async def metric_status(
        self, metrics: Iterable[Metric | str] = tuple(Metric),
    ) -> Mapping[Metric, PermissionStatus]:
        return await self._permissions("metricStatus", metrics, 15)

    async def request_permissions(
        self, metrics: Iterable[Metric | str],
    ) -> Mapping[Metric, PermissionStatus]:
        """Request access to the selected metrics from an explicit user action."""
        return await self._permissions("requestPermissions", metrics, 180)

    async def read(
        self, start_date: date | None = None, end_date: date | None = None,
        metrics: Iterable[Metric | str] = tuple(Metric), *, source_mode: SourceMode | str | None = None,
    ) -> QueryResult:
        """Read a complete local date window, without opening a permission prompt."""
        selected = normalize_metrics(metrics)
        args = build_read_args(start_date, end_date, selected)
        mode = SourceMode(source_mode) if source_mode is not None else None
        if mode is not None:
            args["source_mode"] = mode.value
        return await self._read("read", args, selected, mode)

    async def read_aggregates(
        self, start_date: date, end_date: date, metrics: Iterable[Metric | str], *, toolbox_only: bool = False,
        source_mode: SourceMode | str | None = None,
    ) -> QueryResult:
        """Read native aggregates for acquisition without scanning raw sessions."""
        selected = normalize_metrics(metrics)
        args = build_read_args(start_date, end_date, selected)
        mode = SourceMode(source_mode) if source_mode is not None else None
        if mode is not None and toolbox_only:
            raise ValueError("Choose one source selection")
        if mode is None:
            args["toolbox_only"] = toolbox_only
        else:
            args["source_mode"] = mode.value
        return await self._read("readAggregates", args, selected, mode)

    async def _read(self, method, args, selected, mode: SourceMode | None) -> QueryResult:
        try:
            response = await self._invoke_method(method, args, timeout=90)
            return decode_read_result(response, selected, source_mode=mode)
        except (RuntimeError, TimeoutError, ValueError):
            return decode_read_result({"schema_version": 1, "status": "error"}, selected)

    async def read_sleep_sessions(
        self, start_date: date, end_date: date, *, source_mode: SourceMode | str, authorized_start: date | None,
    ) -> RawSleepResult:
        """Read source-scoped original Sleep intervals for completed dates and the required lookback."""
        mode = SourceMode(source_mode)
        if (type(start_date) is not date or type(end_date) is not date
                or not 1 <= (end_date - start_date).days <= MAX_DAYS):
            raise ValueError("Supply both bounds spanning one to 30 days")
        if authorized_start is not None and type(authorized_start) is not date:
            raise ValueError("Supply a basic access floor as a date or None for extended history")
        args = {
            "start_date": start_date.isoformat(), "end_date": end_date.isoformat(),
            "source_mode": mode.value, "authorized_start": authorized_start.isoformat() if authorized_start else None,
        }
        try:
            payload = await self._invoke_method("readSleepSessions", args, timeout=90)
            if not isinstance(payload, dict) or type(payload["schema_version"]) is not int:
                raise ValueError
            if payload["schema_version"] != SCHEMA_VERSION:
                raise ValueError
            status = payload["status"]
            if status in ("invalid_input", "unavailable", "update_required", "error", "denied", "unsupported"):
                return RawSleepResult(status)
            timezone = payload["timezone"]
            covered_from = date.fromisoformat(payload["covered_from"])
            as_of = datetime.fromisoformat(payload["as_of"])
            if (
                status not in ("ok", "empty", "limited") or not isinstance(timezone, str) or not timezone
                or (date.fromisoformat(payload["start_date"]), date.fromisoformat(payload["end_date"]))
                != (start_date, end_date) or not start_date <= covered_from <= end_date
                or (status == "limited") != (covered_from == end_date)
                or as_of.utcoffset() != timedelta()
                or not isinstance(payload["sessions"], list)
            ):
                raise ValueError
            sessions = tuple(_decode_session(record, Metric.SLEEP) for record in payload["sessions"])
            if bool(sessions) != (status == "ok") or any(
                session.source != mode.package_name or session.end > as_of
                or session.end - session.start > MAX_SLEEP_SPAN for session in sessions
            ):
                raise ValueError
            return RawSleepResult(
                status, timezone=timezone, start_date=start_date, end_date=end_date, covered_from=covered_from,
                sessions=sessions, as_of=as_of,
            )
        except (RuntimeError, TimeoutError, ValueError, TypeError, KeyError, OverflowError):
            return RawSleepResult("error")

    async def access_snapshot(self) -> AccessSnapshot:
        return await self._access("accessSnapshot", 15)

    async def history_status(self) -> HistoryStatus:
        return (await self.access_snapshot()).history

    async def request_history_permission(self) -> HistoryStatus:
        """Open Android's older-data permission prompt after an explicit user action.

        HealthKit has no separate history grant, so iOS returns the snapshot as is.
        """
        return (await self._access("requestHistoryPermission", 180)).history

    async def _access(self, method: str, timeout: int) -> AccessSnapshot:
        try:
            response = await self._invoke_method(method, timeout=timeout)
            if response["schema_version"] != 1:
                raise ValueError
            status = response["status"]
            if status in ("unavailable", "update_required", "error"):
                return AccessSnapshot(status, status)
            history = response["history"]
            zone = response["timezone"]
            today = date.fromisoformat(response["today"])
            basic_start = date.fromisoformat(response["basic_start"])
            grants = {metric: response["metrics"][metric.value] for metric in Metric}
            if (status == "ok" and history in ("ready", "denied", "unsupported")
                    and isinstance(zone, str) and zone and today > basic_start
                    and all(grant in ("ready", "denied") for grant in grants.values())):
                return AccessSnapshot("ok", history, zone, today, basic_start, MappingProxyType(grants))
        except (RuntimeError, TimeoutError, ValueError, TypeError, KeyError):
            pass
        return AccessSnapshot("error", "error")

    async def _permissions(self, method, metrics, timeout) -> Mapping[Metric, PermissionStatus]:
        selected = normalize_metrics(metrics)
        try:
            args = {"metrics": [metric.value for metric in selected]}
            response = await self._invoke_method(method, args, timeout=timeout)
            if not isinstance(response, dict):
                raise ValueError
            states = response.get("metrics", {})
            fallback = response.get("status")
            if not isinstance(states, dict):
                raise ValueError
            allowed = ("ready", "denied", "unavailable", "update_required", "error")
            result = {metric: states.get(metric, fallback) for metric in selected}
            if all(state in allowed for state in result.values()):
                return MappingProxyType(result)
        except (RuntimeError, TimeoutError, ValueError):
            pass
        return MappingProxyType(dict.fromkeys(selected, "error"))

    async def status(self) -> StepsResult:
        return {"status": (await self.metric_status((Metric.STEPS,)))[Metric.STEPS]}

    async def request_steps(self) -> StepsResult:
        """Open the platform permission dialog when called by the user."""
        return {"status": (await self.request_permissions((Metric.STEPS,)))[Metric.STEPS]}

    async def read_daily_steps(self) -> StepsResult:
        """Read seven complete device-local days, oldest first."""
        result = await self.read(metrics=(Metric.STEPS,))
        if result.status != "ok":
            return {"status": "error" if result.status == "invalid_input" else result.status}
        steps = result.metrics[Metric.STEPS]
        response: StepsResult = {"status": steps.status}
        if steps.status in ("ok", "empty"):
            assert result.timezone is not None
            response["timezone"] = result.timezone
            response["days"] = [{"date": day.date.isoformat(), "steps": day.value} for day in steps.days]
        return response
