from typing import Literal, Required, TypedDict

import flet as ft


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

    async def status(self) -> StepsResult:
        return await self._invoke_method("status")

    async def request_steps(self) -> StepsResult:
        """Open Android's permission dialog when called by the user."""
        return await self._invoke_method("requestSteps", timeout=180)

    async def read_daily_steps(self) -> StepsResult:
        """Read seven complete device-local days, oldest first."""
        return await self._invoke_method("readDailySteps", timeout=30)
