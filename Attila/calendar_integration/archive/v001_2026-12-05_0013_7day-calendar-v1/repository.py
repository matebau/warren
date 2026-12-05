"""SQLite persistence layer for normalized CalendarEvent records.

Uses Python stdlib ``sqlite3`` behind a small repository class so moving to
PostgreSQL later (if needed) requires touching only this module.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional, Sequence, cast

if __package__ and __package__.startswith("Attila."):
    from Attila.shared.models import CalendarEvent, EventCategory, EventSource
else:
    try:
        from shared.models import CalendarEvent, EventCategory, EventSource
    except ImportError:
        from Attila.shared.models import CalendarEvent, EventCategory, EventSource

from .tz_utils import ensure_budapest_dt, get_budapest_tz, parse_iso_datetime

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS calendar_events (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    start_iso TEXT NOT NULL,
    end_iso TEXT NOT NULL,
    is_all_day INTEGER NOT NULL,
    source TEXT NOT NULL,
    calendar_name TEXT NOT NULL,
    category TEXT NOT NULL,
    location TEXT NOT NULL DEFAULT ''
);

CREATE INDEX IF NOT EXISTS idx_calendar_events_start_end
    ON calendar_events (start_iso, end_iso);
"""


class CalendarRepository:
    """SQLite-backed store for ``CalendarEvent`` items with idempotent upserts."""

    def __init__(self, db_path: Path | str = ":memory:") -> None:
        self.db_path = str(db_path)
        if self.db_path != ":memory:":
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.db_path)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        self._conn.executescript(_SCHEMA_SQL)
        self._conn.commit()

    def __enter__(self) -> CalendarRepository:
        return self

    def __exit__(self, exc_type: object, exc_val: object, exc_tb: object) -> None:
        self.close()

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None  # type: ignore[assignment]

    def upsert_events(self, events: Sequence[CalendarEvent]) -> int:
        """Insert or update events idempotently by event ``id``."""
        tz = get_budapest_tz()
        rows = [
            (
                ev.id,
                ev.title,
                ensure_budapest_dt(ev.start, tz).isoformat(),
                ensure_budapest_dt(ev.end, tz).isoformat(),
                1 if ev.is_all_day else 0,
                ev.source,
                ev.calendar_name,
                ev.category,
                ev.location,
            )
            for ev in events
        ]
        with self._conn:
            self._conn.executemany(
                """
                INSERT INTO calendar_events (
                    id, title, start_iso, end_iso, is_all_day,
                    source, calendar_name, category, location
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    title = excluded.title,
                    start_iso = excluded.start_iso,
                    end_iso = excluded.end_iso,
                    is_all_day = excluded.is_all_day,
                    source = excluded.source,
                    calendar_name = excluded.calendar_name,
                    category = excluded.category,
                    location = excluded.location
                """,
                rows,
            )
        return len(rows)

    def _row_to_event(self, row: sqlite3.Row) -> CalendarEvent:
        tz = get_budapest_tz()
        return CalendarEvent(
            id=str(row["id"]),
            title=str(row["title"]),
            start=parse_iso_datetime(str(row["start_iso"]), default_tz=tz),
            end=parse_iso_datetime(str(row["end_iso"]), default_tz=tz),
            is_all_day=bool(row["is_all_day"]),
            source=cast(EventSource, str(row["source"])),
            calendar_name=str(row["calendar_name"]),
            category=cast(EventCategory, str(row["category"])),
            location=str(row["location"] or ""),
        )

    def get_events_in_range(
        self,
        start: datetime,
        end: datetime,
        source: Optional[EventSource] = None,
    ) -> list[CalendarEvent]:
        """Return stored events overlapping ``[start, end)`` sorted by start time."""
        tz = get_budapest_tz()
        range_start = ensure_budapest_dt(start, tz)
        range_end = ensure_budapest_dt(end, tz)

        if source is not None:
            cursor = self._conn.execute(
                "SELECT * FROM calendar_events WHERE source = ? ORDER BY start_iso ASC",
                (source,),
            )
        else:
            cursor = self._conn.execute(
                "SELECT * FROM calendar_events ORDER BY start_iso ASC"
            )

        matched: list[CalendarEvent] = []
        for row in cursor.fetchall():
            ev = self._row_to_event(row)
            if ev.end > range_start and ev.start < range_end:
                matched.append(ev)

        matched.sort(key=lambda ev: (ev.start, ev.end, ev.title))
        return matched

    def get_all_events(self) -> list[CalendarEvent]:
        """Return all persisted calendar events sorted by start time."""
        cursor = self._conn.execute(
            "SELECT * FROM calendar_events ORDER BY start_iso ASC"
        )
        events = [self._row_to_event(row) for row in cursor.fetchall()]
        events.sort(key=lambda ev: (ev.start, ev.end, ev.title))
        return events

    def clear_all(self) -> int:
        """Delete all stored events and return the number of deleted rows."""
        with self._conn:
            cursor = self._conn.execute("DELETE FROM calendar_events")
            return cursor.rowcount
