"""Local read-only feed for provisional finance observations."""

import flet as ft

from .contract import (
    ENVELOPE, REAL_PACKAGES, ListenerStatus, Observation, ObservationFeed, ObservationPage, RealSource, WireStatus,
    decode_page, decode_status, page_arguments, response_status,
)


@ft.control("WarrenFinanceNotifications")
class FinanceNotifications(ft.Service):
    """One Flet service per host page. Native capture does not depend on it."""

    async def status(self) -> ListenerStatus:
        return await self._state("status")

    async def enable_synthetic(self) -> ListenerStatus:
        """Record app consent, to be called only after an explicit user action."""
        return await self._state("enableSynthetic")

    async def clear_and_disconnect(self) -> ListenerStatus:
        """Clear and disable the local staging cache after explicit UI confirmation."""
        return await self._state("clearAndDisconnect")

    async def open_notification_access_settings(self) -> WireStatus:
        """Open Android settings on a user action; the user grants access there."""
        try:
            payload = await self._invoke_method("openNotificationAccessSettings", timeout=15)
            status = response_status(payload)
            return status if set(payload) == ENVELOPE else "error"
        except (RuntimeError, ValueError, TimeoutError, TypeError):
            return "error"

    async def read_observations(self, *, limit: int = 20, before_id: int | None = None) -> ObservationPage:
        args = page_arguments(limit, before_id)
        try:
            payload = await self._invoke_method("readObservations", args, timeout=15)
            return decode_page(payload, limit=limit, before_id=before_id)
        except (RuntimeError, ValueError, TimeoutError, TypeError):
            return ObservationPage("error")

    async def real_status(self, source: RealSource) -> ListenerStatus:
        if source not in REAL_PACKAGES:
            raise ValueError("Invalid pilot source")
        return await self._state("realStatus", source)

    async def start_pilot(self, *sources: RealSource) -> WireStatus:
        """Start a 15-minute window only after explicit consent for every selected source."""
        if not sources or len(set(sources)) != len(sources) or any(source not in REAL_PACKAGES for source in sources):
            raise ValueError("Choose one or both pilot sources")
        return await self._pilot_command("startPilot", {"sources": list(sources)})

    async def stop_pilot(self, source: RealSource | None = None, *, clear: bool = False) -> WireStatus:
        """Stop all or one source. Obtain separate confirmation before passing clear=True."""
        if source is not None and source not in REAL_PACKAGES:
            raise ValueError("Invalid pilot source")
        return await self._pilot_command("clearPilot" if clear else "stopPilot", {"source": source})

    async def read_real_observations(
        self, source: RealSource, *, limit: int = 20, before_id: int | None = None,
    ) -> ObservationPage:
        if source not in REAL_PACKAGES:
            raise ValueError("Invalid pilot source")
        args = {**page_arguments(limit, before_id), "source": source}
        try:
            payload = await self._invoke_method("readRealObservations", args, timeout=15)
            return decode_page(payload, limit=limit, before_id=before_id, source=source)
        except (RuntimeError, ValueError, TimeoutError, TypeError):
            return ObservationPage("error")

    async def _pilot_command(self, method: str, args: dict[str, object]) -> WireStatus:
        try:
            payload = await self._invoke_method(method, args, timeout=15)
            status = response_status(payload)
            return status if set(payload) == ENVELOPE else "error"
        except (RuntimeError, ValueError, TimeoutError, TypeError):
            return "error"

    async def _state(self, method: str, source: RealSource | None = None) -> ListenerStatus:
        try:
            if source is None:
                return decode_status(await self._invoke_method(method, timeout=15))
            return decode_status(await self._invoke_method(method, {"source": source}, timeout=15), source=source)
        except (RuntimeError, ValueError, TimeoutError, TypeError):
            return ListenerStatus("error")


__all__ = ["FinanceNotifications", "ListenerStatus", "Observation", "ObservationFeed", "ObservationPage", "RealSource"]
