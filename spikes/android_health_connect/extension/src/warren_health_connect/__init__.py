from collections.abc import Iterable, Mapping
from datetime import date
from types import MappingProxyType
from typing import Literal, Required, TypedDict

import flet as ft

from .contract import (
    Metric, PermissionStatus, QueryResult, build_read_args, decode_read_result,
    normalize_metrics,
)


class StepDay(TypedDict):
    date: str
    steps: int | None


class StepsResult(TypedDict, total=False):
    status: Required[Literal["ready", "denied", "unavailable", "update_required", "empty", "ok", "error"]]
    timezone: str
    days: list[StepDay]


@ft.control("WarrenHealthConnect")
class HealthConnect(ft.Service):
    """Local, read-only Android Health Connect access for a Flet page."""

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
        metrics: Iterable[Metric | str] = tuple(Metric),
    ) -> QueryResult:
        """Read a complete local date window, without opening a permission prompt."""
        selected = normalize_metrics(metrics)
        args = build_read_args(start_date, end_date, selected)
        try:
            response = await self._invoke_method("read", args, timeout=90)
            return decode_read_result(response, selected)
        except (RuntimeError, TimeoutError, ValueError):
            return decode_read_result({"schema_version": 1, "status": "error"}, selected)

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
        """Open Android's permission dialog when called by the user."""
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
