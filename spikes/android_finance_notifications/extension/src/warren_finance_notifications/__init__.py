"""Local read-only feed for provisional synthetic finance observations."""

import flet as ft

from .contract import (
    ENVELOPE, ListenerStatus, Observation, ObservationFeed, ObservationPage, WireStatus,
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

    async def _state(self, method: str) -> ListenerStatus:
        try:
            return decode_status(await self._invoke_method(method, timeout=15))
        except (RuntimeError, ValueError, TimeoutError, TypeError):
            return ListenerStatus("error")


__all__ = ["FinanceNotifications", "ListenerStatus", "Observation", "ObservationFeed", "ObservationPage"]
