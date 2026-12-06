"""Minimalistic Android-ready Google/iCal calendar sync and SQLite cache."""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import closing, contextmanager
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone, tzinfo
from pathlib import Path
from typing import Any
from urllib.parse import quote
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx

GOOGLE_CALENDAR_API = "https://www.googleapis.com/calendar/v3"
REQUEST_TIMEOUT_SECONDS = 15.0


class CalendarError(RuntimeError):
    """Raised when calendar sync or parsing cannot complete."""


@dataclass(frozen=True)
class CalendarConfig:
    use_device_calendar: bool = False
    email: str = ""
    ics_url: str = ""
    access_token: str = ""
    file_name: str = ""

    @property
    def is_configured(self) -> bool:
        return bool(self.use_device_calendar or self.ics_url.strip() or self.access_token.strip() or self.file_name)

    @property
    def mode_label(self) -> str:
        if self.use_device_calendar:
            if self.email.strip():
                return f"Phone calendar ({self.email.strip()})"
            return "Phone calendar"
        if self.ics_url.strip():
            return "iCal link"
        if self.access_token.strip():
            return "Google token"
        if self.file_name:
            return self.file_name
        return "Not connected"


@dataclass(frozen=True)
class CalendarEvent:
    id: str
    title: str
    start: datetime
    end: datetime
    is_all_day: bool = False
    location: str = ""
    source: str = "google"

    @property
    def duration_minutes(self) -> int:
        return max(0, int((self.end - self.start).total_seconds() // 60))


@dataclass(frozen=True)
class FreeSlot:
    start: datetime
    end: datetime
    duration_minutes: int


class _BudapestFallbackTz(tzinfo):
    """Pure-stdlib EU CET/CEST fallback if tzdata is missing."""

    @staticmethod
    def _last_sunday(year: int, month: int) -> date:
        if month == 12:
            last = date(year, 12, 31)
        else:
            last = date(year, month + 1, 1) - timedelta(days=1)
        return last - timedelta(days=(last.weekday() + 1) % 7)

    def _is_dst(self, dt: datetime | None) -> bool:
        if dt is None:
            return False
        start = datetime.combine(self._last_sunday(dt.year, 3), time(2, 0))
        end = datetime.combine(self._last_sunday(dt.year, 10), time(3, 0))
        naive = dt.replace(tzinfo=None)
        return start <= naive < end

    def utcoffset(self, dt: datetime | None) -> timedelta:
        return timedelta(hours=2 if self._is_dst(dt) else 1)

    def dst(self, dt: datetime | None) -> timedelta:
        return timedelta(hours=1 if self._is_dst(dt) else 0)

    def tzname(self, dt: datetime | None) -> str:
        return "CEST" if self._is_dst(dt) else "CET"


def local_tz() -> tzinfo:
    try:
        return ZoneInfo("Europe/Budapest")
    except ZoneInfoNotFoundError:
        return _BudapestFallbackTz()


def _ensure_local(dt: datetime, tz: tzinfo | None = None) -> datetime:
    target = tz or local_tz()
    if dt.tzinfo is None:
        return dt.replace(tzinfo=target)
    return dt.astimezone(target)


def _unescape_ics(text: str) -> str:
    return (
        text.replace(r"\N", "\n")
        .replace(r"\n", "\n")
        .replace(r"\,", ",")
        .replace(r"\;", ";")
        .replace(r"\\", "\\")
    )


def _unfold_ics_lines(ics_text: str) -> list[str]:
    raw_lines = ics_text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    lines: list[str] = []
    for line in raw_lines:
        if line.startswith((" ", "\t")) and lines:
            lines[-1] += line[1:]
        else:
            lines.append(line)
    return lines


def _parse_ics_dt(raw_val: str, params: dict[str, str], tz: tzinfo) -> tuple[datetime, bool]:
    val = raw_val.strip()
    is_date = params.get("VALUE", "").upper() == "DATE" or (len(val) == 8 and val.isdigit())
    if is_date:
        d = date(int(val[0:4]), int(val[4:6]), int(val[6:8]))
        return datetime.combine(d, time(0, 0), tzinfo=tz), True

    if val.endswith("Z"):
        dt = datetime.strptime(val, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
        return dt.astimezone(tz), False

    dt = datetime.strptime(val[:15], "%Y%m%dT%H%M%S")
    tzid = params.get("TZID", "").strip()
    if tzid:
        try:
            return dt.replace(tzinfo=ZoneInfo(tzid)).astimezone(tz), False
        except ZoneInfoNotFoundError:
            pass
    return dt.replace(tzinfo=tz), False


def parse_ics_text(ics_text: str, *, source: str = "ical", tz: tzinfo | None = None) -> list[CalendarEvent]:
    """Parse RFC 5545 VEVENT entries into normalized ``CalendarEvent`` objects."""
    target_tz = tz or local_tz()
    events: list[CalendarEvent] = []
    in_event = False
    nested_depth = 0
    props: dict[str, tuple[str, dict[str, str]]] = {}

    for line in _unfold_ics_lines(ics_text):
        upper = line.strip().upper()
        if upper == "BEGIN:VEVENT":
            in_event = True
            nested_depth = 0
            props = {}
            continue
        if upper == "END:VEVENT" and in_event:
            in_event = False
            status_val = props.get("STATUS", ("", {}))[0].strip().upper()
            if status_val == "CANCELLED" or "DTSTART" not in props:
                continue
            try:
                start_dt, is_all_day = _parse_ics_dt(*props["DTSTART"], target_tz)
                if "DTEND" in props:
                    end_dt, _ = _parse_ics_dt(*props["DTEND"], target_tz)
                else:
                    end_dt = start_dt + (timedelta(days=1) if is_all_day else timedelta(hours=1))
            except ValueError:
                continue
            if end_dt <= start_dt:
                end_dt = start_dt + (timedelta(days=1) if is_all_day else timedelta(minutes=30))

            title = _unescape_ics(props.get("SUMMARY", ("Untitled event", {}))[0]).strip() or "Untitled event"
            location = _unescape_ics(props.get("LOCATION", ("", {}))[0]).strip()
            uid = props.get("UID", ("", {}))[0].strip() or f"{start_dt.isoformat()}:{title}"
            events.append(CalendarEvent(
                id=f"{source}:{uid}:{start_dt.isoformat()}",
                title=title,
                start=start_dt,
                end=end_dt,
                is_all_day=is_all_day,
                location=location,
                source=source,
            ))
            continue

        if not in_event:
            continue
        if upper.startswith("BEGIN:"):
            nested_depth += 1
            continue
        if upper.startswith("END:"):
            nested_depth = max(0, nested_depth - 1)
            continue
        if nested_depth > 0 or ":" not in line:
            continue

        head, value = line.split(":", 1)
        parts = head.split(";")
        key = parts[0].strip().upper()
        params: dict[str, str] = {}
        for part in parts[1:]:
            if "=" in part:
                k, v = part.split("=", 1)
                params[k.strip().upper()] = v.strip().strip('"')
        props[key] = (value, params)

    events.sort(key=lambda ev: (ev.start, ev.end, ev.title))
    return events


def _parse_google_iso(raw: str, tz: tzinfo) -> datetime:
    cleaned = raw.strip()
    if cleaned.endswith("Z"):
        cleaned = cleaned[:-1] + "+00:00"
    return _ensure_local(datetime.fromisoformat(cleaned), tz)


def parse_google_events_payload(
    payload: dict[str, Any],
    *,
    source: str = "google",
    tz: tzinfo | None = None,
) -> list[CalendarEvent]:
    """Parse Google Calendar API v3 ``events.list`` JSON items."""
    target_tz = tz or local_tz()
    events: list[CalendarEvent] = []
    for item in payload.get("items", []):
        if str(item.get("status", "")).lower() == "cancelled":
            continue
        start_obj = item.get("start") or {}
        end_obj = item.get("end") or {}
        if "dateTime" in start_obj:
            start_dt = _parse_google_iso(str(start_obj["dateTime"]), target_tz)
            end_dt = _parse_google_iso(str(end_obj.get("dateTime") or start_obj["dateTime"]), target_tz)
            is_all_day = False
        elif "date" in start_obj:
            sd = date.fromisoformat(str(start_obj["date"]))
            ed = date.fromisoformat(str(end_obj.get("date") or start_obj["date"]))
            if ed <= sd:
                ed = sd + timedelta(days=1)
            start_dt = datetime.combine(sd, time(0, 0), tzinfo=target_tz)
            end_dt = datetime.combine(ed, time(0, 0), tzinfo=target_tz)
            is_all_day = True
        else:
            continue

        title = str(item.get("summary") or "Untitled event").strip()
        uid = str(item.get("id") or f"{start_dt.isoformat()}:{title}")
        events.append(CalendarEvent(
            id=f"{source}:{uid}",
            title=title,
            start=start_dt,
            end=end_dt,
            is_all_day=is_all_day,
            location=str(item.get("location") or "").strip(),
            source=source,
        ))
    events.sort(key=lambda ev: (ev.start, ev.end, ev.title))
    return events


def fetch_ics_events(
    ics_url: str,
    *,
    timeout: float = REQUEST_TIMEOUT_SECONDS,
    transport: httpx.BaseTransport | None = None,
) -> list[CalendarEvent]:
    """Fetch and parse a remote ``https://`` / ``webcal://`` iCal URL."""
    url = ics_url.strip()
    if url.lower().startswith("webcal://"):
        url = "https://" + url[len("webcal://"):]
    if not re.match(r"^https?://", url, flags=re.IGNORECASE):
        raise CalendarError("Enter a valid https:// (or webcal://) iCal URL.")

    try:
        with httpx.Client(timeout=timeout, follow_redirects=True, transport=transport) as client:
            response = client.get(url, headers={"User-Agent": "Warren/0.1.5"})
            response.raise_for_status()
            text = response.content.decode("utf-8", errors="replace")
    except httpx.HTTPError as exc:
        raise CalendarError(f"Could not download calendar feed: {exc}") from exc

    if "BEGIN:VCALENDAR" not in text.upper():
        raise CalendarError("That link did not return a valid iCal (.ics) calendar.")
    source = "neptun" if "neptun" in url.lower() else "google"
    return parse_ics_text(text, source=source)


def fetch_google_token_events(
    access_token: str,
    start: datetime,
    end: datetime,
    *,
    timeout: float = REQUEST_TIMEOUT_SECONDS,
    transport: httpx.BaseTransport | None = None,
) -> list[CalendarEvent]:
    """Fetch events across selected Google Calendars using an OAuth Bearer token."""
    token = access_token.strip()
    if not token:
        raise CalendarError("Enter a Google OAuth access token.")
    tz = local_tz()
    time_min = _ensure_local(start, tz).isoformat()
    time_max = _ensure_local(end, tz).isoformat()
    headers = {"Authorization": f"Bearer {token}"}

    try:
        with httpx.Client(timeout=timeout, transport=transport) as client:
            cal_resp = client.get(f"{GOOGLE_CALENDAR_API}/users/me/calendarList", headers=headers)
            if cal_resp.status_code == 401:
                raise CalendarError("Google OAuth access token expired or invalid.")
            cal_resp.raise_for_status()
            calendars = cal_resp.json().get("items", [])
            cal_ids = [
                str(c["id"])
                for c in calendars
                if "id" in c and (c.get("selected") or c.get("primary") or "neptun" in str(c.get("summary", "")).lower())
            ] or ["primary"]

            collected: list[CalendarEvent] = []
            for cal_id in cal_ids:
                encoded = quote(cal_id, safe="")
                resp = client.get(
                    f"{GOOGLE_CALENDAR_API}/calendars/{encoded}/events",
                    headers=headers,
                    params={
                        "timeMin": time_min,
                        "timeMax": time_max,
                        "singleEvents": "true",
                        "orderBy": "startTime",
                        "maxResults": "250",
                    },
                )
                resp.raise_for_status()
                src = "neptun" if "neptun" in cal_id.lower() else "google"
                collected.extend(parse_google_events_payload(resp.json(), source=src, tz=tz))
    except CalendarError:
        raise
    except httpx.HTTPError as exc:
        raise CalendarError(f"Google Calendar request failed: {exc}") from exc

    collected.sort(key=lambda ev: (ev.start, ev.end, ev.title))
    return collected


class CalendarStore:
    """Local SQLite cache for synced calendar events (Android & desktop safe)."""

    def __init__(self, path: Path):
        self.path = path

    @contextmanager
    def _database(self) -> Iterator[sqlite3.Connection]:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS calendar_events (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    start_iso TEXT NOT NULL,
                    end_iso TEXT NOT NULL,
                    is_all_day INTEGER NOT NULL,
                    location TEXT NOT NULL DEFAULT '',
                    source TEXT NOT NULL DEFAULT 'google'
                )
            """)
            yield db

    def replace_events(self, events: Sequence[CalendarEvent]) -> int:
        tz = local_tz()
        rows = [
            (
                ev.id,
                ev.title,
                _ensure_local(ev.start, tz).isoformat(),
                _ensure_local(ev.end, tz).isoformat(),
                1 if ev.is_all_day else 0,
                ev.location,
                ev.source,
            )
            for ev in events
        ]
        with self._database() as db:
            db.execute("DELETE FROM calendar_events")
            db.executemany(
                """
                INSERT OR REPLACE INTO calendar_events (
                    id, title, start_iso, end_iso, is_all_day, location, source
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
        return len(rows)

    def load_events(self) -> list[CalendarEvent]:
        tz = local_tz()
        with self._database() as db:
            rows = db.execute(
                "SELECT id, title, start_iso, end_iso, is_all_day, location, source "
                "FROM calendar_events ORDER BY start_iso ASC"
            ).fetchall()
        events = [
            CalendarEvent(
                id=str(row[0]),
                title=str(row[1]),
                start=_parse_google_iso(str(row[2]), tz),
                end=_parse_google_iso(str(row[3]), tz),
                is_all_day=bool(row[4]),
                location=str(row[5] or ""),
                source=str(row[6] or "google"),
            )
            for row in rows
        ]
        events.sort(key=lambda ev: (ev.start, ev.end, ev.title))
        return events

    def clear(self) -> None:
        with self._database() as db:
            db.execute("DELETE FROM calendar_events")


def compute_free_slots(
    day_events: Sequence[CalendarEvent],
    day: date,
    *,
    waking_start_hour: int = 8,
    waking_end_hour: int = 22,
    min_minutes: int = 45,
) -> list[FreeSlot]:
    """Compute unoccupied waking-hours gaps on ``day`` (ignoring all-day reminders)."""
    tz = local_tz()
    win_start = datetime.combine(day, time(waking_start_hour, 0), tzinfo=tz)
    win_end = datetime.combine(day, time(waking_end_hour, 0), tzinfo=tz)

    busy: list[tuple[datetime, datetime]] = []
    for ev in day_events:
        if ev.is_all_day:
            continue
        s = max(_ensure_local(ev.start, tz), win_start)
        e = min(_ensure_local(ev.end, tz), win_end)
        if e > s:
            busy.append((s, e))

    busy.sort()
    merged: list[tuple[datetime, datetime]] = []
    for s, e in busy:
        if merged and s <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))
        else:
            merged.append((s, e))

    slots: list[FreeSlot] = []
    cursor = win_start
    for s, e in merged:
        if s > cursor:
            mins = int((s - cursor).total_seconds() // 60)
            if mins >= min_minutes:
                slots.append(FreeSlot(cursor, s, mins))
        cursor = max(cursor, e)
    if win_end > cursor:
        mins = int((win_end - cursor).total_seconds() // 60)
        if mins >= min_minutes:
            slots.append(FreeSlot(cursor, win_end, mins))
    return slots


def parse_device_calendar_payload(
    payload: dict[str, Any],
    *,
    account_email: str = "",
    tz: tzinfo | None = None,
) -> tuple[list[CalendarEvent], list[str]]:
    """Convert Android/iOS ``DeviceCalendar.read_events()`` response into ``CalendarEvent`` rows."""
    status = str(payload.get("status") or "")
    if status == "denied":
        raise CalendarError("Calendar permission denied. Allow calendar access to sync.")
    if status == "unavailable":
        raise CalendarError("Phone calendar access is only available in the phone app.")
    if status != "ok":
        msg = str(payload.get("message") or "Could not read phone calendar.")
        raise CalendarError(msg)

    target_tz = tz or local_tz()
    email_filter = account_email.strip().lower()
    calendars = [str(c).strip() for c in (payload.get("calendars") or []) if str(c).strip()]
    events: list[CalendarEvent] = []
    for item in payload.get("events") or []:
        if not isinstance(item, dict):
            continue
        cal_name = str(item.get("calendar_name") or "").strip()
        acct_name = str(item.get("account_name") or "").strip()
        if email_filter and email_filter != acct_name.lower():
            continue
        try:
            start_ms = int(item["start_ms"])
            end_ms = int(item.get("end_ms") or (start_ms + 3600_000))
        except (KeyError, TypeError, ValueError):
            continue

        is_all_day = bool(item.get("is_all_day", False))
        if is_all_day:
            # Android CalendarContract (and our iOS EventKit bridge) emit all-day BEGIN/END as UTC midnight boundaries.
            start_date = datetime.fromtimestamp(start_ms / 1000.0, tz=timezone.utc).date()
            end_date = datetime.fromtimestamp(end_ms / 1000.0, tz=timezone.utc).date()
            if end_date <= start_date:
                end_date = start_date + timedelta(days=1)
            start_dt = datetime.combine(start_date, time(0, 0), tzinfo=target_tz)
            end_dt = datetime.combine(end_date, time(0, 0), tzinfo=target_tz)
        else:
            start_dt = datetime.fromtimestamp(start_ms / 1000.0, tz=timezone.utc).astimezone(target_tz)
            end_dt = datetime.fromtimestamp(end_ms / 1000.0, tz=timezone.utc).astimezone(target_tz)
            if end_dt <= start_dt:
                end_dt = start_dt + timedelta(minutes=30)

        src = "neptun" if "neptun" in cal_name.lower() else "phone"
        title = str(item.get("title") or "Untitled event").strip() or "Untitled event"
        uid = str(item.get("id") or f"device:{start_ms}:{title}")
        events.append(CalendarEvent(
            id=uid,
            title=title,
            start=start_dt,
            end=end_dt,
            is_all_day=is_all_day,
            location=str(item.get("location") or "").strip(),
            source=src,
        ))

    events.sort(key=lambda ev: (ev.start, ev.end, ev.title))
    return events, calendars


def sync_calendar(
    config: CalendarConfig,
    store: CalendarStore,
    *,
    days_back: int = 14,
    days_ahead: int = 45,
    transport: httpx.BaseTransport | None = None,
) -> list[CalendarEvent]:
    """Pull events from the configured source and store them in SQLite."""
    tz = local_tz()
    now = datetime.now(tz)
    range_start = datetime.combine(now.date() - timedelta(days=days_back), time(0, 0), tzinfo=tz)
    range_end = datetime.combine(now.date() + timedelta(days=days_ahead), time(23, 59, 59), tzinfo=tz)

    if config.ics_url.strip():
        events = fetch_ics_events(config.ics_url, transport=transport)
    elif config.access_token.strip():
        events = fetch_google_token_events(config.access_token, range_start, range_end, transport=transport)
    else:
        raise CalendarError("Set your calendar link or access token in Profile first.")

    store.replace_events(events)
    return events
