"""Derive elapsed Sleep features from authorized source-scoped intervals."""

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from typing import Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .contract import MAX_DAYS, Session


DAY = timedelta(days=1)
SECOND = timedelta(seconds=1)
SLEEP_LOOKBACK_DAYS = 7
MAX_SLEEP_SPAN = SLEEP_LOOKBACK_DAYS * DAY
RawSleepStatus = Literal[
    "ok", "empty", "limited", "invalid_input", "unavailable", "update_required",
    "denied", "unsupported", "error",
]


@dataclass(frozen=True, slots=True)
class RawSleepResult:
    status: RawSleepStatus
    timezone: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    covered_from: date | None = None
    sessions: tuple[Session, ...] = field(default=(), repr=False)
    as_of: datetime | None = None


@dataclass(frozen=True, slots=True)
class SleepFeatureDay:
    date: date
    status: Literal["ok", "empty", "limited"]
    calendar_overlap_seconds: int | None = field(repr=False)
    wake_duration_seconds: int | None = field(repr=False)
    sources: tuple[str, ...] = field(repr=False)


def derive_sleep_features(raw: RawSleepResult, *, source: str) -> tuple[SleepFeatureDay, ...]:
    """Derive two features per date or raise a payload-free error.

    The bridge certifies complete start-time lookback from covered_from onward.
    Union overlaps separately within each calendar date and each wake date.
    Missing intervals yield None. Measured subdivisions can round down to zero.
    """
    start, end, covered = raw.start_date, raw.end_date, raw.covered_from
    if (
        raw.status not in ("ok", "empty", "limited")
        or type(start) is not date or type(end) is not date or type(covered) is not date
        or not 1 <= (end - start).days <= MAX_DAYS or not start <= covered <= end
        or (covered == end) != (raw.status == "limited")
        or bool(raw.sessions) != (raw.status == "ok")
        or not isinstance(source, str) or not source
    ):
        raise ValueError("Invalid sleep-session response")
    try:
        zone = ZoneInfo(raw.timezone)
        as_of = _to_utc(raw.as_of)
        boundaries = [_midnight(start + offset * DAY, zone) for offset in range((end - start).days + 1)]
        if boundaries[-1] > as_of:
            raise ValueError
        intervals = sorted(
            _validate_session(session, source, boundaries[0], boundaries[-1], as_of)
            for session in raw.sessions
        )
    except (TypeError, ValueError, OverflowError, ZoneInfoNotFoundError):
        raise ValueError("Invalid sleep-session response") from None

    wake_intervals: dict[date, list[tuple[datetime, datetime]]] = {}
    for began, finished in intervals:
        wake_day = finished.astimezone(zone).date()
        if covered <= wake_day < end:
            wake_intervals.setdefault(wake_day, []).append((began, finished))

    days = []
    for offset, (day_start, day_end) in enumerate(zip(boundaries, boundaries[1:])):
        day = start + offset * DAY
        if day < covered or day_start >= day_end:
            days.append(SleepFeatureDay(day, "limited", None, None, ()))
            continue
        calendar = _union_seconds(
            (max(began, day_start), min(finished, day_end))
            for began, finished in intervals if began < day_end and finished > day_start
        )
        wake = _union_seconds(wake_intervals.get(day, ()))
        present = calendar is not None or wake is not None
        days.append(SleepFeatureDay(day, "ok" if present else "empty", calendar, wake, (source,) if present else ()))
    return tuple(days)


def _midnight(day: date, zone: ZoneInfo) -> datetime:
    local = datetime.combine(day, time.min)
    first, last = sorted(local.replace(tzinfo=zone, fold=fold).astimezone(UTC) for fold in (0, 1))
    if first.astimezone(zone).date() >= day:
        return first
    # A clock jump may skip midnight. Find the first real instant of the date.
    low, high = int(first.timestamp()), int(last.timestamp())
    while high - low > 1:
        mid = (low + high) // 2
        if datetime.fromtimestamp(mid, zone).date() < day:
            low = mid
        else:
            high = mid
    return datetime.fromtimestamp(high, UTC)


def _to_utc(value: datetime | None) -> datetime:
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError
    return value.astimezone(UTC)


def _validate_session(
    session: Session, source: str, start: datetime, end: datetime, as_of: datetime,
) -> tuple[datetime, datetime]:
    if (
        not isinstance(session, Session) or session.source != source
        or session.exercise_type is not None or type(session.duration_seconds) is not int
    ):
        raise ValueError
    began, finished = _to_utc(session.start), _to_utc(session.end)
    elapsed = finished - began
    if (
        not timedelta(0) < elapsed <= MAX_SLEEP_SPAN
        or elapsed // SECOND != session.duration_seconds
        or began < start - MAX_SLEEP_SPAN or began >= end or finished < start or finished > as_of
    ):
        raise ValueError
    return began, finished


def _union_seconds(intervals: Iterable[tuple[datetime, datetime]]) -> int | None:
    ordered = iter(intervals)
    first = next(ordered, None)
    if first is None:
        return None
    start, end = first
    elapsed = timedelta(0)
    for began, finished in ordered:
        if began > end:
            elapsed += end - start
            start, end = began, finished
        else:
            end = max(end, finished)
    return (elapsed + end - start) // SECOND
