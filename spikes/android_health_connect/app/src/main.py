from datetime import date, datetime, timedelta

import flet as ft

from warren_health_connect import HealthConnect, Metric
from warren_health_connect.contract import MetricResult, Session


START = date(2026, 11, 28)
END = date(2026, 12, 5)
TOOLBOX = "androidx.health.connect.client.devtool"
STEPS = (None, 111, None, 222, None, 444, None)
SLEEP = (None, None, None, None, 1800, 25200, None)
EXERCISE = (None, None, None, None, None, 1800, None)
VALUES = {Metric.STEPS: STEPS, Metric.SLEEP: SLEEP, Metric.EXERCISE: EXERCISE}
MIDNIGHT = datetime.fromisoformat("2026-12-03T00:00+01:00")
SECOND = timedelta(seconds=1)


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

    async def run(action):
        for button in buttons:
            button.disabled = True
        output.value = "Checking Health Connect…"
        page.update()
        try:
            output.value = await action()
        except (RuntimeError, ValueError, TimeoutError):
            output.value = "Health Connect could not complete the request."
        finally:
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

    buttons = [
        ft.OutlinedButton("Check access", on_click=status),
        *(ft.Button(f"Request {metric.value.capitalize()} access", on_click=request(metric)) for metric in Metric),
        ft.Button("Check synthetic fixtures", on_click=read),
        ft.OutlinedButton("Read legacy Steps", on_click=read_legacy),
    ]
    page.add(ft.Text("Health Connect", size=24), *buttons, output)


ft.run(main)
