import os
import sqlite3
from datetime import date, datetime, timedelta
from hashlib import sha256
from pathlib import Path

import flet as ft

from warren_health_connect import HealthConnect, Metric, SourceMode
from warren_health_connect.contract import MetricResult, Session
from warren_health_connect.health_view import FixtureCoverage, create_health_view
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
# Selected rows from the supplied source-only mathematical reference.
DEMO_DAILY = {
    date(2026, 9, 16): (10801, 33240, None),
    date(2026, 10, 19): (10488, 24360, 2640),
    date(2026, 10, 21): (4976, 25920, None),
    date(2026, 10, 25): (10055, 32400, None),
    date(2026, 11, 16): (10434, 27660, 2520),
    date(2026, 11, 20): (8728, 27000, 3300),
    date(2026, 11, 25): (8922, 25380, None),
    date(2026, 11, 28): (11968, 28140, 1860),
    date(2026, 12, 3): (9874, 21300, None),
    date(2026, 12, 4): (16060, 25200, 3240),
    date(2026, 12, 5): (14936, 28380, 3300),
}
# Health Connect 1.1.0 wire enum values are used here only for verification.
DEMO_SESSIONS = (
    ("DST sleep", Metric.SLEEP, "2026-10-25T02:50+02:00", "2026-10-25T09:24+01:00", None),
    ("Oct 19 carry-in sleep", Metric.SLEEP, "2026-10-18T23:24+02:00", "2026-10-19T06:46+02:00", None),
    ("Nov 16 carry-in sleep", Metric.SLEEP, "2026-11-15T22:37+01:00", "2026-11-16T06:35+01:00", None),
    ("Nov 20 carry-in sleep", Metric.SLEEP, "2026-11-19T23:51+01:00", "2026-11-20T07:30+01:00", None),
    ("Strength training", Metric.EXERCISE, "2026-10-19T18:07+02:00", "2026-10-19T18:51+02:00", 70),
    ("Stretching", Metric.EXERCISE, "2026-11-20T16:35+01:00", "2026-11-20T17:30+01:00", 71),
    ("Running", Metric.EXERCISE, "2026-11-28T10:06+01:00", "2026-11-28T10:37+01:00", 56),
)
DEMO_SLEEP_FEATURES = {
    date(2026, 10, 19): (24360, 26520),
    date(2026, 10, 25): (32400, 27240),
    date(2026, 11, 16): (27660, 28680),
    date(2026, 11, 20): (27000, 27540),
}


def format_demo_history(view: HistoryView) -> list[str]:
    if view.start_date is None or view.end_date is None:
        return []
    package = SourceMode.DEMO_SEEDER.package_name
    by_day = {(row.date, row.metric): row for row in view.days}
    lines = [f"Window {view.start_date} through {view.end_date} (end excluded), {view.timezone}."]
    for day, expected in DEMO_DAILY.items():
        if not view.start_date <= day < view.end_date:
            continue
        values = []
        for metric, reference in zip(Metric, expected, strict=True):
            entry = by_day.get((day, metric))
            label = metric.value.capitalize()
            if entry is None or entry.status not in ("ok", "empty"):
                values.append(f"{label} {entry.status if entry is not None else 'unavailable'}")
            elif entry.status == "empty":
                values.append(f"{label} empty ({'matched' if reference is None else 'different'})")
            elif entry.sources != (package,):
                values.append(f"{label} source unverified")
            else:
                match = "matched" if entry.value == reference else "different"
                values.append(f"{label} {entry.value} ({match})")
        annotation = " (fixture observed through 19:00 only)" if day == END else ""
        lines.append(f"{day}{annotation}: {', '.join(values)}.")
    source_rows = [entry for entry in view.days if entry.status == "ok"]
    if source_rows:
        verified = sum(entry.sources == (package,) for entry in source_rows)
        lines.append(f"Source {package} verified for {verified}/{len(source_rows)} populated metric-days.")
    else:
        lines.append("No populated metric-days.")
    confirmed = sum(row.status in ("ok", "empty") for row in view.days)
    lines.append(f"{confirmed} metric-days confirmed by Health Connect.")
    if source_rows and confirmed == len(Metric) * (view.end_date - view.start_date).days:
        counts = ", ".join(f"{metric.value} {sum(row.metric == metric for row in source_rows)}" for metric in Metric)
        facts = sorted((row.date, row.metric, row.status, row.value, row.sources) for row in view.days)
        digest = sha256(repr(facts).encode()).hexdigest()[:16]
        lines.append(f"Populated {counts}. Daily result fingerprint {digest}.")
    sleep_days = {row.date: row for row in view.sleep_features}
    for day, expected in DEMO_SLEEP_FEATURES.items():
        row = sleep_days.get(day)
        if row is not None:
            values = (row.calendar_overlap_seconds, row.wake_duration_seconds)
            match = "matched" if values == expected and row.sources == (package,) else "different"
            summary = f"overlap {values[0]}s, wake-date {values[1]}s, {match}" if row.status == "ok" else row.status
            lines.append(f"{day} derived Sleep {summary}.")
    return lines


def format_history(view: HistoryView, mode: SourceMode = SourceMode.TOOLBOX) -> str:
    lines = [f"Local history {view.status}."]
    if view.access is not None:
        lines.append(f"History permission {view.access.history}.")
        lines.extend(f"{metric.value.capitalize()} {status}." for metric, status in view.access.metrics.items())
    if mode == SourceMode.DEMO_SEEDER:
        lines.extend(format_demo_history(view))
    elif view.end_date is not None:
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
    connector = HealthConnect()
    host = ft.Column(expand=True)
    screen = "menu"
    health_screen = None
    mode = SourceMode.TOOLBOX
    mode_label = ft.Text("Source mode: Health Connect Toolbox")
    output = ft.Text("Choose a permission or run the synthetic fixture check.", selectable=True)
    last_windows = None
    busy = False
    histories = {}

    def progress(done: int, total: int) -> None:
        nonlocal last_windows
        last_windows = total
        output.value = f"Refreshing local history · {done} of {total} windows"
        page.update()

    storage = os.getenv("FLET_APP_STORAGE_DATA")
    if storage and page.platform == ft.PagePlatform.ANDROID and not page.web:
        for selected in SourceMode:
            histories[selected] = LongitudinalHealth(
                connector, HistoryRepository.for_source(Path(storage), selected),
                toolbox_only=selected == SourceMode.TOOLBOX,
                source_mode=selected if selected == SourceMode.DEMO_SEEDER else None,
                on_progress=progress,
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
            first = await connector.read(START, END, source_mode=SourceMode.TOOLBOX)
            second = await connector.read(START, END, source_mode=SourceMode.TOOLBOX)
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
                boundary = await connector.read(
                    day, day + timedelta(days=1), (Metric.SLEEP,), source_mode=SourceMode.TOOLBOX,
                )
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

    async def check_demo_sessions(_):
        async def check():
            lines = []
            for label, metric, beginning, ending, exercise_type in DEMO_SESSIONS:
                start = datetime.fromisoformat(beginning)
                end = datetime.fromisoformat(ending)
                day = end.date()
                result = await connector.read(
                    day, day + timedelta(days=1), (metric,), source_mode=SourceMode.DEMO_SEEDER,
                )
                series = result.metrics.get(metric)
                if series is None or series.status != "ok":
                    lines.append(f"{label} {result.status if series is None else series.status}.")
                    continue
                expected = Session(
                    start, end, (end - start) // SECOND, SourceMode.DEMO_SEEDER.package_name, exercise_type,
                )
                lines.append(f"{label} {'matched' if series.sessions.count(expected) == 1 else 'different'}.")
            return "\n".join(lines)

        await run(check)

    def history_action(method, **kwargs):
        async def on_click(_=None):
            async def action():
                nonlocal last_windows
                last_windows = None
                view = await getattr(histories[mode], method)(**kwargs)
                if view is None:
                    return "Local cache cleared and disconnected."
                report = format_history(view, mode)
                return report if last_windows is None else f"{report}\nLast refresh planned {last_windows} windows."

            await run(action)

        return on_click

    history_buttons = []
    if histories:
        def select_source(selected: SourceMode):
            async def on_click(_):
                async def action():
                    nonlocal mode
                    if mode != selected:
                        histories[mode].on_pause()
                        mode = selected
                    mode_label.value = (
                        f"Source mode: Warren Demo Seeder ({mode.package_name})"
                        if mode == SourceMode.DEMO_SEEDER else "Source mode: Health Connect Toolbox"
                    )
                    return format_history(await histories[mode].get_history(), mode)

                await run(action)

            return on_click

        history_buttons = [
            ft.OutlinedButton("Use Toolbox source", on_click=select_source(SourceMode.TOOLBOX)),
            ft.OutlinedButton("Use demo seeder source", on_click=select_source(SourceMode.DEMO_SEEDER)),
            ft.Button("Request basic access", on_click=request_basic),
            ft.Button("Request older history", on_click=request_history),
            ft.Button("Enable local synthetic cache", on_click=history_action("initialize")),
            ft.Button("Refresh history", on_click=history_action("refresh")),
            ft.Button("Reconcile retained history", on_click=history_action("refresh", reconcile=True)),
            ft.OutlinedButton("Check cached history", on_click=history_action("get_history")),
            ft.OutlinedButton("Clear local cache and disconnect", on_click=history_action("disconnect")),
            ft.OutlinedButton("Check demo live sessions", on_click=check_demo_sessions),
            ft.OutlinedButton("Probe older Steps fixture", on_click=probe_older),
        ]

        async def lifecycle(event):
            if event.state == ft.AppLifecycleState.RESUME:
                if screen == "health" and health_screen is not None:
                    opened = health_screen
                    await opened.resume()
                    if health_screen is opened and not opened.operation_pending:
                        await histories[SourceMode.DEMO_SEEDER].on_resume()
                        if health_screen is opened:
                            await opened.resume()
                elif screen == "diagnostics" and not busy:
                    await history_action("on_resume")()
            elif event.state in (ft.AppLifecycleState.HIDE, ft.AppLifecycleState.PAUSE, ft.AppLifecycleState.DETACH):
                if screen == "health" and health_screen is not None:
                    health_screen.pause()
                    histories[SourceMode.DEMO_SEEDER].on_pause()
                elif screen == "diagnostics":
                    histories[mode].on_pause()

        page.on_app_lifecycle_state_change = lifecycle

    buttons = [
        *history_buttons,
        ft.OutlinedButton("Check access", on_click=status),
        *(ft.Button(f"Request {metric.value.capitalize()} access", on_click=request(metric)) for metric in Metric),
        ft.Button("Check synthetic fixtures", on_click=read),
        ft.OutlinedButton("Read legacy Steps", on_click=read_legacy),
    ]
    async def open_menu(_=None):
        nonlocal screen, health_screen
        if health_screen is not None:
            health_screen.dispose()
            health_screen = None
        screen = "menu"
        host.controls = [menu]
        page.update()

    async def open_health(_):
        nonlocal screen, health_screen
        screen = "health"
        if not histories:
            host.controls = [ft.TextButton("Back to menu", on_click=open_menu), ft.Text(
                "Health Data uses native Health Connect on Android. This desktop harness has no provider.",
            )]
            page.update()
            return
        health_screen = create_health_view(
            page, connector, histories[SourceMode.DEMO_SEEDER], source_mode=SourceMode.DEMO_SEEDER,
            fixture=FixtureCoverage(datetime.fromisoformat("2026-12-05T19:00+01:00")), on_back=open_menu,
        )
        host.controls = [health_screen.control]
        page.update()
        await health_screen.mount()

    async def open_diagnostics(_):
        nonlocal screen
        screen = "diagnostics"
        host.controls = [ft.Column([
            ft.TextButton("Back to menu", on_click=open_menu),
            ft.Text("Health Connect diagnostics", size=24),
            ft.Text("Older history is optional. It can fill up to 90 completed days for your granted metrics."),
            mode_label, output, *buttons,
        ], expand=True, scroll=ft.ScrollMode.AUTO)]
        page.update()
        if histories:
            await history_action("on_resume")()

    menu = ft.Column([
        ft.Text("Warren", size=30, weight=ft.FontWeight.W_800),
        ft.Button("Health Data", icon=ft.Icons.MONITOR_HEART, on_click=open_health),
        ft.OutlinedButton("Connector diagnostics", on_click=open_diagnostics),
    ], spacing=12)
    host.controls = [menu]
    page.add(host)


ft.run(main)
