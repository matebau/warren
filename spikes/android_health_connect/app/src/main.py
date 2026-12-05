import os
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

import flet as ft

from warren_health_connect import HealthConnect, Metric
from warren_health_connect.contract import MetricResult, Session
from warren_health_connect.longitudinal import HistoryRepository, HistoryView, LongitudinalHealth


START = date(2026, 11, 28)
END = date(2026, 12, 5)
TOOLBOX = "androidx.health.connect.client.devtool"
STEPS = (None, 111, None, 222, None, 444, None)
SLEEP = (None, None, None, None, 1800, 25200, None)
EXERCISE = (None, None, None, None, None, 1800, None)
VALUES = {Metric.STEPS: STEPS, Metric.SLEEP: SLEEP, Metric.EXERCISE: EXERCISE}
MIDNIGHT = datetime.fromisoformat("2026-12-03T00:00+01:00")
SECOND = timedelta(seconds=1)
HISTORY_FIXTURES = {10: 310, 45: 345, 80: 380}


def format_history(view: HistoryView) -> str:
    lines = [f"Local history {view.status}."]
    if view.access is not None:
        lines.append(f"History permission {view.access.history}.")
        lines.extend(f"{metric.value.capitalize()} {status}." for metric, status in view.access.metrics.items())
    if view.end_date is not None:
        for offset, expected in HISTORY_FIXTURES.items():
            day = view.end_date - timedelta(days=offset)
            row = next((entry for entry in view.days if entry.metric == Metric.STEPS and entry.date == day), None)
            if row is not None:
                status = row.status
                if status == "ok":
                    # The native demo query is source-filtered; some providers omit provenance.
                    status = "matched" if row.value == expected and row.sources in ((), (TOOLBOX,)) else "different"
                lines.append(f"{offset}-day Steps fixture {status}.")
        confirmed = sum(row.status in ("ok", "empty") for row in view.days)
        lines.append(f"{confirmed} complete metric-days confirmed.")
    return "\n".join(lines)


def same_minute(actual: datetime, expected: datetime) -> bool:
    # Toolbox displays and accepts minutes while its date state can retain sub-minute time.
    return expected <= actual < expected + timedelta(minutes=1)


def sleep_totals(session: Session) -> tuple[int, int]:
    return (MIDNIGHT - session.start) // SECOND, (session.end - MIDNIGHT) // SECOND


def fixture_checks(metric: Metric, result: MetricResult, timezone: str | None) -> dict[str, bool]:
    checks = {
        "timezone": timezone == "Europe/Budapest",
        "daily totals": tuple(day.value for day in result.days) == VALUES[metric],
    }
    # These synthetic December timestamps use Budapest standard time (+01:00).
    if metric == Metric.STEPS:
        return {**checks, "session count": not result.sessions}
    if len(result.sessions) != 1:
        return {**checks, "session count": False}
    if metric == Metric.SLEEP:
        expected = Session(
            datetime.fromisoformat("2026-12-02T23:30+01:00"),
            datetime.fromisoformat("2026-12-03T07:00+01:00"), 27000, TOOLBOX, None,
        )
    else:
        expected = Session(
            datetime.fromisoformat("2026-12-03T12:00+01:00"),
            datetime.fromisoformat("2026-12-03T12:30+01:00"), 1800, TOOLBOX, 56,
        )
    session = result.sessions[0]
    session_checks = {
        "start minute": same_minute(session.start, expected.start),
        "end minute": same_minute(session.end, expected.end),
        "elapsed": session.duration_seconds == expected.duration_seconds,
        "Toolbox source": session.source == expected.source,
        "exercise type": session.exercise_type == expected.exercise_type,
    }
    if metric == Metric.SLEEP and all(session_checks.values()):
        before, after = sleep_totals(session)
        checks["daily totals"] = tuple(day.value for day in result.days) == (*SLEEP[:4], before, after, None)
    return {**checks, **session_checks}


def main(page: ft.Page) -> None:
    page.title = "Warren Health Connect Spike"
    page.padding = 20
    page.scroll = ft.ScrollMode.AUTO
    connector = HealthConnect()
    output = ft.Text("Choose a permission or run the synthetic fixture check.", selectable=True)
    last_windows = None
    busy = False
    history = None

    def progress(done: int, total: int) -> None:
        nonlocal last_windows
        last_windows = total
        output.value = f"Refreshing local history · {done} of {total} windows"
        page.update()

    storage = os.getenv("FLET_APP_STORAGE_DATA")
    if storage and page.platform == ft.PagePlatform.ANDROID and not page.web:
        history = LongitudinalHealth(
            connector, HistoryRepository(Path(storage) / "toolbox-history-v1.sqlite3"),
            toolbox_only=True, on_progress=progress,
        )

    async def run(action):
        nonlocal busy
        if busy:
            return
        busy = True
        for button in buttons:
            button.disabled = True
        output.value = "Checking Health Connect…"
        page.update()
        try:
            output.value = await action()
        except (RuntimeError, ValueError, TimeoutError, sqlite3.Error, OSError):
            output.value = "Health Connect could not complete the request."
        finally:
            busy = False
            for button in buttons:
                button.disabled = False
            page.update()

    async def status(_):
        async def check():
            states = await connector.metric_status()
            return "\n".join(f"{metric.value.capitalize()} {state}." for metric, state in states.items())

        await run(check)

    def request(metric):
        async def on_click(_):
            async def grant():
                states = await connector.request_permissions((metric,))
                return f"{metric.value.capitalize()} {states[metric]}."

            await run(grant)

        return on_click

    async def read(_):
        async def check():
            first = await connector.read(START, END)
            second = await connector.read(START, END)
            if first.status != "ok" or second.status != "ok":
                return f"Fixture query {first.status} / {second.status}."
            lines = []
            for metric, result in first.metrics.items():
                label = metric.value.capitalize()
                if result.status == "ok":
                    checks = fixture_checks(metric, result, first.timezone)
                    different = ", ".join(check for check, matched in checks.items() if not matched)
                    result_label = f"fixture mismatch ({different})" if different else "fixture matched"
                else:
                    result_label = result.status
                stable = "stable" if result == second.metrics[metric] else "changed"
                lines.append(f"{label} {result_label}. Repeat {stable}.")
                if result_label == "fixture matched" and metric == Metric.SLEEP:
                    before, after = sleep_totals(result.sessions[0])
                    lines.append(f"Synthetic Sleep {before}s before midnight, {after}s after midnight, 27000s elapsed.")
            if first.metrics[Metric.SLEEP].status == "ok":
                day = date(2026, 12, 3)
                boundary = await connector.read(day, day + timedelta(days=1), (Metric.SLEEP,))
                whole = first.metrics[Metric.SLEEP]
                clipped = boundary.metrics.get(Metric.SLEEP)
                matched = all(fixture_checks(Metric.SLEEP, whole, first.timezone).values())
                boundary_totals = (
                    matched and clipped is not None
                    and tuple(value.value for value in clipped.days) == (sleep_totals(whole.sessions[0])[1],)
                )
                boundary_session = clipped is not None and bool(whole.sessions) and clipped.sessions == whole.sessions
                if boundary_totals and boundary_session:
                    lines.append("Sleep boundary matched.")
                else:
                    totals = "match" if boundary_totals else "differ"
                    session = "match" if boundary_session else "differ"
                    lines.append(f"Sleep boundary mismatch (totals {totals}, session {session}).")
            return "\n".join(lines)

        await run(check)

    async def read_legacy(_):
        async def check():
            result = await connector.read_daily_steps()
            values = tuple(day["steps"] for day in result.get("days", ()))
            if result["status"] == "ok":
                if values == STEPS and result["days"][0]["date"] == START.isoformat():
                    return "Legacy Steps fixture matched."
                return "Legacy Steps fixture mismatch."
            return f"Legacy Steps {result['status']}."

        await run(check)

    async def request_basic(_):
        async def grant():
            states = await connector.request_permissions(tuple(Metric))
            return "\n".join(f"{metric.value.capitalize()} {status}." for metric, status in states.items())

        await run(grant)

    async def request_history(_):
        async def grant():
            return f"History permission {await connector.request_history_permission()}."

        await run(grant)

    async def probe_older(_):
        async def probe():
            access = await connector.access_snapshot()
            if access.today is None or access.metrics.get(Metric.STEPS) != "ready":
                return "Older Steps probe unavailable."
            day = access.today - timedelta(days=45)
            result = await connector.read_aggregates(day, day + timedelta(days=1), (Metric.STEPS,), toolbox_only=True)
            steps = result.metrics.get(Metric.STEPS)
            if steps is None or steps.status != "ok":
                return f"Older Steps probe {result.status if steps is None else steps.status}."
            matches = len(steps.days) == 1 and steps.days[0].value == HISTORY_FIXTURES[45]
            return "Older Steps probe matched." if matches else "Older Steps probe differed."

        await run(probe)

    def history_action(method):
        async def on_click(_=None):
            async def action():
                view = await method()
                if view is None:
                    return "Local cache cleared and disconnected."
                report = format_history(view)
                return report if last_windows is None else f"{report}\nLast refresh planned {last_windows} windows."

            await run(action)

        return on_click

    history_buttons = []
    if history is not None:
        history_buttons = [
            ft.Button("Request basic access", on_click=request_basic),
            ft.Button("Request older history", on_click=request_history),
            ft.OutlinedButton("Probe older Steps fixture", on_click=probe_older),
            ft.Button("Enable local synthetic cache", on_click=history_action(history.initialize)),
            ft.Button("Refresh history", on_click=history_action(history.refresh)),
            ft.Button("Reconcile retained history", on_click=history_action(lambda: history.refresh(reconcile=True))),
            ft.OutlinedButton("Check cached history", on_click=history_action(history.get_history)),
            ft.OutlinedButton("Clear local cache and disconnect", on_click=history_action(history.disconnect)),
        ]

        async def lifecycle(event):
            if event.state == ft.AppLifecycleState.RESUME:
                if not busy:
                    await history_action(history.on_resume)()
            elif event.state in (ft.AppLifecycleState.HIDE, ft.AppLifecycleState.PAUSE, ft.AppLifecycleState.DETACH):
                history.on_pause()

        page.on_app_lifecycle_state_change = lifecycle

    buttons = [
        *history_buttons,
        ft.OutlinedButton("Check access", on_click=status),
        *(ft.Button(f"Request {metric.value.capitalize()} access", on_click=request(metric)) for metric in Metric),
        ft.Button("Check synthetic fixtures", on_click=read),
        ft.OutlinedButton("Read legacy Steps", on_click=read_legacy),
    ]
    page.add(
        ft.Text("Health Connect", size=24),
        ft.Text("Older history is optional. It can fill up to 90 completed days for your granted metrics."),
        output, *buttons,
    )
    if history is not None:
        page.run_task(history_action(history.on_resume))


ft.run(main)
