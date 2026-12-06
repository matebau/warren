"""Minimalistic read-only Android Device Calendar Flet service for Warren."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import flet as ft


@ft.control("WarrenDeviceCalendar")
class DeviceCalendar(ft.Service):
    """One-tap local Android CalendarContract reader (READ_CALENDAR)."""

    async def permission_status(self) -> str:
        """Return ``'granted'``, ``'denied'``, ``'unavailable'``, or ``'error'``."""
        try:
            resp = await self._invoke_method("permissionStatus", timeout=15)
            if isinstance(resp, dict) and isinstance(resp.get("status"), str):
                return resp["status"]
        except Exception:
            pass
        return "unavailable"

    async def request_permission(self) -> str:
        """Open Android's native READ_CALENDAR permission dialog."""
        try:
            resp = await self._invoke_method("requestPermission", timeout=120)
            if isinstance(resp, dict) and isinstance(resp.get("status"), str):
                return resp["status"]
        except Exception:
            pass
        return "unavailable"

    async def read_events(
        self,
        *,
        days_back: int = 14,
        days_ahead: int = 45,
    ) -> dict[str, Any]:
        """Query expanded calendar instances on the Android device."""
        now = datetime.now(timezone.utc)
        start_ms = int((now - timedelta(days=days_back)).timestamp() * 1000)
        end_ms = int((now + timedelta(days=days_ahead)).timestamp() * 1000)
        try:
            resp = await self._invoke_method(
                "readEvents",
                {"start_ms": start_ms, "end_ms": end_ms},
                timeout=30,
            )
            if isinstance(resp, dict):
                return resp
        except Exception as exc:
            return {"status": "error", "message": str(exc)}
        return {"status": "unavailable"}
