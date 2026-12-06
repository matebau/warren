"""Embeddable, synthetic-only Health Data screen for a Flet host."""

import asyncio
import sqlite3
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import flet as ft

from . import HealthConnect
from .contract import AccessSnapshot, Metric, SourceMode
from .health_view_model import (
    DateRange, HealthProjection, MetricSeries, custom_range, preset_range, project_history,
)
from .longitudinal import HistoryView, LongitudinalHealth


DAY = timedelta(days=1)
LABEL = {Metric.STEPS: "Steps", Metric.SLEEP: "Sleep", Metric.EXERCISE: "Exercise"}
GAP = {
    "empty": "No reading", "limited": "Outside authorized coverage", "pending": "Waiting for import",
    "stale": "Needs refresh", "denied": "Access denied", "unavailable": "Unavailable",
    "error": "Read failed", "unsupported": "Unavailable",
}


@dataclass(frozen=True, slots=True)
class FixtureCoverage:
    observation_cutoff: datetime

    def __post_init__(self):
        if self.observation_cutoff.utcoffset() is None:
            raise ValueError("The fixture cutoff must include a timezone offset")


def create_health_view(
    page: ft.Page, connector: HealthConnect, history: LongitudinalHealth, *,
    source_mode: SourceMode | str, fixture: FixtureCoverage | None = None,
    on_back: Callable[[], Awaitable[None]] | None = None,
) -> "HealthDataView":
    """Create one screen handle. The host mounts its control and owns lifecycle."""
    return HealthDataView(page, connector, history, SourceMode(source_mode), fixture, on_back)


class HealthDataView:
    def __init__(self, page, connector, history, source_mode, fixture, on_back):
        if history.source_mode != source_mode:
            raise ValueError("Select the history coordinator for this synthetic source")
        self._page = page
        self._connector = connector
        self._history = history
        self._source = source_mode
        self._fixture = fixture
        self._on_back = on_back
        self._access: AccessSnapshot | None = None
        self._view: HistoryView | None = None
        self._active = False
        self._disposed = False
        self._busy = False
        self._generation = 0
        self._reload = False
        self._settings = False
        self._custom_open = False
        self._custom_start: date | None = None
        self._custom_end: date | None = None
        self._custom: DateRange | None = None
        self._range_error = ""
        self._notice = ""
        self._progress = ""
        self._days = 7
        self._metric: Metric | None = None
        self._selected_metrics = set(Metric)
        self.control = ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=16)
        self._render()

    async def mount(self) -> None:
        await self.resume()

    @property
    def operation_pending(self) -> bool:
        """Tell the host when a user action already owns the foreground flow."""
        return self._busy

    async def resume(self) -> None:
        """Check current authorization and project cache. The host schedules imports."""
        if self._disposed:
            return
        self._active = True
        if self._busy:
            self._reload = True
        else:
            await self._load("Checking Health Connect…")

    def pause(self) -> None:
        """Hide cached values immediately when leaving the foreground."""
        if self._disposed:
            return
        self._invalidate()
        self._render()

    def dispose(self) -> None:
        """Suppress late responses without cancelling shared coordinator work."""
        self._invalidate()
        self._disposed = True
        self.control.controls.clear()

    def _invalidate(self):
        self._active = False
        self._generation += 1
        self._reload = False
        self._view = self._access = None
        self._progress = ""
        self._notice = ""

    async def _load(self, progress: str, action: Callable[[], Awaitable[None]] | None = None):
        if not self._active or self._busy:
            return
        self._busy = True
        generation = self._generation
        self._view = self._access = None
        self._notice = ""
        self._progress = progress
        self._render()
        try:
            if action is not None:
                await action()
            if self._active and generation == self._generation:
                view = await self._history.get_history()
                access = view.access or await self._connector.access_snapshot()
                if self._active and generation == self._generation:
                    self._view, self._access = view, access
        except asyncio.CancelledError:
            if self._active and generation == self._generation:
                raise
        except (RuntimeError, ValueError, TimeoutError, sqlite3.Error, OSError):
            if self._active and generation == self._generation:
                self._notice = "Health Connect could not complete the request. Try checking access again."
        finally:
            self._busy = False
            self._progress = ""
            if self._active:
                if self._reload:
                    self._reload = False
                    await self.resume()
                elif generation == self._generation:
                    self._render()

    @property
    def _consented(self):
        return self._view is not None and self._view.status != "disconnected"

    async def _grant_basic(self, _):
        if not self._selected_metrics:
            self._notice = "Select at least one metric to request."
            self._render()
            return

        async def grant():
            await self._connector.request_permissions(tuple(metric for metric in Metric if metric in self._selected_metrics))

        await self._load("Waiting for your Android selections…", grant)

    async def _grant_history(self, _):
        async def grant():
            await self._connector.request_history_permission()

        await self._load("Waiting for older-history permission…", grant)

    async def _enable_cache(self, _):
        await self._load("Importing authorized data…", self._history.initialize)

    async def _refresh(self, _):
        await self._load("Refreshing local history…", self._history.refresh)

    async def _check(self, _):
        await self._load("Checking access…")

    async def _back(self, _):
        if self._on_back is not None:
            await self._on_back()

    def _confirm_disconnect(self, _):
        async def confirm(_):
            self._page.pop_dialog()
            await self._load("Clearing local health cache…", self._history.disconnect)

        self._page.show_dialog(ft.AlertDialog(
            modal=True, title=ft.Text("Disconnect local health history?"),
            content=ft.Text("This clears Warren’s local readings and derived Sleep values. Health Connect records and permissions stay as they are."),
            actions=[
                ft.TextButton("Cancel", on_click=lambda _: self._page.pop_dialog()),
                ft.Button("Clear local cache", on_click=confirm),
            ],
        ))

    def _toggle_settings(self, _):
        self._settings = not self._settings
        self._render()

    def _checkbox(self, metric):
        def changed(event):
            if event.control.value:
                self._selected_metrics.add(metric)
            else:
                self._selected_metrics.discard(metric)

        return ft.Checkbox(label=LABEL[metric], value=metric in self._selected_metrics, on_change=changed)

    def _button(self, label, action, *, primary=False, icon=None):
        kind = ft.Button if primary else ft.OutlinedButton
        return kind(label, on_click=action, icon=icon, disabled=self._busy)

    def _settings_panel(self):
        access = self._access
        assert access is not None
        grants = " · ".join(f"{LABEL[metric]} {'allowed' if access.metrics.get(metric) == 'ready' else 'off'}" for metric in Metric)
        older = {"ready": "Allowed", "denied": "Off", "unsupported": "Unavailable on this provider"}.get(access.history, "Unknown")
        controls = [
            ft.Text("Access and storage", size=19, weight=ft.FontWeight.W_700),
            ft.Text(grants),
            ft.Text("Basic access can reach up to 30 days before the first grant and includes future measurements once attributed to a completed local day. The conservative boundary can initially give 29 complete days; Sleep can need more lead-in."),
            ft.Row([self._checkbox(metric) for metric in Metric], wrap=True, spacing=4),
            self._button("Request basic access", self._grant_basic, primary=True),
            ft.Text(f"Older history · {older}", weight=ft.FontWeight.W_600),
            ft.Text("Optional permission for older provider records. Warren retains at most 90 completed local dates."),
        ]
        if access.history == "denied":
            controls.append(self._button("Enable older history", self._grant_history))
        controls.append(ft.Text(
            "Local cache enabled" if self._consented else "Local cache is off. Enable it to save daily totals and derived Sleep features in this app."
        ))
        if self._consented:
            controls.append(self._button("Disconnect local cache", self._confirm_disconnect))
        elif "ready" in access.metrics.values():
            controls.append(self._button("Enable local synthetic cache", self._enable_cache, primary=True))
        controls.append(ft.Text("If Android does not show a prompt, review Warren under Health Connect app permissions in Settings.",
                                size=12, color=ft.Colors.ON_SURFACE_VARIANT))
        return _panel(controls)

    def _chip(self, label, selected, action):
        return ft.Chip(label=ft.Text(label), selected=selected, on_select=action, disabled=self._busy)

    def _select_metric(self, metric):
        async def select(_):
            self._metric = metric
            await self._load("Checking access for this metric…")

        return select

    def _select_days(self, days):
        async def select(_):
            self._days, self._custom, self._custom_open = days, None, False
            self._range_error = ""
            await self._load("Checking access for this date range…")

        return select

    def _show_custom(self, _):
        if self._view is None or self._view.start_date is None or self._view.end_date is None:
            return
        chosen = self._custom or preset_range(self._view, self._days)
        self._custom_start, self._custom_end = chosen.start_date, chosen.end_date - DAY
        self._custom_open = True
        self._range_error = ""
        self._render()

    def _date_picker(self, first: bool):
        def show(_):
            view = self._view
            if view is None or view.start_date is None or view.end_date is None or view.timezone is None:
                return
            generation = self._generation
            zone = ZoneInfo(view.timezone)

            def changed(event):
                if not self._active or self._generation != generation:
                    return
                chosen = event.control.value
                if isinstance(chosen, datetime):
                    if chosen.utcoffset() is not None:
                        chosen = chosen.astimezone(zone)
                    chosen = chosen.date()
                if first:
                    self._custom_start = chosen
                else:
                    self._custom_end = chosen
                self._range_error = ""
                self._render()

            self._page.show_dialog(ft.DatePicker(
                modal=True, first_date=view.start_date, last_date=view.end_date - DAY,
                current_date=view.end_date - DAY,
                value=self._custom_start if first else self._custom_end, on_change=changed,
                help_text="Choose the first date" if first else "Choose the last date",
            ))

        return show

    async def _apply_custom(self, _):
        if self._view is None:
            return
        try:
            self._custom = custom_range(self._view, self._custom_start, self._custom_end)
        except ValueError:
            self._range_error = "Choose dates in order within the retained window."
            self._render()
            return
        self._custom_open = False
        self._range_error = ""
        await self._load("Checking access for this date range…")

    def _custom_controls(self):
        return _panel([
            ft.Text("Custom range · both dates included", weight=ft.FontWeight.W_600),
            ft.Row([
                self._button(f"From {self._custom_start}", self._date_picker(True)),
                self._button(f"Through {self._custom_end}", self._date_picker(False)),
            ], wrap=True, spacing=8),
            self._button("Apply range", self._apply_custom, primary=True),
            *([ft.Text(self._range_error, color=ft.Colors.ERROR)] if self._range_error else []),
        ])

    def _dashboard(self, view: HistoryView):
        controls = [
            ft.Row([self._chip("Overview", self._metric is None, self._select_metric(None)),
                    *(self._chip(LABEL[m], self._metric == m, self._select_metric(m)) for m in Metric)],
                   wrap=True, spacing=6, run_spacing=4),
            ft.Row([*(self._chip(f"Last {n} days", self._days == n and self._custom is None, self._select_days(n))
                      for n in (7, 30, 90)), self._button("Custom range", self._show_custom)],
                   wrap=True, spacing=6, run_spacing=4),
        ]
        if self._custom_open:
            controls.append(self._custom_controls())
        try:
            window = self._custom or preset_range(view, self._days)
            projection = project_history(
                view, window, source_mode=self._source,
                observation_cutoff=self._fixture.observation_cutoff if self._fixture else None,
                current_access=self._access,
            )
        except ValueError:
            controls.append(ft.Text("Choose a date range within the completed dates retained on this device."))
            return controls
        controls.extend(self._report(projection))
        return controls

    def _report(self, projection: HealthProjection):
        start, end = projection.range.start_date, projection.range.end_date - DAY
        stamp = projection.last_import
        imported = (f"Last successful import {stamp.astimezone(ZoneInfo(projection.timezone)):%b %d, %H:%M}"
                    if stamp and projection.timezone else "No successful import")
        dates = ft.Text(f"{start:%b %d, %Y} – {end:%b %d, %Y} · {imported}", size=13,
                        color=ft.Colors.ON_SURFACE_VARIANT)
        if self._metric is not None:
            return [dates, _metric_panel(projection.series[self._metric], compact=False)]
        return [dates, ft.ResponsiveRow([
            _metric_panel(projection.series[metric], compact=True) for metric in Metric
        ], spacing=12, run_spacing=12)]

    def _render(self):
        access, view = self._access, self._view
        source = "Warren Demo Seeder" if self._source == SourceMode.DEMO_SEEDER else "Health Connect Toolbox"
        heading = [
            *([ft.IconButton(ft.Icons.ARROW_BACK, tooltip="Back", on_click=self._back)] if self._on_back else []),
            ft.Text("Health Data", size=30, weight=ft.FontWeight.W_800),
        ]
        controls = [ft.Row(heading, spacing=4), ft.Text(f"Synthetic data · {source}", size=13)]
        if self._fixture is not None:
            cutoff = self._fixture.observation_cutoff
            controls.append(ft.Text(f"Fixture observed through {cutoff:%b %d, %Y at %H:%M %Z}. That date is partial.",
                                    size=12, color=ft.Colors.ON_SURFACE_VARIANT))
        if self._progress:
            controls.extend([ft.ProgressBar(), ft.Text(self._progress)])
        elif self._notice:
            controls.append(ft.Text(self._notice, color=ft.Colors.ERROR))
            controls.append(self._button("Check access", self._check))
        elif access is not None and access.status != "ok":
            messages = {
                "unavailable": "Health Connect is unavailable on this device or profile.",
                "update_required": "Install or update Health Connect, then check access again.",
                "error": "Health Connect access could not be verified.",
            }
            controls.extend([ft.Text(messages.get(access.status, "Health Connect is unavailable.")),
                             self._button("Check access", self._check)])
            if self._consented:
                controls.append(self._button("Disconnect local cache", self._confirm_disconnect))
        elif access is not None:
            granted = sum(access.metrics.get(metric) == "ready" for metric in Metric)
            state = (f"Connected · {granted} of 3 metrics allowed" if granted else "Permission needed")
            controls.append(ft.Text(state, size=14, weight=ft.FontWeight.W_700))
            controls.append(ft.Row([
                self._button("Refresh", self._refresh, icon=ft.Icons.REFRESH) if self._consented and granted
                else self._button("Check access", self._check),
                self._button("Access and storage", self._toggle_settings),
            ], wrap=True, spacing=8))
            if self._settings or not self._consented or not granted:
                controls.append(self._settings_panel())
            elif access.history != "ready" or granted < len(Metric):
                controls.append(ft.Text("Coverage reflects your current permissions. Review Access and storage to see available options.",
                                        size=12, color=ft.Colors.ON_SURFACE_VARIANT))
            if view is not None and view.start_date is not None and view.end_date is not None:
                controls.extend(self._dashboard(view))
        self.control.controls = controls
        try:
            page = self.control.page
        except RuntimeError:
            return
        if page is self._page:
            self.control.update()


def _panel(controls, *, col=None):
    return ft.Container(
        ft.Column(controls, spacing=10), padding=16, border_radius=18, col=col,
        bgcolor=ft.Colors.SURFACE_CONTAINER_LOW, border=ft.Border.all(1, ft.Colors.OUTLINE_VARIANT),
    )


def _value(metric, value):
    if metric == Metric.STEPS:
        return f"{value:,.0f}", "steps"
    if metric == Metric.EXERCISE:
        if 0 < value < 6:
            return "<0.1", "min"
        return f"{value / 60:,.1f}", "min"
    if 0 < value < 60:
        return "<1m", "elapsed"
    hours, seconds = divmod(round(value), 3600)
    return f"{hours}h {seconds // 60:02}m", "elapsed"


def _metric_panel(series: MetricSeries, *, compact: bool):
    metric = series.metric
    title = "Sleep sessions ending that day" if metric == Metric.SLEEP else LABEL[metric]
    controls = [ft.Text(title, size=19, weight=ft.FontWeight.W_700)]
    if metric == Metric.SLEEP:
        controls.append(ft.Text("Elapsed duration, including naps and time awake within a recorded session.", size=12))
    if series.access_status != "ready":
        controls.append(ft.Text(GAP.get(series.access_status, "No authorized readings"), size=13))
    else:
        if series.average is not None:
            avg, unit = _value(metric, series.average)
            controls.append(ft.Text(f"{avg} {unit} average", size=22, weight=ft.FontWeight.W_700))
        controls.append(ft.Text(f"{series.observed_days} observed / {series.requested_days} dates · summaries use full observed days",
                                size=12, color=ft.Colors.ON_SURFACE_VARIANT))
        if not compact and series.total is not None and metric != Metric.SLEEP:
            total, unit = _value(metric, series.total)
            controls.append(ft.Text(f"{total} {unit} total over observed days", size=13))
        if any(point.value is not None for point in series.points):
            controls.append(_bars(series, compact))
            if any(point.value is None for point in series.points):
                controls.append(ft.Text("— No reading or outside available coverage", size=12))
        else:
            issues = dict.fromkeys(GAP.get(point.status, "No reading") for point in series.points)
            controls.append(ft.Text(" · ".join(issues) or "No readings in this range", size=13))
        if any(point.is_partial for point in series.points):
            controls.append(ft.Text("* Partial fixture date · excluded from summaries", size=12))
    return _panel(controls, col={"xs": 12, "md": 4} if compact else None)


def _bars(series, compact):
    scale = max((point.value or 0 for point in series.points), default=0) or 1
    height, width = (54, 29) if compact else (118, 44 if len(series.points) <= 7 else 54)
    columns = []
    for index, point in enumerate(series.points):
        number, unit = _value(series.metric, point.value) if point.value is not None else ("—", "")
        desc = (f"{number} {unit}" if point.value is not None else GAP.get(point.status, "No reading"))
        detail = f"{point.date:%b %d, %Y} · {desc}" + (" · partial fixture date" if point.is_partial else "")
        visual = ft.Text("—", size=12, color=ft.Colors.ON_SURFACE_VARIANT)
        if point.value is not None:
            visual = ft.Container(
                width=12 if compact else 24, height=max(2, height * point.value / scale),
                bgcolor=ft.Colors.SECONDARY if point.is_partial else ft.Colors.PRIMARY, border_radius=4,
            )
        marker = "*" if point.is_partial else ""
        ticks = len(series.points) <= 7 or index in (0, len(series.points) - 1) or index % 7 == 0
        tick = f"{point.date:%m/%d}" if ticks else ""
        columns.append(ft.Semantics(
            label=detail, content=ft.Container(
                width=width, tooltip=detail,
                content=ft.Column([
                    ft.Container(visual, height=height, alignment=ft.Alignment.BOTTOM_CENTER),
                    *([] if compact else [ft.Text(number + marker, size=11)]),
                    ft.Text(tick + (marker if compact else ""), size=10, height=14),
                ], spacing=4, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            ),
        ))
    return ft.Row(columns, scroll=ft.ScrollMode.AUTO, spacing=3)
