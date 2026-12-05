"""Standalone Flet example for the synthetic Android Health Connect prototype."""

from collections.abc import Awaitable, Callable, Iterable, Mapping
from datetime import date
from typing import Protocol

import flet as ft

from warren_health_connect import HealthConnect, Metric
from warren_health_connect.contract import PermissionStatus, QueryResult


class AsyncHealthProvider(Protocol):
    """Proposed host boundary. The connector already implements these methods."""

    async def metric_status(
        self, metrics: Iterable[Metric | str],
    ) -> Mapping[Metric, PermissionStatus]: ...

    async def request_permissions(
        self, metrics: Iterable[Metric | str],
    ) -> Mapping[Metric, PermissionStatus]: ...

    async def read(
        self, start_date: date | None, end_date: date | None, metrics: Iterable[Metric | str],
    ) -> QueryResult: ...


METRICS = (Metric.STEPS, Metric.SLEEP, Metric.EXERCISE)


def format_health(result: QueryResult) -> str:
    if result.status != "ok":
        return f"Health Connect ({result.status.replace('_', ' ')})"

    lines = [f"{result.start_date} to {result.end_date} (end excluded) · {result.timezone}"]
    for metric, series in result.metrics.items():
        lines.append(f"{metric.value.capitalize()} ({series.status.replace('_', ' ')})")
        for day in series.days:
            value = day.value
            if value is None:
                reading = "No reading"
            elif metric == Metric.SLEEP:
                reading = f"{value / 3600:.2f} h ({value} s)"
            elif metric == Metric.EXERCISE:
                reading = f"{value / 60:.2f} min ({value} s)"
            else:
                reading = f"{value} steps"
            source = f" · {', '.join(day.sources)}" if day.sources else ""
            lines.append(f"{day.date} · {reading}{source}")
    return "\n".join(lines)


async def read_for_display(
    provider: AsyncHealthProvider, start: date | None = None, end: date | None = None,
) -> str:
    return format_health(await provider.read(start, end, METRICS))


def main(page: ft.Page) -> None:
    page.title = "Synthetic Health Connect demo"
    page.scroll = ft.ScrollMode.AUTO
    provider: AsyncHealthProvider = HealthConnect()
    output = ft.Text("Use the synthetic records from the test guide.")

    async def show(action: Callable[[], Awaitable[str]]) -> None:
        for button in buttons:
            button.disabled = True
        output.value = "Checking Health Connect…"
        page.update()
        try:
            output.value = await action()
        finally:
            for button in buttons:
                button.disabled = False
            page.update()

    def format_access(states: Mapping[Metric, PermissionStatus]) -> str:
        return "\n".join(f"{metric.value.capitalize()} ({state.replace('_', ' ')})" for metric, state in states.items())

    async def check_access(_event) -> None:
        async def status() -> str:
            return format_access(await provider.metric_status(METRICS))

        await show(status)

    async def request_access(_event) -> None:
        async def request() -> str:
            return format_access(await provider.request_permissions(METRICS))

        await show(request)

    async def read_days(_event) -> None:
        await show(lambda: read_for_display(provider))

    buttons = [
        ft.OutlinedButton("Check access", on_click=check_access),
        ft.Button("Request Steps, Sleep, and Exercise", on_click=request_access),
        ft.Button("Read seven complete days", on_click=read_days),
    ]
    page.add(*buttons, output)


if __name__ == "__main__":
    ft.run(main)
