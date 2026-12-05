"""Live Google Calendar API v3 provider (read-only OAuth).

Google client libraries are imported lazily so offline/mock mode works with zero
third-party dependencies installed. When live mode is invoked without those
packages, a clear error points to ``requirements.txt``.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Optional, Sequence

if __package__ and __package__.startswith("Attila."):
    from Attila.shared.models import CalendarEvent
else:
    try:
        from shared.models import CalendarEvent
    except ImportError:
        from Attila.shared.models import CalendarEvent

from .parser import parse_google_events_payload
from .tz_utils import ensure_budapest_dt, get_budapest_tz

SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]
DEFAULT_TIMEOUT_SECONDS = 15
REQUIREMENTS_PATH = Path(__file__).resolve().parent / "requirements.txt"


def _load_google_libs() -> dict[str, Any]:
    """Lazily import optional Google Calendar OAuth & API packages."""
    try:
        import google_auth_httplib2
        import httplib2
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
    except ImportError as exc:
        raise RuntimeError(
            "Live Google Calendar sync requires optional Google API packages "
            "that are not installed yet.\n"
            f"Install them with:\n  pip install -r \"{REQUIREMENTS_PATH}\"\n"
            "Or continue using MockCalendarProvider for offline development."
        ) from exc

    return {
        "google_auth_httplib2": google_auth_httplib2,
        "httplib2": httplib2,
        "Request": Request,
        "Credentials": Credentials,
        "InstalledAppFlow": InstalledAppFlow,
        "build": build,
    }


class GoogleCalendarProvider:
    """Read-only Google Calendar API v3 provider implementing ``CalendarProvider``."""

    def __init__(
        self,
        credentials_path: Path | str = "credentials.json",
        token_path: Path | str = "token.json",
        timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
    ) -> None:
        self.credentials_path = Path(credentials_path)
        self.token_path = Path(token_path)
        self.timeout_seconds = timeout_seconds
        self._service: Any = None

    def _get_service(self) -> Any:
        """Authenticate via desktop OAuth flow (or cached token) and build service."""
        if self._service is not None:
            return self._service

        libs = _load_google_libs()
        Credentials = libs["Credentials"]
        Request = libs["Request"]
        InstalledAppFlow = libs["InstalledAppFlow"]
        httplib2 = libs["httplib2"]
        google_auth_httplib2 = libs["google_auth_httplib2"]
        build = libs["build"]

        creds = None
        if self.token_path.exists():
            creds = Credentials.from_authorized_user_file(str(self.token_path), SCOPES)

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                if not self.credentials_path.exists():
                    raise FileNotFoundError(
                        f"Google OAuth credentials file not found at: "
                        f"{self.credentials_path}\n"
                        "Download Desktop OAuth client credentials from Google Cloud "
                        "Console (keep gitignored) or use MockCalendarProvider."
                    )
                flow = InstalledAppFlow.from_client_secrets_file(
                    str(self.credentials_path), SCOPES
                )
                creds = flow.run_local_server(port=0)

            self.token_path.write_text(creds.to_json(), encoding="utf-8")

        http = httplib2.Http(timeout=self.timeout_seconds)
        authorized_http = google_auth_httplib2.AuthorizedHttp(creds, http=http)
        self._service = build(
            "calendar",
            "v3",
            http=authorized_http,
            cache_discovery=False,
        )
        return self._service

    def list_calendars(self) -> list[dict[str, Any]]:
        """Fetch all user calendars via ``calendarList().list()``."""
        service = self._get_service()
        calendars: list[dict[str, Any]] = []
        page_token: Optional[str] = None

        while True:
            response = (
                service.calendarList()
                .list(pageToken=page_token)
                .execute()
            )
            calendars.extend(response.get("items", []))
            page_token = response.get("nextPageToken")
            if not page_token:
                break

        return calendars

    def fetch_events(
        self,
        start: datetime,
        end: datetime,
        calendar_ids: Optional[Sequence[str]] = None,
    ) -> list[CalendarEvent]:
        """Fetch single-expanded events across selected calendars (incl. Neptun)."""
        service = self._get_service()
        tz = get_budapest_tz()
        range_start = ensure_budapest_dt(start, tz)
        range_end = ensure_budapest_dt(end, tz)

        calendars = self.list_calendars()
        cal_name_map = {
            str(cal["id"]): str(cal.get("summary") or cal["id"])
            for cal in calendars
            if "id" in cal
        }

        if calendar_ids is not None:
            target_ids = list(calendar_ids)
        else:
            target_ids = [
                str(cal["id"])
                for cal in calendars
                if "id" in cal
                and (
                    cal.get("selected", False)
                    or cal.get("primary", False)
                    or "neptun" in str(cal.get("summary", "")).lower()
                    or "neptun" in str(cal.get("id", "")).lower()
                )
            ]
            if not target_ids:
                target_ids = ["primary"]

        collected: list[CalendarEvent] = []
        time_min = range_start.isoformat()
        time_max = range_end.isoformat()

        for cal_id in target_ids:
            cal_name = cal_name_map.get(cal_id, cal_id)
            page_token: Optional[str] = None
            while True:
                payload = (
                    service.events()
                    .list(
                        calendarId=cal_id,
                        timeMin=time_min,
                        timeMax=time_max,
                        singleEvents=True,
                        orderBy="startTime",
                        pageToken=page_token,
                    )
                    .execute()
                )
                collected.extend(
                    parse_google_events_payload(
                        payload=payload,
                        calendar_id=cal_id,
                        calendar_name=cal_name,
                        tz=tz,
                    )
                )
                page_token = payload.get("nextPageToken")
                if not page_token:
                    break

        collected.sort(key=lambda ev: (ev.start, ev.end, ev.title))
        return collected
