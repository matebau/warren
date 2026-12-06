"""Local store and HealthConnect-compatible connector for an imported Apple Health export.

``import_apple_health_export`` parses an export (see ``apple_export.py``) and
replaces ``apple-health-export-v1.sqlite3`` atomically. ``AppleHealthExportConnector``
then answers the same async methods ``LongitudinalHealth`` and the health view call
on the native ``HealthConnect`` service. It emulates the iOS bridge's JSON replies
from the imported values and runs them through the very same decoders
(``HealthConnect``'s methods are reused as plain functions), so the payloads are
validated exactly like live HealthKit replies.

The export is treated as fully authorized history (``history: ready``), in the
zone used at import. Days the export does not cover read as null/empty.
"""

from __future__ import annotations

import os
import sqlite3
import uuid
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from . import HealthConnect
from .apple_export import ExportSummary, ParsedExport, parse_apple_health_export
from .contract import MAX_DAYS, SCHEMA_VERSION, Metric, SourceMode
from .history_store import RETENTION_DAYS
from .sleep_features import MAX_SLEEP_SPAN, _midnight


EXPORT_STORE_FILE = "apple-health-export-v1.sqlite3"
DAY = timedelta(days=1)
_SCHEMA = 1
_MODE = SourceMode.HEALTH_EXPORT


@dataclass(frozen=True, slots=True)
class ExportSnapshot:
    timezone: str
    exported_at: datetime | None
    imported_at: datetime
    first_day: date | None
    last_day: date | None
    daily: dict[tuple[Metric, date], int]
    sessions: dict[Metric, tuple[tuple[datetime, datetime, int | None], ...]]

    @property
    def coverage_cutoff(self) -> datetime:
        """The instant the export's data runs through (its partial last day)."""
        return self.exported_at or self.imported_at


class AppleHealthExportStore:
    """One small replace-on-import SQLite file under the app's storage root."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        if not self.path.is_absolute():
            raise ValueError("An absolute app-private SQLite path is required")
        self._cache: tuple[int, ExportSnapshot | None] | None = None

    @classmethod
    def in_storage(cls, storage_root: str | Path) -> "AppleHealthExportStore":
        return cls(Path(storage_root).resolve() / EXPORT_STORE_FILE)

    def exists(self) -> bool:
        return self.load() is not None

    def replace(self, parsed: ParsedExport, *, imported_at: datetime | None = None) -> None:
        """Write a complete new file next to the old one, then swap it in atomically."""
        imported_at = (imported_at or datetime.now(UTC)).astimezone(UTC)
        summary = parsed.summary
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_name(f".{self.path.name}.{uuid.uuid4().hex}.tmp")
        try:
            with closing(sqlite3.connect(temp)) as db:
                db.execute("PRAGMA secure_delete = ON")
                with db:
                    db.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)")
                    db.execute("CREATE TABLE daily (metric TEXT NOT NULL, day TEXT NOT NULL, value INTEGER NOT NULL,"
                               " PRIMARY KEY (metric, day))")
                    db.execute("CREATE TABLE sessions (metric TEXT NOT NULL, start TEXT NOT NULL, end TEXT NOT NULL,"
                               " exercise_type INTEGER)")
                    meta = {
                        "timezone": parsed.timezone, "imported_at": imported_at.isoformat(),
                        "exported_at": parsed.exported_at.isoformat() if parsed.exported_at else None,
                        "first_day": summary.first_day.isoformat() if summary.first_day else None,
                        "last_day": summary.last_day.isoformat() if summary.last_day else None,
                        "records_scanned": str(parsed.records_scanned), "xml_name": parsed.xml_name,
                    }
                    db.executemany("INSERT INTO meta VALUES (?, ?)", meta.items())
                    db.executemany("INSERT INTO daily VALUES (?, ?, ?)", (
                        (metric.value, day.isoformat(), value)
                        for metric, values in ((Metric.STEPS, parsed.steps), (Metric.SLEEP, parsed.sleep),
                                               (Metric.EXERCISE, parsed.exercise))
                        for day, value in values.items()
                    ))
                    db.executemany("INSERT INTO sessions VALUES (?, ?, ?, ?)", (
                        (metric.value, item.start.isoformat(), item.end.isoformat(), item.exercise_type)
                        for metric, items in ((Metric.SLEEP, parsed.sleep_sessions), (Metric.EXERCISE, parsed.workouts))
                        for item in items
                    ))
                    db.execute(f"PRAGMA user_version = {_SCHEMA}")
            os.replace(temp, self.path)
        finally:
            temp.unlink(missing_ok=True)
        self._cache = None

    def clear(self) -> None:
        self.path.unlink(missing_ok=True)
        self._cache = None

    def load(self) -> ExportSnapshot | None:
        """Return the imported data, or None when nothing (valid) was imported."""
        try:
            stamp = self.path.stat().st_mtime_ns
        except OSError:
            return None
        if self._cache is not None and self._cache[0] == stamp:
            return self._cache[1]
        snapshot = None
        try:
            with closing(sqlite3.connect(f"file:{self.path}?mode=ro", uri=True)) as db:
                if db.execute("PRAGMA user_version").fetchone()[0] == _SCHEMA:
                    meta = dict(db.execute("SELECT key, value FROM meta"))
                    ZoneInfo(meta["timezone"])
                    daily = {
                        (Metric(metric), date.fromisoformat(day)): int(value)
                        for metric, day, value in db.execute("SELECT metric, day, value FROM daily")
                    }
                    sessions: dict[Metric, list] = {Metric.SLEEP: [], Metric.EXERCISE: []}
                    for metric, start, end, kind in db.execute(
                        "SELECT metric, start, end, exercise_type FROM sessions ORDER BY start, end"
                    ):
                        sessions[Metric(metric)].append((datetime.fromisoformat(start), datetime.fromisoformat(end), kind))
                    snapshot = ExportSnapshot(
                        meta["timezone"],
                        datetime.fromisoformat(meta["exported_at"]) if meta.get("exported_at") else None,
                        datetime.fromisoformat(meta["imported_at"]),
                        date.fromisoformat(meta["first_day"]) if meta.get("first_day") else None,
                        date.fromisoformat(meta["last_day"]) if meta.get("last_day") else None,
                        daily, {metric: tuple(items) for metric, items in sessions.items()},
                    ) if daily else None
        except (sqlite3.Error, KeyError, ValueError, TypeError, ZoneInfoNotFoundError):
            snapshot = None
        self._cache = (stamp, snapshot)
        return snapshot


def import_apple_health_export(
    source: str | Path, store: AppleHealthExportStore, *, timezone: str | None = None,
    today: date | None = None, on_progress: Callable[[int], None] | None = None,
) -> ExportSummary:
    """Parse an export and replace the stored import; blocking, run it in a worker thread."""
    parsed = parse_apple_health_export(source, timezone=timezone, today=today, on_progress=on_progress)
    store.replace(parsed)
    return parsed.summary


class _InvalidInput(ValueError):
    pass


class AppleHealthExportConnector:
    """Answer the HealthConnect service API from an imported Apple Health export.

    The public methods are HealthConnect's own (borrowed as plain functions), so
    every reply passes the existing contract decoders unchanged; only
    ``_invoke_method`` differs and emulates the iOS bridge from the local import.
    """

    metric_status = HealthConnect.metric_status
    request_permissions = HealthConnect.request_permissions
    read = HealthConnect.read
    read_aggregates = HealthConnect.read_aggregates
    _read = HealthConnect._read
    read_sleep_sessions = HealthConnect.read_sleep_sessions
    access_snapshot = HealthConnect.access_snapshot
    history_status = HealthConnect.history_status
    request_history_permission = HealthConnect.request_history_permission
    _access = HealthConnect._access
    _permissions = HealthConnect._permissions
    status = HealthConnect.status
    request_steps = HealthConnect.request_steps
    read_daily_steps = HealthConnect.read_daily_steps

    def __init__(self, store: AppleHealthExportStore, *, clock: Callable[[], datetime] = lambda: datetime.now(UTC)):
        self._store = store
        self._clock = clock

    @property
    def snapshot(self) -> ExportSnapshot | None:
        return self._store.load()

    async def _invoke_method(self, method: str, arguments: dict | None = None, timeout: float | None = None) -> dict:
        snapshot = self._store.load()
        if snapshot is None:
            return {"schema_version": SCHEMA_VERSION, "status": "unavailable"}
        zone = ZoneInfo(snapshot.timezone)
        now = self._clock().astimezone(UTC).replace(microsecond=0)
        today = now.astimezone(zone).date()
        try:
            if method in ("accessSnapshot", "requestHistoryPermission"):
                if arguments is not None:
                    raise _InvalidInput
                return {
                    "schema_version": SCHEMA_VERSION, "status": "ok", "history": "ready",
                    "timezone": snapshot.timezone, "today": today.isoformat(),
                    "basic_start": (today - 29 * DAY).isoformat(),
                    "metrics": {metric.value: "ready" for metric in Metric},
                }
            if not isinstance(arguments, dict):
                raise _InvalidInput
            if method in ("metricStatus", "requestPermissions"):
                if set(arguments) != {"metrics"}:
                    raise _InvalidInput
                return {"schema_version": SCHEMA_VERSION, "status": "ok",
                        "metrics": {Metric(name).value: "ready" for name in arguments["metrics"]}}
            if method in ("read", "readAggregates"):
                return self._read_metrics(snapshot, zone, today, arguments, aggregates=method == "readAggregates")
            if method == "readSleepSessions":
                return self._sleep_sessions(snapshot, zone, today, now, arguments)
        except (_InvalidInput, ValueError, TypeError, KeyError):
            return {"schema_version": SCHEMA_VERSION, "status": "invalid_input"}
        raise RuntimeError(f"Unsupported method {method}")

    @staticmethod
    def _window(arguments: dict, today: date, *, default: bool) -> tuple[date, date]:
        if default and "start_date" not in arguments and "end_date" not in arguments:
            start, end = today - 7 * DAY, today
        else:
            start, end = date.fromisoformat(arguments["start_date"]), date.fromisoformat(arguments["end_date"])
        if not 1 <= (end - start).days <= MAX_DAYS or end > today:
            raise _InvalidInput
        return start, end

    def _read_metrics(self, snapshot: ExportSnapshot, zone: ZoneInfo, today: date, arguments: dict, *,
                      aggregates: bool) -> dict:
        allowed = {"metrics", "start_date", "end_date", "source_mode"} | ({"toolbox_only"} if aggregates else set())
        if not set(arguments) <= allowed:
            raise _InvalidInput
        mode = arguments.get("source_mode")
        if mode is not None and (mode != _MODE.value or "toolbox_only" in arguments):
            raise _InvalidInput
        if aggregates and ("start_date" not in arguments or "end_date" not in arguments):
            raise _InvalidInput
        names = arguments["metrics"]
        if not isinstance(names, list) or not names or len(set(names)) != len(names):
            raise _InvalidInput
        metrics = [Metric(name) for name in names]
        start, end = self._window(arguments, today, default=not aggregates)
        if (aggregates or mode is not None) and start < today - RETENTION_DAYS * DAY:
            raise _InvalidInput
        lower, upper = _midnight(start, zone), _midnight(end, zone)
        origin = _MODE.package_name
        rows = {}
        for metric in metrics:
            days = []
            for offset in range((end - start).days):
                day = start + offset * DAY
                value = snapshot.daily.get((metric, day))
                days.append({"date": day.isoformat(), "value": value, "sources": [origin] if value is not None else []})
            sessions = [] if aggregates or metric == Metric.STEPS else [
                _wire(began, finished, kind) for began, finished, kind in snapshot.sessions[metric]
                if began < upper and finished > lower
            ]
            present = bool(sessions) or any(day["value"] is not None for day in days)
            rows[metric.value] = {
                "status": "ok" if present else "empty", "unit": "steps" if metric == Metric.STEPS else "seconds",
                "days": days, "sessions": sessions,
            }
        return {"schema_version": SCHEMA_VERSION, "status": "ok", "timezone": snapshot.timezone,
                "start_date": start.isoformat(), "end_date": end.isoformat(), "metrics": rows}

    def _sleep_sessions(self, snapshot: ExportSnapshot, zone: ZoneInfo, today: date, now: datetime,
                        arguments: dict) -> dict:
        if set(arguments) != {"start_date", "end_date", "source_mode", "authorized_start"}:
            raise _InvalidInput
        if arguments["source_mode"] != _MODE.value:
            raise _InvalidInput
        start, end = self._window(arguments, today, default=False)
        # Same lookback rules as the Swift bridge's readSleepSessions.
        query_start = _midnight(start, zone) - MAX_SLEEP_SPAN
        if arguments["authorized_start"] is not None:
            floor = date.fromisoformat(arguments["authorized_start"])
            if floor > today:
                raise _InvalidInput
            basic = today - 29 * DAY
            query_start = max(query_start, _midnight(max(floor, basic), zone))
        query_end = _midnight(end, zone)
        covered = next((
            start + offset * DAY for offset in range((end - start).days)
            if _midnight(start + offset * DAY, zone) - MAX_SLEEP_SPAN >= query_start
        ), end)
        sessions = [] if covered == end else [
            _wire(began, finished, None) for began, finished, _ in snapshot.sessions[Metric.SLEEP]
            if query_start <= began < query_end and finished >= _midnight(covered, zone)
            and finished <= now and finished - began <= MAX_SLEEP_SPAN
        ]
        status = "limited" if covered == end else "ok" if sessions else "empty"
        return {"schema_version": SCHEMA_VERSION, "status": status, "timezone": snapshot.timezone,
                "start_date": start.isoformat(), "end_date": end.isoformat(), "covered_from": covered.isoformat(),
                "as_of": now.isoformat(), "sessions": sessions}


def _wire(start: datetime, end: datetime, kind: int | None) -> dict:
    return {
        "start": start.astimezone(UTC).isoformat(), "end": end.astimezone(UTC).isoformat(),
        "duration_seconds": int((end - start).total_seconds()), "source": _MODE.package_name,
        "exercise_type": kind,
    }
