"""Streaming parser for an Apple Health "Export All Health Data" archive.

The iPhone Health app writes ``export.zip`` with ``apple_health_export/export.xml``
(the file name is localized on some devices, e.g. ``exportálás.xml``). The XML is
often several GB, so it is read straight from the zip member in 1 MiB chunks with
an incremental ``XMLPullParser``; every finished top-level element is cleared and
detached from the root, so memory stays flat whatever the file size.

DTD handling: real exports start with an internal ``<!DOCTYPE HealthData [...]>``
subset (some iOS versions even shipped one that expat rejects). The prologue is
buffered and that DOCTYPE block is removed before the parser sees it, so no entity
can be declared or expanded. Python's expat-based ElementTree never fetches
external entities or DTDs, and expat >= 2.4 also limits entity amplification, so
even a file whose DOCTYPE could not be stripped is read without network access.

Only three record kinds are kept, for the last ``RETENTION_DAYS`` local days:

- Steps (``HKQuantityTypeIdentifierStepCount``): iPhone and Apple Watch both record
  steps, and summing every record would double count. HealthKit's statistics query
  prioritizes sources per overlapping sample; this importer approximates it per local
  day: total each ``sourceName`` separately (records crossing midnight are split
  proportionally by time) and keep the largest source total for that day.
- Sleep (``HKCategoryTypeIdentifierSleepAnalysis``, asleep values only; InBed and
  Awake are ignored): the union of asleep intervals across all sources, clipped to
  each local day. Sessions merge asleep intervals whose gap is at most 30 minutes,
  the same rule as the iOS HealthKit bridge (``groupSleep``).
- Workouts (``<Workout>``): per local day the union of workout wall-clock intervals,
  plus one session per workout with ``exercise_type`` = Apple's
  ``HKWorkoutActivityType`` raw value (unknown names map to ``other`` = 3000).

Everything is processed on the device; nothing is uploaded.
"""

from __future__ import annotations

import os
import zipfile
from collections.abc import Callable, Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta, timezone as fixed_offset
from pathlib import Path
from typing import BinaryIO, Literal
from xml.etree.ElementTree import ParseError, XMLPullParser
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .history_store import RETENTION_DAYS
from .sleep_features import _midnight


DAY = timedelta(days=1)
SLEEP_GAP = timedelta(minutes=30)
CHUNK = 1 << 20
PROLOGUE_LIMIT = 4 << 20
PROGRESS_EVERY = 25_000
DEFAULT_TIMEZONE = "Europe/Budapest"

STEP_TYPE = "HKQuantityTypeIdentifierStepCount"
SLEEP_TYPE = "HKCategoryTypeIdentifierSleepAnalysis"
ASLEEP_VALUES = frozenset({
    "HKCategoryValueSleepAnalysisAsleep",
    "HKCategoryValueSleepAnalysisAsleepUnspecified",
    "HKCategoryValueSleepAnalysisAsleepCore",
    "HKCategoryValueSleepAnalysisAsleepDeep",
    "HKCategoryValueSleepAnalysisAsleepREM",
})

# Apple's documented HKWorkoutActivityType raw values (HealthKit SDK, HKWorkout.h).
WORKOUT_OTHER = 3000
WORKOUT_ACTIVITY_TYPES: dict[str, int] = {
    "AmericanFootball": 1, "Archery": 2, "AustralianFootball": 3, "Badminton": 4, "Baseball": 5,
    "Basketball": 6, "Bowling": 7, "Boxing": 8, "Climbing": 9, "Cricket": 10, "CrossTraining": 11,
    "Curling": 12, "Cycling": 13, "Dance": 14, "DanceInspiredTraining": 15, "Elliptical": 16,
    "EquestrianSports": 17, "Fencing": 18, "Fishing": 19, "FunctionalStrengthTraining": 20, "Golf": 21,
    "Gymnastics": 22, "Handball": 23, "Hiking": 24, "Hockey": 25, "Hunting": 26, "Lacrosse": 27,
    "MartialArts": 28, "MindAndBody": 29, "MixedMetabolicCardioTraining": 30, "PaddleSports": 31,
    "Play": 32, "PreparationAndRecovery": 33, "Racquetball": 34, "Rowing": 35, "Rugby": 36,
    "Running": 37, "Sailing": 38, "SkatingSports": 39, "SnowSports": 40, "Soccer": 41, "Softball": 42,
    "Squash": 43, "StairClimbing": 44, "SurfingSports": 45, "Swimming": 46, "TableTennis": 47,
    "Tennis": 48, "TrackAndField": 49, "TraditionalStrengthTraining": 50, "Volleyball": 51,
    "Walking": 52, "WaterFitness": 53, "WaterPolo": 54, "WaterSports": 55, "Wrestling": 56, "Yoga": 57,
    "Barre": 58, "CoreTraining": 59, "CrossCountrySkiing": 60, "DownhillSkiing": 61, "Flexibility": 62,
    "HighIntensityIntervalTraining": 63, "JumpRope": 64, "Kickboxing": 65, "Pilates": 66,
    "Snowboarding": 67, "Stairs": 68, "StepTraining": 69, "WheelchairWalkPace": 70,
    "WheelchairRunPace": 71, "TaiChi": 72, "MixedCardio": 73, "HandCycling": 74, "DiscSports": 75,
    "FitnessGaming": 76, "CardioDance": 77, "SocialDance": 78, "Pickleball": 79, "Cooldown": 80,
    "SwimBikeRun": 82, "Transition": 83, "UnderwaterDiving": 84, "Other": WORKOUT_OTHER,
}

ErrorCode = Literal["not_export", "no_health_xml", "malformed", "no_recent_data"]


class AppleHealthExportError(ValueError):
    """A user-facing import failure; ``code`` selects the message."""

    def __init__(self, code: ErrorCode):
        super().__init__(code)
        self.code: ErrorCode = code


@dataclass(frozen=True, slots=True)
class ExportSession:
    start: datetime  # UTC, whole seconds
    end: datetime
    exercise_type: int | None = None


@dataclass(frozen=True, slots=True)
class ExportSummary:
    timezone: str
    first_day: date | None
    last_day: date | None
    days_covered: int
    step_days: int
    sleep_days: int
    exercise_days: int
    sleep_sessions: int
    workouts: int
    records_scanned: int
    exported_at: datetime | None


@dataclass(frozen=True, slots=True)
class ParsedExport:
    timezone: str
    today: date
    window_start: date
    exported_at: datetime | None
    records_scanned: int
    xml_name: str
    steps: dict[date, int] = field(repr=False)
    sleep: dict[date, int] = field(repr=False)
    exercise: dict[date, int] = field(repr=False)
    sleep_sessions: tuple[ExportSession, ...] = field(repr=False)
    workouts: tuple[ExportSession, ...] = field(repr=False)

    @property
    def summary(self) -> ExportSummary:
        days = set(self.steps) | set(self.sleep) | set(self.exercise)
        return ExportSummary(
            self.timezone, min(days, default=None), max(days, default=None), len(days),
            len(self.steps), len(self.sleep), len(self.exercise), len(self.sleep_sessions), len(self.workouts),
            self.records_scanned, self.exported_at,
        )


def device_timezone_name(default: str = DEFAULT_TIMEZONE) -> str:
    """Best-effort IANA name of the device zone (TZ, then /etc/localtime), else ``default``."""
    candidates = [os.environ.get("TZ", "").lstrip(":")]
    try:
        target = os.path.realpath("/etc/localtime")
        if "zoneinfo/" in target:
            candidates.append(target.split("zoneinfo/", 1)[1])
    except OSError:
        pass
    for name in candidates:
        if name and "/" in name:
            try:
                ZoneInfo(name)
                return name
            except (ZoneInfoNotFoundError, ValueError):
                continue
    return default


def parse_apple_health_export(
    source: str | Path, *, timezone: str | None = None, today: date | None = None,
    on_progress: Callable[[int], None] | None = None,
) -> ParsedExport:
    """Parse ``export.zip`` or a bare ``export.xml`` into per-day values and sessions.

    ``timezone`` is the IANA zone whose local days are used (default: the device
    zone). ``today`` defaults to the current date in that zone; only the dates
    ``today - RETENTION_DAYS`` through ``today`` are kept. ``on_progress`` receives
    the number of top-level records scanned so far.
    """
    zone_name = timezone or device_timezone_name()
    try:
        zone = ZoneInfo(zone_name)
    except (ZoneInfoNotFoundError, ValueError):
        raise ValueError("Unknown time zone") from None
    today = today or datetime.now(zone).date()
    collector = _Collector(zone, today)
    with _open_export(Path(source)) as (stream, xml_name):
        scanned, exported_at = _scan(stream, collector, on_progress)
    parsed = collector.finish(zone_name, exported_at, scanned, xml_name)
    if not (parsed.steps or parsed.sleep or parsed.exercise):
        raise AppleHealthExportError("no_recent_data")
    return parsed


@contextmanager
def _open_export(path: Path) -> Iterator[tuple[BinaryIO, str]]:
    try:
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as archive:
                member = find_export_member(archive.infolist())
                if member is None:
                    raise AppleHealthExportError("no_health_xml")
                with archive.open(member) as stream:
                    yield stream, member.filename
            return
        with open(path, "rb") as stream:
            head = stream.read(512).lstrip(b"\xef\xbb\xbf \t\r\n")
            if not head.startswith(b"<"):
                raise AppleHealthExportError("not_export")
            stream.seek(0)
            yield stream, path.name
    except (zipfile.BadZipFile, zipfile.LargeZipFile, EOFError, NotImplementedError):
        raise AppleHealthExportError("malformed") from None
    except (FileNotFoundError, IsADirectoryError, PermissionError):
        raise AppleHealthExportError("not_export") from None


def find_export_member(members: Iterable[zipfile.ZipInfo]) -> zipfile.ZipInfo | None:
    """Pick the main export XML: the largest ``*.xml`` that is not ``export_cda.xml``.

    The name is localized on some iPhones, so it is not matched literally. macOS
    resource forks (``__MACOSX/``, ``._*``) are skipped.
    """
    candidates = []
    for info in members:
        name = info.filename.replace("\\", "/")
        base = name.rsplit("/", 1)[-1].lower()
        if (info.is_dir() or not base.endswith(".xml") or base == "export_cda.xml"
                or name.startswith("__MACOSX/") or base.startswith("._")):
            continue
        candidates.append(info)
    return max(candidates, key=lambda info: info.file_size, default=None)


def _strip_doctype(prologue: bytes) -> bytes | None:
    """Remove the ``<!DOCTYPE ...>`` block, or return None if it is not complete yet."""
    begin = prologue.find(b"<!DOCTYPE")
    if begin < 0:
        return prologue if _past_prologue(prologue) else None
    bracket = prologue.find(b"[", begin)
    close = prologue.find(b">", begin)
    if close < 0:
        return None
    if 0 <= bracket < close:
        end = prologue.find(b"]", bracket)
        while end >= 0:
            tail = prologue[end + 1:].lstrip()
            if tail.startswith(b">"):
                close = len(prologue) - len(tail)
                break
            end = prologue.find(b"]", end + 1)
        else:
            return None
    return prologue[:begin] + prologue[close + 1:]


def _past_prologue(data: bytes) -> bool:
    """True once the first element start tag is visible (so no DOCTYPE follows)."""
    index = data.find(b"<")
    while index >= 0 and index + 1 < len(data):
        marker = data[index + 1:index + 2]
        if marker not in (b"?", b"!"):
            return True
        index = data.find(b"<", index + 1)
    return False


def _chunks(stream: BinaryIO) -> Iterator[bytes]:
    prologue = b""
    while True:
        chunk = stream.read(CHUNK)
        if not chunk:
            if prologue:
                yield prologue
            return
        prologue += chunk
        stripped = _strip_doctype(prologue)
        if stripped is not None:
            yield stripped
            break
        if len(prologue) > PROLOGUE_LIMIT:
            # Unusual prologue: let expat read it (it never resolves external entities).
            yield prologue
            break
    while chunk := stream.read(CHUNK):
        yield chunk


def _scan(
    stream: BinaryIO, collector: "_Collector", on_progress: Callable[[int], None] | None,
) -> tuple[int, datetime | None]:
    parser = XMLPullParser(events=("start", "end"))
    root = None
    depth = 0
    scanned = 0
    exported_at = None
    try:
        for chunk in _chunks(stream):
            parser.feed(chunk)
            for event, element in parser.read_events():
                if event == "start":
                    depth += 1
                    if root is None:
                        root = element
                        if element.tag != "HealthData":
                            raise AppleHealthExportError("no_health_xml")
                    continue
                depth -= 1
                if depth != 1:
                    continue
                tag = element.tag
                if tag == "Record":
                    collector.record(element.attrib)
                elif tag == "Workout":
                    collector.workout(element.attrib)
                elif tag == "ExportDate":
                    exported_at = _parse_instant(element.get("value", ""))
                scanned += 1
                element.clear()
                root.clear()  # drop the finished child so memory stays flat
                if on_progress is not None and scanned % PROGRESS_EVERY == 0:
                    on_progress(scanned)
        parser.close()
    except ParseError:
        raise AppleHealthExportError("malformed" if root is not None else "not_export") from None
    if root is None:
        raise AppleHealthExportError("not_export")
    if on_progress is not None:
        on_progress(scanned)
    return scanned, exported_at


_OFFSETS: dict[str, fixed_offset] = {}


def _parse_instant(text: str) -> datetime | None:
    """Parse ``2026-11-01 08:00:00 +0100`` (fast path) or an ISO 8601 variant."""
    try:
        if len(text) == 25 and text[19] == " ":
            zone = _OFFSETS.get(text[20:])
            if zone is None:
                sign = -1 if text[20] == "-" else 1
                zone = fixed_offset(sign * timedelta(hours=int(text[21:23]), minutes=int(text[23:25])))
                _OFFSETS[text[20:]] = zone
            return datetime(
                int(text[0:4]), int(text[5:7]), int(text[8:10]),
                int(text[11:13]), int(text[14:16]), int(text[17:19]), tzinfo=zone,
            )
        value = datetime.fromisoformat(text.replace(" +", "+").replace(" -", "-"))
        return value if value.utcoffset() is not None else None
    except (ValueError, TypeError, IndexError):
        return None


class _Collector:
    """Accumulate the kept records with local-day arithmetic in one zone."""

    def __init__(self, zone: ZoneInfo, today: date):
        self.zone = zone
        self.today = today
        self.window_start = today - RETENTION_DAYS * DAY
        self._midnights: dict[date, datetime] = {}
        self.lower = self.midnight(self.window_start)
        self.upper = self.midnight(today + DAY)
        # Records are dated in many offsets; a two-day string margin is a cheap prefilter.
        self._prefilter = (self.window_start - 2 * DAY).isoformat()
        self._steps: dict[tuple[date, str], float] = {}
        self._sleep: list[tuple[datetime, datetime]] = []
        self._workouts: list[tuple[datetime, datetime, int]] = []

    def midnight(self, day: date) -> datetime:
        value = self._midnights.get(day)
        if value is None:
            value = self._midnights[day] = _midnight(day, self.zone)
        return value

    def _interval(self, attrib) -> tuple[datetime, datetime] | None:
        end_text = attrib.get("endDate", "")
        if end_text[:10] < self._prefilter:
            return None
        start, end = _parse_instant(attrib.get("startDate", "")), _parse_instant(end_text)
        if start is None or end is None or end < start or end <= self.lower or start >= self.upper:
            return None
        return start.astimezone(UTC), end.astimezone(UTC)

    def record(self, attrib) -> None:
        kind = attrib.get("type")
        if kind == STEP_TYPE:
            interval = self._interval(attrib)
            if interval is None:
                return
            try:
                value = float(attrib.get("value", ""))
            except ValueError:
                return
            if value >= 0 and value == value and value != float("inf"):
                self._add_steps(*interval, value, attrib.get("sourceName") or "?")
        elif kind == SLEEP_TYPE and attrib.get("value") in ASLEEP_VALUES:
            interval = self._interval(attrib)
            if interval is not None and interval[1] > interval[0]:
                self._sleep.append(interval)

    def workout(self, attrib) -> None:
        interval = self._interval(attrib)
        if interval is None or interval[1] <= interval[0]:
            return
        name = attrib.get("workoutActivityType", "")
        code = WORKOUT_ACTIVITY_TYPES.get(name.removeprefix("HKWorkoutActivityType"), WORKOUT_OTHER)
        self._workouts.append((*interval, code))

    def _local_day(self, instant: datetime) -> date:
        return instant.astimezone(self.zone).date()

    def _add_steps(self, start: datetime, end: datetime, value: float, source: str) -> None:
        day = self._local_day(start)
        boundary = self.midnight(day + DAY)
        if end <= boundary or end == start:
            self._credit(day, source, value)
            return
        total = (end - start).total_seconds()
        cursor = start
        while cursor < end:
            boundary = self.midnight(day + DAY)
            piece_end = min(end, boundary)
            self._credit(day, source, value * (piece_end - cursor).total_seconds() / total)
            cursor, day = piece_end, day + DAY

    def _credit(self, day: date, source: str, value: float) -> None:
        if self.window_start <= day <= self.today:
            key = (day, source)
            self._steps[key] = self._steps.get(key, 0.0) + value

    def _daily_union(self, intervals: list[tuple[datetime, datetime]]) -> dict[date, int]:
        totals: dict[date, timedelta] = {}
        for start, end in _merge(intervals, timedelta(0)):
            day = self._local_day(start)
            cursor = start
            while cursor < end:
                piece_end = min(end, self.midnight(day + DAY))
                if self.window_start <= day <= self.today and piece_end > cursor:
                    totals[day] = totals.get(day, timedelta(0)) + (piece_end - cursor)
                cursor, day = piece_end, day + DAY
        return {day: elapsed // timedelta(seconds=1) for day, elapsed in sorted(totals.items())}

    def finish(self, zone_name: str, exported_at: datetime | None, scanned: int, xml_name: str) -> ParsedExport:
        best: dict[date, float] = {}
        for (day, _source), value in self._steps.items():
            best[day] = max(best.get(day, 0.0), value)
        steps = {day: int(round(value)) for day, value in sorted(best.items())}
        sleep_sessions = tuple(
            ExportSession(_whole(start), _whole(end)) for start, end in _merge(self._sleep, SLEEP_GAP)
            if _whole(end) > _whole(start)
        )
        workouts = tuple(
            ExportSession(_whole(start), _whole(end), code)
            for start, end, code in sorted(self._workouts) if _whole(end) > _whole(start)
        )
        return ParsedExport(
            zone_name, self.today, self.window_start, exported_at, scanned, xml_name,
            steps, self._daily_union(self._sleep),
            self._daily_union([(start, end) for start, end, _ in self._workouts]),
            sleep_sessions, workouts,
        )


def _merge(intervals: Iterable[tuple[datetime, datetime]], gap: timedelta) -> list[tuple[datetime, datetime]]:
    """Merge sorted intervals that overlap or are at most ``gap`` apart (Swift ``groupSleep``)."""
    merged: list[tuple[datetime, datetime]] = []
    for start, end in sorted(intervals):
        if merged and start <= merged[-1][1] + gap:
            if end > merged[-1][1]:
                merged[-1] = (merged[-1][0], end)
        else:
            merged.append((start, end))
    return merged


def _whole(instant: datetime) -> datetime:
    return instant.replace(microsecond=0)
