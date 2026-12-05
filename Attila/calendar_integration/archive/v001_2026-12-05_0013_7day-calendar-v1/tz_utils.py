"""Timezone utilities for Warren's calendar integration.

Tries stdlib ``zoneinfo.ZoneInfo("Europe/Budapest")`` first and cleanly falls
back to an EU CET/CEST ``tzinfo`` implementation when ``tzdata`` is not
installed on Windows.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone, tzinfo
from typing import Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

BUDAPEST_TZ_NAME = "Europe/Budapest"


def _last_sunday(year: int, month: int) -> date:
    """Return the last Sunday of the given year and month."""
    if month == 12:
        next_month = date(year + 1, 1, 1)
    else:
        next_month = date(year, month + 1, 1)
    last_day = next_month - timedelta(days=1)
    # weekday(): Monday=0 ... Sunday=6
    days_since_sunday = (last_day.weekday() + 1) % 7
    return last_day - timedelta(days=days_since_sunday)


class _BudapestFallbackTZ(tzinfo):
    """Pure-stdlib Europe/Budapest fallback (CET UTC+1 / CEST UTC+2)."""

    _ZERO = timedelta(0)
    _ONE_HOUR = timedelta(hours=1)
    _TWO_HOURS = timedelta(hours=2)

    def _is_dst(self, dt: Optional[datetime]) -> bool:
        if dt is None:
            return False
        year = dt.year
        # EU DST: last Sunday of March 02:00 local -> last Sunday of Oct 03:00 local
        dst_start = datetime.combine(_last_sunday(year, 3), time(2, 0))
        dst_end = datetime.combine(_last_sunday(year, 10), time(3, 0))
        naive = dt.replace(tzinfo=None)
        return dst_start <= naive < dst_end

    def utcoffset(self, dt: Optional[datetime]) -> timedelta:
        return self._TWO_HOURS if self._is_dst(dt) else self._ONE_HOUR

    def dst(self, dt: Optional[datetime]) -> timedelta:
        return self._ONE_HOUR if self._is_dst(dt) else self._ZERO

    def tzname(self, dt: Optional[datetime]) -> str:
        return "CEST" if self._is_dst(dt) else "CET"

    def __repr__(self) -> str:
        return "BudapestFallbackTZ(Europe/Budapest)"


_CACHED_BUDAPEST_TZ: Optional[tzinfo] = None


def get_budapest_tz() -> tzinfo:
    """Return Europe/Budapest tzinfo, falling back cleanly if tzdata is missing."""
    global _CACHED_BUDAPEST_TZ
    if _CACHED_BUDAPEST_TZ is not None:
        return _CACHED_BUDAPEST_TZ
    try:
        _CACHED_BUDAPEST_TZ = ZoneInfo(BUDAPEST_TZ_NAME)
    except (ZoneInfoNotFoundError, KeyError, OSError):
        _CACHED_BUDAPEST_TZ = _BudapestFallbackTZ()
    return _CACHED_BUDAPEST_TZ


def parse_iso_datetime(value: str, default_tz: Optional[tzinfo] = None) -> datetime:
    """Parse an ISO-8601 date or datetime string into Budapest local time.

    Supports:
    - Full ISO datetimes with explicit offset (e.g. ``2026-12-01T08:15:00+01:00``)
    - UTC ``Z`` suffix (e.g. ``2026-12-01T07:15:00Z``)
    - Date-only strings (e.g. ``2026-12-02`` -> midnight in ``default_tz``)
    - Naive ISO datetimes (interpreted in ``default_tz``)
    """
    tz = default_tz or get_budapest_tz()
    raw = value.strip()
    if not raw:
        raise ValueError("Cannot parse empty ISO datetime string.")

    # Date-only format (YYYY-MM-DD)
    if len(raw) == 10 and "T" not in raw and " " not in raw:
        parsed_date = date.fromisoformat(raw)
        return datetime.combine(parsed_date, time(0, 0), tzinfo=tz)

    if raw.endswith(("Z", "z")):
        raw = raw[:-1] + "+00:00"

    parsed = datetime.fromisoformat(raw)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=tz)
    return parsed.astimezone(tz)


def ensure_budapest_dt(dt: datetime, tz: Optional[tzinfo] = None) -> datetime:
    """Ensure a datetime is timezone-aware in Europe/Budapest."""
    target_tz = tz or get_budapest_tz()
    if dt.tzinfo is None:
        return dt.replace(tzinfo=target_tz)
    return dt.astimezone(target_tz)


def day_bounds(
    target_day: date,
    start_hour: int = 0,
    end_hour: int = 24,
    tz: Optional[tzinfo] = None,
) -> tuple[datetime, datetime]:
    """Return timezone-aware (start, end) datetimes for a given date and hour range."""
    target_tz = tz or get_budapest_tz()
    start_dt = datetime.combine(target_day, time(start_hour, 0), tzinfo=target_tz)
    if end_hour == 24:
        end_dt = datetime.combine(
            target_day + timedelta(days=1), time(0, 0), tzinfo=target_tz
        )
    else:
        end_dt = datetime.combine(target_day, time(end_hour, 0), tzinfo=target_tz)
    return start_dt, end_dt


def utc_now() -> datetime:
    """Return current timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)
