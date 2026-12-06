"""Private SQLite storage for native daily aggregates and derived Sleep features."""

import json
import sqlite3
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from .contract import AccessSnapshot, Metric, MetricResult, SourceMode
from .sleep_features import SleepFeatureDay


RETENTION_DAYS = 90
_SOURCE_FILES = {
    SourceMode.TOOLBOX: "toolbox-history-v1.sqlite3",
    SourceMode.DEMO_SEEDER: "demo-seeder-history-v1.sqlite3",
    SourceMode.HEALTHKIT: "healthkit-history-v1.sqlite3",
    SourceMode.HEALTH_EXPORT: "health-export-history-v1.sqlite3",
}


@dataclass(frozen=True, slots=True)
class StoredDay:
    value: int | None
    unit: str
    sources: tuple[str, ...]
    observed_at: datetime
    stale: bool


@dataclass(frozen=True, slots=True)
class StoredSleepDay:
    calendar_overlap_seconds: int | None
    wake_duration_seconds: int | None
    sources: tuple[str, ...]
    observed_at: datetime
    status: str


class HistoryRepository:
    """Use one app-private file per consent/source mode and one coordinator per file."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        if not self.path.is_absolute() or str(self.path).startswith(("\\\\", "//")):
            raise ValueError("An absolute app-private SQLite path is required")
        self.path = self.path.resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._transaction() as db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                db.execute("CREATE TABLE settings (id INTEGER PRIMARY KEY CHECK(id=1), enabled INTEGER NOT NULL, zone TEXT, history TEXT)")
                db.execute("INSERT INTO settings (id, enabled) VALUES (1, 0)")
                db.execute("CREATE TABLE floors (metric TEXT PRIMARY KEY, first_day TEXT NOT NULL)")
                db.execute("""CREATE TABLE daily (
                    metric TEXT NOT NULL, day TEXT NOT NULL, value INTEGER, unit TEXT NOT NULL,
                    sources TEXT NOT NULL, observed_at TEXT NOT NULL, stale INTEGER NOT NULL,
                    PRIMARY KEY (metric, day)
                )""")
            if version in (0, 1):
                db.execute("""CREATE TABLE derived_sleep (
                    day TEXT PRIMARY KEY, calendar_overlap_seconds INTEGER, wake_duration_seconds INTEGER,
                    sources TEXT NOT NULL, observed_at TEXT NOT NULL, status TEXT NOT NULL
                )""")
                db.execute("PRAGMA user_version = 2")
            elif version != 2:
                raise ValueError("Unsupported local history schema")

    @classmethod
    def for_source(cls, storage: str | Path, source_mode: SourceMode | str) -> "HistoryRepository":
        mode = SourceMode(source_mode)
        path = Path(storage) / _SOURCE_FILES[mode]
        if path.is_symlink():
            raise ValueError("A source cache must not point at another file")
        return cls(path)

    @property
    def source_mode(self) -> SourceMode | None:
        return next((mode for mode, name in _SOURCE_FILES.items() if name == self.path.name.lower()), None)

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path, timeout=1)
        try:
            db.execute("PRAGMA secure_delete = ON")
            with db:
                db.execute("BEGIN IMMEDIATE")
                yield db
        finally:
            db.close()

    def enabled(self) -> bool:
        with self._transaction() as db:
            return bool(db.execute("SELECT enabled FROM settings WHERE id=1").fetchone()[0])

    def enable(self) -> None:
        with self._transaction() as db:
            db.execute("UPDATE settings SET enabled=1 WHERE id=1")

    def clear(self) -> None:
        with self._transaction() as db:
            db.execute("DELETE FROM daily")
            db.execute("DELETE FROM derived_sleep")
            db.execute("DELETE FROM floors")
            db.execute("UPDATE settings SET enabled=0, zone=NULL, history=NULL WHERE id=1")

    def authorize(self, access: AccessSnapshot) -> dict[Metric, date]:
        assert access.today is not None and access.basic_start is not None
        with self._transaction() as db:
            enabled, zone, history = db.execute("SELECT enabled, zone, history FROM settings WHERE id=1").fetchone()
            if not enabled:
                return {}
            if zone != access.timezone or (history == "ready" and access.history != "ready"):
                db.execute("DELETE FROM daily")
                db.execute("DELETE FROM derived_sleep")
                db.execute("DELETE FROM floors")
            elif history != "ready" and access.history == "ready":
                db.execute("DELETE FROM derived_sleep WHERE status='limited'")
            db.execute("UPDATE settings SET zone=?, history=? WHERE id=1", (access.timezone, access.history))
            for metric in Metric:
                if access.metrics[metric] == "ready":
                    db.execute("INSERT OR IGNORE INTO floors VALUES (?, ?)", (metric.value, access.basic_start.isoformat()))
                else:
                    db.execute("DELETE FROM daily WHERE metric=?", (metric.value,))
                    db.execute("DELETE FROM floors WHERE metric=?", (metric.value,))
            if access.metrics[Metric.SLEEP] != "ready":
                db.execute("DELETE FROM derived_sleep")
            first = (access.today - timedelta(days=RETENTION_DAYS)).isoformat()
            db.execute("DELETE FROM daily WHERE day < ? OR day >= ?", (first, access.today.isoformat()))
            db.execute("DELETE FROM derived_sleep WHERE day < ? OR day >= ?", (first, access.today.isoformat()))
            return {Metric(metric): date.fromisoformat(day) for metric, day in db.execute("SELECT * FROM floors")}

    def rows(self) -> dict[tuple[Metric, date], StoredDay]:
        with self._transaction() as db:
            return {
                (Metric(metric), date.fromisoformat(day)): StoredDay(
                    value, unit, tuple(json.loads(sources)), datetime.fromisoformat(observed), bool(stale),
                )
                for metric, day, value, unit, sources, observed, stale in db.execute("SELECT * FROM daily")
            }

    def persist(
        self, start: date, end: date, series: Mapping[Metric, MetricResult],
        failed: set[Metric], observed: datetime, *,
        sleep_days: tuple[SleepFeatureDay, ...] = (), sleep_failure: str | None = None,
    ) -> None:
        with self._transaction() as db:
            db.executemany("""INSERT INTO daily VALUES (?, ?, ?, ?, ?, ?, 0)
                ON CONFLICT(metric, day) DO UPDATE SET value=excluded.value, unit=excluded.unit,
                sources=excluded.sources, observed_at=excluded.observed_at, stale=0""", (
                (metric.value, day.date.isoformat(), day.value, result.unit, json.dumps(day.sources), observed.isoformat())
                for metric, result in series.items() for day in result.days
            ))
            db.executemany("UPDATE daily SET stale=1 WHERE metric=? AND day>=? AND day<?", (
                (metric.value, start.isoformat(), end.isoformat()) for metric in failed
            ))
            derived = [
                (day.date.isoformat(), day.calendar_overlap_seconds, day.wake_duration_seconds,
                 json.dumps(day.sources), observed.isoformat(), day.status)
                for day in sleep_days
            ]
            if sleep_failure is not None:
                derived = [
                    ((start + timedelta(days=offset)).isoformat(), None, None, "[]",
                     observed.isoformat(), sleep_failure)
                    for offset in range((end - start).days)
                ]
            db.executemany("""INSERT INTO derived_sleep VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(day) DO UPDATE SET calendar_overlap_seconds=excluded.calendar_overlap_seconds,
                wake_duration_seconds=excluded.wake_duration_seconds, sources=excluded.sources,
                observed_at=excluded.observed_at, status=excluded.status""", derived)

    def sleep_rows(self) -> dict[date, StoredSleepDay]:
        with self._transaction() as db:
            return {
                date.fromisoformat(day): StoredSleepDay(calendar, wake, tuple(json.loads(sources)),
                                                       datetime.fromisoformat(observed), status)
                for day, calendar, wake, sources, observed, status in db.execute(
                    "SELECT day, calendar_overlap_seconds, wake_duration_seconds, sources, observed_at, status"
                    " FROM derived_sleep"
                )
            }
