from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from enum import StrEnum
from types import MappingProxyType
from typing import Literal, cast


class Metric(StrEnum):
    STEPS = "steps"
    SLEEP = "sleep"
    EXERCISE = "exercise"


class SourceMode(StrEnum):
    """Which provenance a cache and its native reads are bound to.

    TOOLBOX and DEMO_SEEDER are synthetic Android Health Connect sources.
    HEALTHKIT is the iOS Apple Health store: HealthKit reads are merged across
    every app and device that shares data with Apple Health, so the iOS bridge
    reports one fixed origin, ``com.apple.health``, for every value and session.
    HEALTH_EXPORT is a user-imported Apple Health ``export.zip`` (see
    ``apple_export.py``). It has its own origin and cache file so imported values
    never mix with, or get overwritten by, live HealthKit reconciliation.
    """

    TOOLBOX = "toolbox"
    DEMO_SEEDER = "demo_seeder"
    HEALTHKIT = "healthkit"
    HEALTH_EXPORT = "health_export"

    @property
    def package_name(self) -> str:
        """The single origin every reported day and session must carry."""
        if self == SourceMode.TOOLBOX:
            return "androidx.health.connect.client.devtool"
        if self == SourceMode.HEALTHKIT:
            return "com.apple.health"
        if self == SourceMode.HEALTH_EXPORT:
            return "com.apple.health.export"
        return "com.warren.demoseeder"

    @property
    def provider_name(self) -> str:
        """User-facing name of the on-device health store behind this source."""
        if self == SourceMode.HEALTHKIT:
            return "Apple Health"
        if self == SourceMode.HEALTH_EXPORT:
            return "Apple Health export"
        return "Health Connect"

    @property
    def is_sample(self) -> bool:
        """True for the synthetic Android sources, False for real Apple Health data."""
        return self not in (SourceMode.HEALTHKIT, SourceMode.HEALTH_EXPORT)


QueryStatus = Literal["ok", "invalid_input", "unavailable", "update_required", "error"]
MetricStatus = Literal["ok", "empty", "denied", "unavailable", "update_required", "error"]
PermissionStatus = Literal["ready", "denied", "unavailable", "update_required", "error"]
HistoryStatus = Literal["ready", "denied", "unsupported", "unavailable", "update_required", "error"]
Unit = Literal["steps", "seconds"]
MAX_DAYS = 30
SCHEMA_VERSION = 1


@dataclass(frozen=True, slots=True)
class AccessSnapshot:
    status: Literal["ok", "unavailable", "update_required", "error"]
    history: HistoryStatus
    timezone: str | None = None
    today: date | None = None
    basic_start: date | None = None
    metrics: Mapping[Metric, PermissionStatus] = field(default_factory=lambda: MappingProxyType({}))


@dataclass(frozen=True, slots=True)
class DailyValue:
    date: date
    value: int | None
    sources: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Session:
    start: datetime
    end: datetime
    duration_seconds: int
    source: str
    exercise_type: int | None


@dataclass(frozen=True, slots=True)
class MetricResult:
    status: MetricStatus
    unit: Unit
    days: tuple[DailyValue, ...]
    sessions: tuple[Session, ...]


@dataclass(frozen=True, slots=True)
class QueryResult:
    status: QueryStatus
    schema_version: int
    timezone: str | None
    start_date: date | None
    end_date: date | None
    metrics: Mapping[Metric, MetricResult]


def normalize_metrics(metrics: Iterable[Metric | str]) -> tuple[Metric, ...]:
    if isinstance(metrics, (str, bytes)):
        raise ValueError("Pass an iterable of metric names")
    try:
        selected = tuple(Metric(value) for value in metrics)
    except (TypeError, ValueError):
        raise ValueError("Unsupported metric selection") from None
    if not selected or len(set(selected)) != len(selected):
        raise ValueError("Select one or more distinct metrics")
    return selected


def build_read_args(
    start_date: date | None, end_date: date | None, metrics: Iterable[Metric | str]
) -> dict:
    args = {"metrics": [metric.value for metric in normalize_metrics(metrics)]}
    if start_date is None and end_date is None:
        return args
    if type(start_date) is not date or type(end_date) is not date:
        raise ValueError("Supply both bounds as dates")
    if not 1 <= (end_date - start_date).days <= MAX_DAYS:
        raise ValueError("Date range must span one to 30 days")
    return {**args, "start_date": start_date.isoformat(), "end_date": end_date.isoformat()}


def decode_read_result(
    payload: object, metrics: Iterable[Metric | str], *, source_mode: SourceMode | None = None,
) -> QueryResult:
    selected = normalize_metrics(metrics)
    try:
        if not isinstance(payload, dict) or type(payload["schema_version"]) is not int:
            raise ValueError
        if payload["schema_version"] != SCHEMA_VERSION:
            raise ValueError
        status = payload["status"]
        if status in ("invalid_input", "unavailable", "update_required", "error"):
            return QueryResult(status, SCHEMA_VERSION, None, None, None, MappingProxyType({}))
        if status != "ok":
            raise ValueError
        timezone = payload["timezone"]
        start = date.fromisoformat(payload["start_date"])
        end = date.fromisoformat(payload["end_date"])
        if not isinstance(timezone, str) or not timezone or not 1 <= (end - start).days <= MAX_DAYS:
            raise ValueError
        rows = payload["metrics"]
        if set(rows) != set(selected):
            raise ValueError
        expected = tuple(start + timedelta(days=index) for index in range((end - start).days))
        decoded = {metric: _decode_metric(rows[metric], metric, expected) for metric in selected}
        if source_mode is not None and any(not matches_source(series, source_mode) for series in decoded.values()):
            raise ValueError
        return QueryResult("ok", SCHEMA_VERSION, timezone, start, end, MappingProxyType(decoded))
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
        raise ValueError("Invalid Health Connect response") from None


def matches_source(series: MetricResult, mode: SourceMode) -> bool:
    """Require the mode's origin and reject foreign provenance in every scoped mode.

    Only Toolbox may report a value without sources. HealthKit and the Health
    export, like the seeder, must tag each present value with exactly its origin and absent days with none.
    """
    origin = mode.package_name
    return all(
        day.sources == (origin,) or (not day.sources and (day.value is None or mode == SourceMode.TOOLBOX))
        for day in series.days
    ) and all(
        session.source == origin for session in series.sessions
    )


def _decode_metric(row: dict, metric: Metric, expected: tuple[date, ...]) -> MetricResult:
    status = row["status"]
    unit: Unit = "steps" if metric == Metric.STEPS else "seconds"
    if row["unit"] != unit:
        raise ValueError
    days = tuple(_decode_day(day) for day in row["days"])
    sessions = tuple(_decode_session(session, metric) for session in row["sessions"])
    if status in ("denied", "error", "unavailable", "update_required"):
        if days or sessions:
            raise ValueError
    elif status in ("ok", "empty"):
        if tuple(day.date for day in days) != expected:
            raise ValueError
        if any(day.value is not None and not _nonnegative_int(day.value) for day in days):
            raise ValueError
        present = bool(sessions) or any(day.value is not None for day in days)
        if present != (status == "ok"):
            raise ValueError
    else:
        raise ValueError
    return MetricResult(cast(MetricStatus, status), unit, days, sessions)


def _decode_day(row: dict) -> DailyValue:
    sources = row.get("sources", [])
    if not isinstance(sources, list) or not all(isinstance(item, str) and item for item in sources):
        raise ValueError
    if row["value"] is None and sources:
        raise ValueError
    return DailyValue(date.fromisoformat(row["date"]), row["value"], tuple(sorted(set(sources))))


def _decode_session(row: dict, metric: Metric) -> Session:
    start = datetime.fromisoformat(row["start"])
    end = datetime.fromisoformat(row["end"])
    source, duration, exercise_type = row["source"], row["duration_seconds"], row["exercise_type"]
    if start.utcoffset() is None or end.utcoffset() is None or end <= start:
        raise ValueError
    if not isinstance(source, str) or not source or not _nonnegative_int(duration):
        raise ValueError
    if duration != (end - start) // timedelta(seconds=1):
        raise ValueError
    if metric == Metric.STEPS or (metric == Metric.SLEEP and exercise_type is not None):
        raise ValueError
    if metric == Metric.EXERCISE and not _nonnegative_int(exercise_type):
        raise ValueError
    return Session(start, end, duration, source, exercise_type)


def _nonnegative_int(value: object) -> bool:
    return type(value) is int and value >= 0
