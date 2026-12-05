"""Foreground coordinator for a permission-aware, rolling daily history."""

import asyncio
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Literal, Protocol

from .contract import AccessSnapshot, MAX_DAYS, Metric, MetricResult, QueryResult, SourceMode, matches_source
from .history_store import RETENTION_DAYS, HistoryRepository, StoredDay, StoredSleepDay
from .sleep_features import MAX_SLEEP_SPAN, SleepFeatureDay, derive_sleep_features


DAY = timedelta(days=1)
RECONCILE = timedelta(days=7)
DayState = Literal["ok", "empty", "pending", "limited", "stale"]
ViewState = Literal["ok", "limited", "partial", "denied", "disconnected", "unavailable", "update_required", "error"]


class HistoryProvider(Protocol):
    async def access_snapshot(self) -> AccessSnapshot: ...

    async def read_aggregates(
        self, start_date: date, end_date: date, metrics: Iterable[Metric | str], *, toolbox_only: bool = False,
        source_mode: SourceMode | str | None = None,
    ) -> QueryResult: ...


@dataclass(frozen=True, slots=True)
class CachedDay:
    metric: Metric
    date: date
    status: DayState
    value: int | None
    unit: str
    sources: tuple[str, ...]
    observed_at: datetime | None


@dataclass(frozen=True, slots=True)
class CachedSleepDay:
    date: date
    status: DayState
    calendar_overlap_seconds: int | None
    wake_duration_seconds: int | None
    sources: tuple[str, ...]
    observed_at: datetime | None
    failure: Literal["denied", "unavailable", "update_required", "unsupported", "error"] | None = None


@dataclass(frozen=True, slots=True)
class HistoryView:
    status: ViewState
    access: AccessSnapshot | None = None
    timezone: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    days: tuple[CachedDay, ...] = field(default=(), repr=False)
    sleep_features: tuple[CachedSleepDay, ...] = field(default=(), repr=False)


def _dates(start: date, end: date) -> Iterator[date]:
    for offset in range((end - start).days):
        yield start + offset * DAY


def _expired(row: StoredDay, now: datetime) -> bool:
    return row.stale or not timedelta(0) <= now - row.observed_at < RECONCILE


def _windows(
    access: AccessSnapshot, floors: dict[Metric, date], rows: dict[tuple[Metric, date], StoredDay], now: datetime,
    reconcile: bool, derived_sleep: bool, sleep_rows: dict[date, StoredSleepDay],
) -> Iterator[tuple[date, date, tuple[Metric, ...], bool]]:
    assert access.today is not None
    recent = access.today - RECONCILE
    start = access.today - RETENTION_DAYS * DAY
    # Include the longest supported session span on the preceding side of the
    # usual recent window. The extra local day covers a short DST day.
    recent_sleep = recent - MAX_SLEEP_SPAN - DAY
    assert access.basic_start is not None
    sleep_floor = max(access.basic_start, floors.get(Metric.SLEEP, access.basic_start))
    pending: tuple[tuple[Metric, ...], bool] = ((), False)
    first = start
    for day in _dates(start, access.today + DAY):
        native = tuple(
            metric for metric, floor in floors.items()
            if day < access.today and (access.history == "ready" or day >= floor)
            and (reconcile or day >= recent or (metric, day) not in rows or _expired(rows[metric, day], now))
        )
        stored_sleep = sleep_rows.get(day)
        need_sleep = (
            derived_sleep and Metric.SLEEP in floors and day < access.today
            and (access.history == "ready" or day >= sleep_floor)
            and (reconcile or day >= recent_sleep or stored_sleep is None
                 or stored_sleep.status not in ("ok", "empty", "limited")
                 or not timedelta(0) <= now - stored_sleep.observed_at < RECONCILE)
        )
        needed = (native, need_sleep)
        if needed == pending and (day - first).days < MAX_DAYS:
            continue
        if pending != ((), False):
            yield first, day, *pending
        first, pending = day, needed


class LongitudinalHealth:
    """One instance per app-private repository, driven by foreground events."""

    def __init__(
        self, provider: HistoryProvider, repository: HistoryRepository, *, toolbox_only: bool = False,
        source_mode: SourceMode | str | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC), timeout: float = 95,
        throttle: float = 20, on_progress: Callable[[int, int], None] | None = None,
    ):
        mode = SourceMode(source_mode) if source_mode is not None else None
        if mode is not None and toolbox_only:
            raise ValueError("Choose one source selection")
        cache_mode = repository.source_mode
        if (mode is not None and cache_mode != mode) or (
            mode is None and cache_mode is not None and not (toolbox_only and cache_mode == SourceMode.TOOLBOX)
        ):
            raise ValueError("Choose the matching source cache")
        self._provider = provider
        self._store = repository
        self._toolbox_only = toolbox_only
        self._source_mode = mode
        self._sleep_source = mode or (SourceMode.TOOLBOX if toolbox_only else None)
        self._read_sleep_sessions = getattr(provider, "read_sleep_sessions", None) if self._sleep_source else None
        self._clock = clock
        self._timeout = timeout
        self._throttle = timedelta(seconds=throttle)
        self._on_progress = on_progress
        self._access_lock = asyncio.Lock()
        self._task: asyncio.Task[HistoryView] | None = None
        self._generation = 0
        self._last_access: tuple | None = None
        self._last_refresh: tuple[int, date, datetime] | None = None

    @property
    def source_mode(self) -> SourceMode | None:
        """Return the fixed synthetic source, including legacy Toolbox mode."""
        return self._sleep_source

    async def initialize(self) -> HistoryView:
        """Enable local storage after explicit synthetic-demo consent and catch up."""
        self._store.enable()
        return await self.refresh()

    async def disconnect(self) -> None:
        """Clear the local cache and stop imports until explicitly initialized again."""
        self._generation += 1
        self._last_access = None
        self._last_refresh = None
        if self._task is not None:
            self._task.cancel()
            self._task = None
        self._store.clear()

    async def on_resume(self) -> HistoryView:
        return await self.refresh(manual=False)

    def on_pause(self) -> None:
        """Stop in-flight imports when the host leaves the foreground."""
        if self._task is not None and not self._task.done():
            self._generation += 1
            self._task.cancel()
            self._task = None

    async def refresh(self, manual: bool = True, *, reconcile: bool = False) -> HistoryView:
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._sync(manual or reconcile, reconcile))
        return await self._task

    async def get_history(self) -> HistoryView:
        access, floors = await self._recheck()
        return self._view(access, floors)

    def _now(self) -> datetime:
        now = self._clock()
        if now.utcoffset() is None:
            raise ValueError("An aware time is required")
        return now.astimezone(UTC)

    async def _recheck(self) -> tuple[AccessSnapshot | None, dict[Metric, date]]:
        async with self._access_lock:
            return await self._observe_access()

    async def _observe_access(self) -> tuple[AccessSnapshot | None, dict[Metric, date]]:
        if not self._store.enabled():
            return None, {}
        generation = self._generation
        try:
            access = await asyncio.wait_for(self._provider.access_snapshot(), min(self._timeout, 20))
            if access.status == "ok" and (
                not access.timezone or access.today is None or access.basic_start is None
                or access.basic_start >= access.today or access.history not in ("denied", "ready", "unsupported")
                or set(access.metrics) != set(Metric) or any(value not in ("ready", "denied") for value in access.metrics.values())
            ):
                raise ValueError
        except (RuntimeError, ValueError, TimeoutError, OSError):
            access = AccessSnapshot("error", "error")
        if generation != self._generation or not self._store.enabled():
            return None, {}
        if access.status != "ok":
            self._last_refresh = None
            if self._last_access is not None:
                self._generation += 1
                self._last_access = None
            return access, {}
        key = (access.timezone, access.history, tuple(access.metrics[metric] for metric in Metric))
        if key != self._last_access:
            self._generation += 1
            self._last_access = key
        return access, self._store.authorize(access)

    async def _sync(self, manual: bool, reconcile: bool) -> HistoryView:
        access, floors = await self._recheck()
        if access is None or access.status != "ok" or not floors:
            return self._view(access, floors)
        generation = self._generation
        now = self._now()
        last = self._last_refresh
        if (not manual and last is not None and last[:2] == (generation, access.today)
                and timedelta(0) <= now - last[2] < self._throttle):
            return self._view(access, floors)

        windows = list(_windows(
            access, floors, self._store.rows(), now, reconcile,
            self._read_sleep_sessions is not None, self._store.sleep_rows(),
        ))
        for index, (start, end, metrics, need_sleep) in enumerate(windows):
            if self._on_progress is not None:
                self._on_progress(index, len(windows))
            before, before_floors = await self._recheck()
            if not self._same_window(before, access, generation):
                return self._view(before, before_floors)
            result = await self._read_native(start, end, metrics) if metrics else None
            sleep_days, sleep_failure = (), None
            if need_sleep:
                before, before_floors = await self._recheck()
                if not self._same_window(before, access, generation):
                    return self._view(before, before_floors)
                assert before is not None
                sleep_days, sleep_failure = await self._read_derived_sleep(start, end, before, before_floors)
            after, after_floors = await self._recheck()
            if not self._same_window(after, access, generation):
                return self._view(after, after_floors)
            accepted = self._completed(result, access, start, end, metrics, self._source_mode)
            self._store.persist(
                start, end, accepted, set(metrics) - accepted.keys(), self._now(),
                sleep_days=sleep_days, sleep_failure=sleep_failure,
            )
        if self._on_progress is not None:
            self._on_progress(len(windows), len(windows))
        assert access.today is not None
        self._last_refresh = (generation, access.today, self._now())
        return await self.get_history()

    async def _read_native(self, start: date, end: date, metrics: tuple[Metric, ...]) -> QueryResult | None:
        try:
            if self._source_mode is None:
                request = self._provider.read_aggregates(start, end, metrics, toolbox_only=self._toolbox_only)
            else:
                request = self._provider.read_aggregates(start, end, metrics, source_mode=self._source_mode)
            return await asyncio.wait_for(request, self._timeout)
        except (RuntimeError, ValueError, TimeoutError, OSError):
            return None

    async def _read_derived_sleep(
        self, start: date, end: date, access: AccessSnapshot, floors: dict[Metric, date],
    ) -> tuple[tuple[SleepFeatureDay, ...], str | None]:
        assert self._read_sleep_sessions is not None and self._sleep_source is not None
        assert access.basic_start is not None
        floor = None if access.history == "ready" else max(access.basic_start, floors[Metric.SLEEP])
        try:
            result = await asyncio.wait_for(self._read_sleep_sessions(
                start, end, source_mode=self._sleep_source, authorized_start=floor,
            ), self._timeout)
            if result.status in ("denied", "unavailable", "update_required", "unsupported"):
                return (), result.status
            if result.timezone != access.timezone or (result.start_date, result.end_date) != (start, end):
                return (), "error"
            return derive_sleep_features(result, source=self._sleep_source.package_name), None
        except (RuntimeError, ValueError, TimeoutError, OSError):
            return (), "error"

    def _same_window(self, current: AccessSnapshot | None, original: AccessSnapshot, generation: int) -> bool:
        return (current is not None and current.status == "ok" and self._generation == generation
                and current.today == original.today)

    @staticmethod
    def _completed(
        result: QueryResult | None, access: AccessSnapshot, start: date, end: date, metrics: tuple[Metric, ...],
        source_mode: SourceMode | None = None,
    ) -> dict[Metric, MetricResult]:
        if (result is None or result.status != "ok" or result.timezone != access.timezone
                or (result.start_date, result.end_date) != (start, end)):
            return {}
        expected = tuple(_dates(start, end))
        accepted = {}
        for metric in metrics:
            series = result.metrics.get(metric)
            unit = "steps" if metric == Metric.STEPS else "seconds"
            if (series is not None and series.status in ("ok", "empty") and series.unit == unit
                    and not series.sessions and tuple(day.date for day in series.days) == expected
                    and (source_mode is None or matches_source(series, source_mode))):
                accepted[metric] = series
        return accepted

    def _view(self, access: AccessSnapshot | None, floors: dict[Metric, date]) -> HistoryView:
        if access is None:
            return HistoryView("disconnected")
        if access.status != "ok":
            return HistoryView(access.status, access)
        if not floors:
            return HistoryView("denied", access, access.timezone)
        assert access.today is not None
        start = access.today - RETENTION_DAYS * DAY
        rows = self._store.rows()
        now = self._now()
        days = tuple(
            self._day(metric, day, rows.get((metric, day)), access.history != "ready" and day < floor, now)
            for day in _dates(start, access.today) for metric, floor in floors.items()
        )
        states = {day.status for day in days}
        sleep_features = ()
        if self._read_sleep_sessions is not None and Metric.SLEEP in floors:
            sleep_rows = self._store.sleep_rows()
            assert access.basic_start is not None
            sleep_floor = max(access.basic_start, floors[Metric.SLEEP])
            sleep_features = tuple(
                self._sleep_day(day, sleep_rows.get(day), access.history != "ready" and day < sleep_floor, now)
                for day in _dates(start, access.today)
            )
        status = "partial" if states & {"pending", "stale"} else "limited" if "limited" in states else "ok"
        return HistoryView(status, access, access.timezone, start, access.today, days, sleep_features)

    def _sleep_day(self, day: date, row: StoredSleepDay | None, limited: bool, now: datetime) -> CachedSleepDay:
        if limited or (row is not None and row.status == "limited"):
            return CachedSleepDay(day, "limited", None, None, (), None)
        if row is None:
            return CachedSleepDay(day, "pending", None, None, (), None)
        if row.status not in ("ok", "empty"):
            return CachedSleepDay(day, "stale", None, None, (), row.observed_at, row.status)
        if not timedelta(0) <= now - row.observed_at < RECONCILE:
            return CachedSleepDay(day, "stale", None, None, (), row.observed_at)
        assert self._sleep_source is not None
        expected = () if row.calendar_overlap_seconds is None and row.wake_duration_seconds is None else (
            self._sleep_source.package_name,
        )
        if row.sources != expected:
            return CachedSleepDay(day, "stale", None, None, (), row.observed_at, "error")
        return CachedSleepDay(
            day, row.status, row.calendar_overlap_seconds, row.wake_duration_seconds, row.sources, row.observed_at,
        )

    @staticmethod
    def _day(metric: Metric, day: date, row: StoredDay | None, limited: bool, now: datetime) -> CachedDay:
        unit = "steps" if metric == Metric.STEPS else "seconds"
        if limited:
            return CachedDay(metric, day, "limited", None, unit, (), None)
        if row is None:
            return CachedDay(metric, day, "pending", None, unit, (), None)
        if _expired(row, now):
            return CachedDay(metric, day, "stale", None, unit, (), row.observed_at)
        return CachedDay(metric, day, "empty" if row.value is None else "ok", row.value, row.unit, row.sources, row.observed_at)
