"""Pure projections of an authorized, source-bound Health Data history view."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from types import MappingProxyType
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .contract import AccessSnapshot, Metric, SourceMode, Unit
from .history_store import RETENTION_DAYS
from .longitudinal import CachedDay, CachedSleepDay, HistoryView


DAY = timedelta(days=1)
PRESETS = (7, 30, 90)
BLOCKED = ("denied", "disconnected", "error", "unavailable", "update_required")
HISTORY_STATES = ("ready", "denied", "unsupported")


@dataclass(frozen=True, slots=True)
class DateRange:
    start_date: date
    end_date: date

    def __post_init__(self):
        if (
            type(self.start_date) is not date or type(self.end_date) is not date
            or not 1 <= (self.end_date - self.start_date).days <= RETENTION_DAYS
        ):
            raise ValueError("Select one to 90 completed local dates")

    @property
    def end_inclusive(self) -> date:
        return self.end_date - DAY

    @property
    def day_count(self) -> int:
        return (self.end_date - self.start_date).days


@dataclass(frozen=True, slots=True)
class DailyPoint:
    date: date
    status: str
    value: int | None = field(repr=False)
    is_partial: bool = False
    observed_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class MetricSeries:
    metric: Metric
    unit: Unit
    access_status: str
    status: str
    points: tuple[DailyPoint, ...] = field(repr=False)
    observed_days: int
    requested_days: int
    total: int | None = field(repr=False)
    average: float | None = field(repr=False)


@dataclass(frozen=True, slots=True)
class HealthProjection:
    range: DateRange
    timezone: str | None
    status: str
    last_import: datetime | None
    series: Mapping[Metric, MetricSeries] = field(repr=False)
    observation_cutoff: datetime | None = None


def _retained(view: HistoryView) -> DateRange:
    if view.start_date is None or view.end_date is None:
        raise ValueError("Completed local dates are unavailable")
    return DateRange(view.start_date, view.end_date)


def preset_range(view: HistoryView, days: int = 7) -> DateRange:
    if type(days) is not int or days not in PRESETS:
        raise ValueError("Choose the last 7, 30, or 90 days")
    retained = _retained(view)
    start = max(retained.start_date, retained.end_date - days * DAY)
    return DateRange(start, retained.end_date)


def custom_range(view: HistoryView, start_date: date, end_inclusive: date) -> DateRange:
    retained = _retained(view)
    if (
        type(start_date) is not date or type(end_inclusive) is not date
        or not retained.start_date <= start_date <= end_inclusive < retained.end_date
    ):
        raise ValueError("Select dates within the completed local history")
    return DateRange(start_date, end_inclusive + DAY)


def project_history(
    view: HistoryView, window: DateRange, *, source_mode: SourceMode | str,
    observation_cutoff: datetime | None = None, current_access: AccessSnapshot | None = None,
) -> HealthProjection:
    """Build summaries without querying Health Connect or changing permissions.

    Supply a fresh view from the coordinator for this source. An optional newer
    access snapshot can narrow eligibility further. Steps are counts, and Sleep
    and Exercise totals are elapsed seconds. Sleep uses only wake-date duration.
    """
    retained = _retained(view)
    if not retained.start_date <= window.start_date < window.end_date <= retained.end_date:
        raise ValueError("Select dates within the completed local history")
    mode = SourceMode(source_mode)
    cutoff = _local_cutoff(observation_cutoff, view.timezone)
    cutoff_date = cutoff.date() if cutoff else None
    access = current_access if current_access is not None else view.access
    state = _view_status(view, access)
    native = {(row.metric, row.date): row for row in view.days}
    sleep = {row.date: row for row in view.sleep_features}
    all_points = {}
    metric_states = {}
    for metric in Metric:
        metric_state = _metric_access(view.access, access, metric) if state not in BLOCKED else state
        metric_states[metric] = metric_state
        points = []
        for offset in range(retained.day_count):
            day = retained.start_date + offset * DAY
            row = sleep.get(day) if metric == Metric.SLEEP else native.get((metric, day))
            points.append(_point(day, row, metric_state, mode, day == cutoff_date))
        all_points[metric] = points

    if any(point.status == "scope_error" for points in all_points.values() for point in points):
        state = "error"
        metric_states = dict.fromkeys(Metric, state)
        all_points = {
            metric: [DailyPoint(point.date, state, None, point.is_partial) for point in points]
            for metric, points in all_points.items()
        }

    imports = [
        point.observed_at for points in all_points.values() for point in points if point.observed_at is not None
    ]
    first = (window.start_date - retained.start_date).days
    last = first + window.day_count
    series = {
        metric: _series(metric, metric_states[metric], tuple(points[first:last]))
        for metric, points in all_points.items()
    }
    if state not in BLOCKED:
        grants = set(metric_states.values())
        if grants == {"denied"}:
            state = "denied"
        elif grants != {"ready"} or any(item.status == "partial" for item in series.values()):
            state = "partial"
        elif state == "ok" and any(item.status == "limited" for item in series.values()):
            state = "limited"
    return HealthProjection(window, view.timezone, state, max(imports, default=None), MappingProxyType(series), cutoff)


def _view_status(view: HistoryView, current: AccessSnapshot | None) -> str:
    if view.status == "disconnected":
        return view.status
    if current is not None and current.status != "ok":
        return current.status
    if view.status in BLOCKED:
        return view.status
    if current is None or view.access is None:
        return "error"
    if (
        view.status not in ("ok", "limited", "partial") or view.access.status != "ok"
        or current.history not in HISTORY_STATES or view.access.history not in HISTORY_STATES
        or not view.timezone or current.timezone != view.timezone or view.access.timezone != view.timezone
        or current.today != view.end_date or view.access.today != view.end_date
        or (view.access.history == "ready" and current.history != "ready")
    ):
        return "error"
    return view.status


def _metric_access(prior: AccessSnapshot | None, current: AccessSnapshot | None, metric: Metric) -> str:
    assert prior is not None and current is not None
    state = current.metrics.get(metric, "error")
    if state not in ("ready", *BLOCKED):
        return "error"
    return "pending" if state == "ready" and prior.metrics.get(metric) != "ready" else state


def _point(
    day: date, row: CachedDay | CachedSleepDay | None, access: str, mode: SourceMode, partial: bool,
) -> DailyPoint:
    if access != "ready" or row is None:
        return DailyPoint(day, access if access != "ready" else "pending", None, partial)
    observed = _aware_utc(row.observed_at)
    if row.status != "ok":
        failure = row.failure if isinstance(row, CachedSleepDay) else None
        if failure is not None:
            return DailyPoint(day, failure, None, partial)
        return DailyPoint(day, row.status, None, partial, observed)
    derived = isinstance(row, CachedSleepDay)
    value = row.wake_duration_seconds if derived else row.value
    allows_unknown = mode == SourceMode.TOOLBOX and not derived
    if value is not None and (
        type(value) is not int or value < 0
        or row.sources != (mode.package_name,) and not (allows_unknown and not row.sources)
    ):
        return DailyPoint(day, "scope_error", None, partial)
    return DailyPoint(day, "ok" if value is not None else "empty", value, partial, observed)


def _series(metric: Metric, access: str, points: tuple[DailyPoint, ...]) -> MetricSeries:
    values = [point.value for point in points if point.value is not None and not point.is_partial]
    states = {point.status for point in points}
    if access != "ready":
        state = access
    elif states <= {"empty"}:
        state = "empty"
    elif states - {"ok", "empty", "limited"}:
        state = "partial"
    else:
        state = "limited" if "limited" in states else "ok"
    total = sum(values) if values else None
    mean = total / len(values) if total is not None else None
    return MetricSeries(metric, "steps" if metric == Metric.STEPS else "seconds", access, state, points,
                        len(values), len(points), total, mean)


def _aware_utc(value: datetime | None) -> datetime | None:
    return value.astimezone(UTC) if isinstance(value, datetime) and value.utcoffset() is not None else None


def _local_cutoff(value: datetime | None, timezone: str | None) -> datetime | None:
    if value is None:
        return None
    instant = _aware_utc(value)
    if instant is None or not timezone:
        raise ValueError("Supply an aware observation cutoff and device timezone")
    try:
        return instant.astimezone(ZoneInfo(timezone))
    except (ValueError, ZoneInfoNotFoundError):
        raise ValueError("Observation cutoff timezone is unavailable") from None
