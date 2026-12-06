"""Minimalistic read-only Android/iOS Device Calendar Flet service for Warren."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

import flet as ft


@ft.control("WarrenDeviceCalendar")
class DeviceCalendar(ft.Service):
    """One-tap local device calendar reader (Android CalendarContract / iOS EventKit)."""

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
        """Open the native calendar permission dialog."""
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
        account_email: str | None = None,
    ) -> dict[str, Any]:
        """Query expanded calendar instances on the device (optionally filtered by account email)."""
        now = datetime.now(timezone.utc)
        start_ms = int((now - timedelta(days=days_back)).timestamp() * 1000)
        end_ms = int((now + timedelta(days=days_ahead)).timestamp() * 1000)
        args: dict[str, Any] = {"start_ms": start_ms, "end_ms": end_ms}
        cleaned_email = (account_email or "").strip()
        if cleaned_email:
            args["account_email"] = cleaned_email
        try:
            resp = await self._invoke_method(
                "readEvents",
                args,
                timeout=30,
            )
            if isinstance(resp, dict):
                return resp
        except Exception as exc:
            return {"status": "error", "message": str(exc)}
        return {"status": "unavailable"}
