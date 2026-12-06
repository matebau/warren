"""Embeddable Health Data screen for a Flet host: synthetic Android sources or Apple Health."""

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
    "empty": "No reading", "limited": "Outside available history", "pending": "Waiting for import",
    "stale": "Needs refresh", "denied": "Access denied", "unavailable": "Unavailable",
    "error": "Read failed", "unsupported": "Unavailable",
}


HEALTH_APP_URL = "x-apple-health://"


@dataclass(frozen=True, slots=True)
class HealthPalette:
    """Use Material colors standalone or the host app's theme when embedded."""

    surface: str = ft.Colors.SURFACE_CONTAINER_LOW
    text: str = ft.Colors.ON_SURFACE
    muted: str = ft.Colors.ON_SURFACE_VARIANT
    border: str = ft.Colors.OUTLINE_VARIANT
    accent: str = ft.Colors.PRIMARY
    on_accent: str = ft.Colors.ON_PRIMARY
    error: str = ft.Colors.ERROR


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
    embedded: bool = False, get_palette: Callable[[], HealthPalette] | None = None,
) -> "HealthDataView":
    """Create one screen handle. The host mounts its control and owns lifecycle."""
    return HealthDataView(page, connector, history, SourceMode(source_mode), fixture, on_back, embedded, get_palette)


class HealthDataView:
    def __init__(self, page, connector, history, source_mode, fixture, on_back, embedded=False, get_palette=None):
        if history.source_mode != source_mode:
            raise ValueError("Select the history coordinator for this synthetic source")
        self._page = page
        self._connector = connector
        self._history = history
        self._source = source_mode
        self._fixture = fixture
        self._on_back = on_back
        self._embedded = embedded
        self._get_palette = get_palette or HealthPalette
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
        self.control = ft.Column(
            expand=True, scroll=ft.ScrollMode.AUTO, spacing=12,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        )
        self._render()

    def apply_theme(self) -> None:
        """Redraw the controls with the host's current colors."""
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
            await self._load(f"Checking {self._source.provider_name}…")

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
                self._notice = f"{self._source.provider_name} could not complete the request. Try checking access again."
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

        device = "Apple Health" if self._source == SourceMode.HEALTHKIT else "Android"
        await self._load(f"Waiting for your {device} selections…", grant)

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

    async def _open_health_app(self, _):
        """Open Apple's Health app, where iOS keeps per-app read access."""
        try:
            await ft.UrlLauncher().launch_url(HEALTH_APP_URL)
        except (RuntimeError, TimeoutError):
            self._notice = "Open the Health app to review Warren’s access."
            self._render()

    async def _back(self, _):
        if self._on_back is not None:
            await self._on_back()

    def _confirm_disconnect(self, _):
        async def confirm(_):
            self._page.pop_dialog()
            await self._load("Clearing local health history…", self._history.disconnect)

        self._page.show_dialog(ft.AlertDialog(
            modal=True, title=ft.Text("Clear local health history?"),
            content=ft.Text(
                "This clears Warren’s local readings and derived Sleep values. "
                f"{self._source.provider_name} records and permissions stay as they are."
            ),
            actions=[
                ft.TextButton("Cancel", on_click=lambda _: self._page.pop_dialog()),
                ft.Button("Clear local history", on_click=confirm),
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

    def _button(self, label, action, *, primary=False):
        pal = self._palette
        return (ft.FilledButton if primary else ft.TextButton)(
            label, on_click=action, disabled=self._busy,
            style=ft.ButtonStyle(
                bgcolor=pal.accent if primary else None,
                color=pal.on_accent if primary else pal.accent,
                shape=ft.RoundedRectangleBorder(radius=10),
            ),
        )

    def _settings_panel(self):
        access = self._access
        assert access is not None
        if self._source == SourceMode.HEALTH_EXPORT:
            return self._export_panel()
        apple = self._source == SourceMode.HEALTHKIT
        # HealthKit hides read decisions: "ready" only means the prompt was answered.
        on, off = ("requested", "not requested") if apple else ("allowed", "off")
        grants = " · ".join(f"{LABEL[metric]} {on if access.metrics.get(metric) == 'ready' else off}" for metric in Metric)
        older = {"ready": "Included" if apple else "Allowed", "denied": "Off",
                 "unsupported": "Unavailable on this provider"}.get(access.history, "Unknown")
        pal = self._palette
        controls = [
            ft.Text(self._source.provider_name, size=18, weight=ft.FontWeight.W_700, color=pal.text),
            ft.Text(grants, size=13, color=pal.muted),
            *([ft.Text(
                "Apple Health doesn’t tell apps which data you allowed. Missing data shows as no reading. "
                "Change access in the Health app under Profile › Apps › Warren.",
                size=13, color=pal.muted,
            )] if apple else []),
            ft.Row([self._checkbox(metric) for metric in Metric], wrap=True, spacing=4),
            self._button("Request access", self._grant_basic, primary=True),
            ft.Text(f"Older history · {older}", weight=ft.FontWeight.W_600, color=pal.text),
        ]
        if access.history == "denied":
            controls.append(self._button("Allow older history", self._grant_history))
        controls.append(ft.Text(
            "History is saved on this device" if self._consented else "Save daily totals on this device to see your trends.",
            size=13, color=pal.muted,
        ))
        if self._consented:
            controls.append(self._button("Clear local history", self._confirm_disconnect))
        elif "ready" in access.metrics.values():
            controls.append(self._button("Start saving history", self._enable_cache, primary=True))
        controls.append(self._button("Check access", self._check))
        if apple:
            controls.append(self._button("Open Health app", self._open_health_app))
        return _panel(controls, pal)

    def _export_panel(self):
        """An imported file has no permissions to manage: explain where the data came from."""
        pal = self._palette
        controls = [
            ft.Text(self._source.provider_name, size=18, weight=ft.FontWeight.W_700, color=pal.text),
            ft.Text("Imported from an Apple Health export file on this device. "
                    "Import a newer export to update it.", size=13, color=pal.muted),
        ]
        if self._consented:
            controls.append(self._button("Clear local history", self._confirm_disconnect))
        else:
            controls.append(self._button("Start saving history", self._enable_cache, primary=True))
        return _panel(controls, pal)

    def _report_details(self):
        source = {
            SourceMode.DEMO_SEEDER: "Sample source: Warren Demo Seeder",
            SourceMode.TOOLBOX: "Sample source: Health Connect Toolbox",
            SourceMode.HEALTHKIT: "Source: Apple Health, combining the apps and devices that share with it",
            SourceMode.HEALTH_EXPORT: "Source: an Apple Health export file, processed on this device",
        }[self._source]
        pal = self._palette
        controls = [
            ft.Text("About this data", size=16, weight=ft.FontWeight.W_700, color=pal.text),
            ft.Text(source, size=13, color=pal.muted),
        ]
        if self._fixture is not None:
            cutoff = self._fixture.observation_cutoff
            recorded = "Export" if self._source == SourceMode.HEALTH_EXPORT else "Sample"
            controls.append(ft.Text(f"{recorded} recorded through {cutoff:%d %b %Y at %H:%M %Z}.",
                                    size=13, color=pal.muted))
        if self._view is not None and self._view.start_date is not None and self._view.end_date is not None:
            try:
                projection = self._project(self._view)
            except ValueError:
                projection = None
            if projection and projection.last_import and projection.timezone:
                stamp = projection.last_import.astimezone(ZoneInfo(projection.timezone))
                controls.append(ft.Text(f"Last synced {stamp:%d %b, %H:%M}", size=13, color=pal.muted))
        controls.append(ft.Text(
            "A gap means no reading was available. A zero is a recorded value. "
            "Partial days are shown in the chart and excluded from averages. "
            "Sleep is grouped by the day a session ends, including naps and time awake within a session.",
            size=13, color=pal.muted,
        ))
        return _panel(controls, pal)

    def _menu(self, label, items, *, tooltip):
        pal = self._palette
        return ft.PopupMenuButton(
            content=ft.Container(
                content=ft.Row([
                    ft.Text(label, size=13, weight=ft.FontWeight.W_600, color=pal.text),
                    ft.Icon(ft.Icons.KEYBOARD_ARROW_DOWN, size=16, color=pal.muted),
                ], spacing=4, tight=True, vertical_alignment=ft.CrossAxisAlignment.CENTER),
                padding=ft.Padding.symmetric(horizontal=10, vertical=10),
                bgcolor=pal.surface, border=ft.Border.all(1, pal.border), border_radius=10,
            ),
            items=items, tooltip=tooltip, padding=0, border_radius=10,
            menu_position=ft.PopupMenuPosition.UNDER, disabled=self._busy,
        )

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
        pal = self._palette
        return _panel([
            ft.Text("Custom range", weight=ft.FontWeight.W_600, color=pal.text),
            ft.Row([
                self._button(f"From {self._custom_start:%d %b}", self._date_picker(True)),
                self._button(f"To {self._custom_end:%d %b}", self._date_picker(False)),
            ], wrap=True, spacing=8),
            self._button("Apply range", self._apply_custom, primary=True),
            *([ft.Text(self._range_error, color=pal.error)] if self._range_error else []),
        ], pal)

    def _project(self, view: HistoryView) -> HealthProjection:
        return project_history(
            view, self._custom or preset_range(view, self._days), source_mode=self._source,
            observation_cutoff=self._fixture.observation_cutoff if self._fixture else None,
            current_access=self._access,
        )

    def _dashboard(self, view: HistoryView):
        labels = {None: "Overview", **LABEL}
        range_label = (
            f"{self._custom.start_date:%d %b} – {self._custom.end_inclusive:%d %b}"
            if self._custom else f"Last {self._days} days"
        )
        controls = [ft.Row([
            self._menu(labels[self._metric], [
                ft.PopupMenuItem(content=label, checked=self._metric == metric, on_click=self._select_metric(metric))
                for metric, label in labels.items()
            ], tooltip="Choose health metric"),
            self._menu(range_label, [
                *(ft.PopupMenuItem(content=f"Last {n} days", checked=self._custom is None and self._days == n,
                                   on_click=self._select_days(n)) for n in (7, 30, 90)),
                ft.PopupMenuItem(content="Custom range", checked=self._custom is not None, on_click=self._show_custom),
            ], tooltip="Choose date range"),
        ], wrap=True, spacing=8, run_spacing=6)]
        if self._custom_open:
            controls.append(self._custom_controls())
        try:
            projection = self._project(view)
        except ValueError:
            controls.append(ft.Text("Choose dates within the available history.", color=self._palette.muted))
            return controls
        controls.extend(self._report(projection))
        return controls

    def _report(self, projection: HealthProjection):
        if self._metric is not None:
            return [_metric_panel(projection.series[self._metric], self._palette, compact=False)]
        return [_metric_panel(projection.series[metric], self._palette, compact=True) for metric in Metric]

    def _render(self):
        pal = self._palette = self._get_palette()
        access, view = self._access, self._view
        controls = []
        if not self._embedded:
            heading = [
                *([ft.IconButton(ft.Icons.ARROW_BACK, tooltip="Back", on_click=self._back)] if self._on_back else []),
                ft.Text("Health", size=22, weight=ft.FontWeight.W_700, color=pal.text),
            ]
            controls.append(ft.Row(heading, spacing=4))
        available = access is not None and access.status == "ok"
        granted = available and "ready" in access.metrics.values()
        can_refresh = granted and self._consented
        report_ready = can_refresh and view.start_date is not None and view.end_date is not None
        top_label = "Sample data" if self._source.is_sample else "Health data"
        top = [ft.Text(top_label, size=13, weight=ft.FontWeight.W_600, color=pal.muted, expand=True)]
        if can_refresh:
            top.append(
                ft.IconButton(ft.Icons.REFRESH, tooltip="Refresh health data", on_click=self._refresh, icon_color=pal.muted)
            )
        if report_ready:
            top.append(self._button("Back to report" if self._settings else "Access and storage", self._toggle_settings))
        controls.append(ft.Row(top, spacing=4, vertical_alignment=ft.CrossAxisAlignment.CENTER))
        if self._progress:
            controls.extend([ft.ProgressBar(color=pal.accent), ft.Text(self._progress, color=pal.muted)])
        elif self._notice:
            controls.append(ft.Text(self._notice, color=pal.error))
            controls.append(self._button("Check access", self._check))
        elif access is not None and access.status != "ok":
            provider = self._source.provider_name
            messages = {
                "unavailable": "Apple Health is not available on this device." if self._source == SourceMode.HEALTHKIT
                else "Health Connect is unavailable on this device or profile.",
                "update_required": f"Install or update {provider}, then check access again.",
                "error": f"{provider} access could not be verified.",
            }
            controls.extend([ft.Text(messages.get(access.status, f"{provider} is unavailable."), color=pal.text),
                             self._button("Check access", self._check)])
            if self._consented:
                controls.append(self._button("Clear local history", self._confirm_disconnect))
        elif available:
            if report_ready and not self._settings:
                controls.extend(self._dashboard(view))
            else:
                controls.extend([self._settings_panel(), self._report_details()])
        self.control.controls = controls
        try:
            page = self.control.page
        except RuntimeError:
            return
        if page is self._page:
            self.control.update()


def _panel(controls, palette):
    return ft.Container(
        ft.Column(controls, spacing=8, horizontal_alignment=ft.CrossAxisAlignment.STRETCH),
        padding=14, border_radius=12, bgcolor=palette.surface, border=ft.Border.all(1, palette.border),
    )


def _value(metric, value):
    if metric == Metric.STEPS:
        return f"{value:,.0f}", "steps"
    if metric == Metric.EXERCISE:
        if 0 < value < 6:
            return "<0.1", "min"
        return f"{value / 60:,.1f}".removesuffix(".0"), "min"
    if 0 < value < 60:
        return "<1 min", ""
    hours, seconds = divmod(round(value), 3600)
    return f"{hours}h {seconds // 60:02}m", ""


def _measurement(metric, value):
    number, unit = _value(metric, value)
    return f"{number} {unit}".strip()


def _metric_panel(series: MetricSeries, palette: HealthPalette, *, compact: bool):
    metric = series.metric
    controls = [ft.Text(LABEL[metric], size=15, weight=ft.FontWeight.W_700, color=palette.text)]
    if series.access_status != "ready":
        controls.append(ft.Text(GAP.get(series.access_status, "No readings available"), size=13, color=palette.muted))
    else:
        coverage = f"{series.observed_days} of {series.requested_days} days recorded"
        if series.average is not None:
            value = _measurement(metric, series.average)
            caption = f"Daily average · {coverage}" if series.observed_days > 1 else coverage
            controls.extend([
                ft.Text(value, size=24, weight=ft.FontWeight.W_700, color=palette.text),
                ft.Text(caption, size=12, color=palette.muted),
            ])
        else:
            controls.append(ft.Text("No complete readings", size=13, color=palette.muted))
        if not compact and series.total is not None and metric != Metric.SLEEP and series.observed_days > 1:
            controls.append(ft.Text(f"{_measurement(metric, series.total)} total", size=13, color=palette.muted))
        if any(point.value is not None for point in series.points):
            controls.append(_bars(series, palette, compact))
            if any(point.is_partial and point.value is not None for point in series.points):
                controls.append(ft.Text("* Partial day", size=12, color=palette.muted))
    return _panel(controls, palette)


def _bars(series, palette, compact):
    scale = max((point.value or 0 for point in series.points), default=0) or 1
    height, width = (46, 30) if compact else (100, 54)
    fits = len(series.points) <= 7
    columns = []
    for index, point in enumerate(series.points):
        number = _value(series.metric, point.value)[0] if point.value is not None else "—"
        desc = _measurement(series.metric, point.value) if point.value is not None else GAP.get(point.status, "No reading")
        detail = f"{point.date:%d %b %Y} · {desc}" + (" · partial day" if point.is_partial else "")
        visual = ft.Text("—", size=12, color=palette.muted)
        if point.value is not None:
            visual = ft.Container(
                width=14 if compact else 20, height=max(2, height * point.value / scale),
                bgcolor=palette.muted if point.is_partial else palette.accent, border_radius=3,
            )
        marker = "*" if point.is_partial else ""
        ticks = fits or index in (0, len(series.points) - 1) or index % 7 == 0
        tick = f"{point.date:%d %b}" if ticks else ""
        columns.append(ft.Container(
            width=None if fits else width, expand=True if fits else None, tooltip=detail,
            content=ft.Semantics(
                label=detail, content=ft.Column([
                    ft.Container(visual, height=height, alignment=ft.Alignment.BOTTOM_CENTER),
                    *([] if compact else [ft.Text(number + marker, size=11, max_lines=1)]),
                    ft.Text(tick + (marker if compact else ""), size=10, height=14, max_lines=1,
                            color=palette.muted),
                ], spacing=4, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            ),
        ))
    return ft.Row(columns, scroll=None if fits else ft.ScrollMode.AUTO, spacing=3)
