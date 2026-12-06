"""Bounded async composition of documented statement and notification APIs."""

import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from datetime import UTC, date, datetime
from typing import Protocol
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from statement_import import ImportBatch, ObservationPage as StatementPage, Scope, StatementObservation
from warren_finance_notifications import ListenerStatus, Observation, ObservationPage
from warren_finance_notifications.contract import CURRENCIES, SYNTHETIC_PACKAGE

from .models import LedgerView, NotificationEvidence, SourceCoverage, SourceKind, SourcePermissions
from .reconcile import reconcile


DEMO_SCOPE = Scope("synthetic", "demo")
REVOLUT_SCOPE = Scope("personal", "revolut")
PAGE_SIZE = 100
MAX_SOURCE_ROWS = 5_000
_PAGE_STATUSES = {"denied", "unavailable", "error"}


class StatementFeed(Protocol):
    def list_import_batches(self, scope: Scope) -> tuple[ImportBatch, ...]: ...

    def read_statement_observations(
        self, scope: Scope, *, start_date: date, end_date: date, before_id: int | None,
        limit: int, known_by: datetime | None,
    ) -> StatementPage: ...


class NotificationFeed(Protocol):
    async def status(self) -> ListenerStatus: ...

    async def read_observations(self, *, limit: int, before_id: int | None) -> ObservationPage: ...


@dataclass(frozen=True, slots=True)
class _SourceRead[Row, Marker]:
    coverage: SourceCoverage
    rows: tuple[Row, ...] = ()
    marker: Marker | None = None


class FinancialLedger:
    """One coordinator per host. Every refresh re-reads both sources."""

    def __init__(
        self, statements: StatementFeed, notifications: NotificationFeed | None = None, *,
        map_demo_notifications: bool = False, max_source_rows: int = MAX_SOURCE_ROWS,
    ) -> None:
        if type(max_source_rows) is not int or not 1 <= max_source_rows <= MAX_SOURCE_ROWS:
            raise ValueError("invalid_source_limit")
        self._statements = statements
        self._notifications = notifications
        self._map_demo_notifications = map_demo_notifications is True
        self._max_rows = max_source_rows
        self._statement_revision = 0
        self._live_revision = 0

    def invalidate(self, *, statement: bool = True, notification: bool = True) -> None:
        """Discard in-flight source work on clear, revoke, expiry or host lifecycle change."""
        if statement:
            self._statement_revision += 1
        if notification:
            self._live_revision += 1

    async def read_view(
        self, scope: Scope, *, start_date: date, end_date: date, timezone: str,
        permissions: SourcePermissions, known_by: datetime | None = None, currency: str | None = None,
    ) -> LedgerView:
        if scope not in (DEMO_SCOPE, REVOLUT_SCOPE):
            raise ValueError("unsupported_ledger_scope")
        if not isinstance(permissions, SourcePermissions):
            raise ValueError("invalid_source_permissions")
        if type(start_date) is not date or type(end_date) is not date or start_date >= end_date:
            raise ValueError("invalid_date_range")
        if currency is not None and (not isinstance(currency, str) or currency not in CURRENCIES):
            raise ValueError("unsupported_currency")
        try:
            zone = ZoneInfo(timezone)
        except (TypeError, ValueError, ZoneInfoNotFoundError):
            raise ValueError("invalid_timezone") from None
        known_by = _utc_cutoff(known_by)
        live_until = _utc_cutoff(permissions.live_until)
        statement_revision, live_revision = self._statement_revision, self._live_revision

        # Give boundary matches one day of context. Display only canonical dates in the requested interval.
        lower = date.fromordinal(max(date.min.toordinal(), start_date.toordinal() - 1))
        upper = date.fromordinal(min(date.max.toordinal(), end_date.toordinal() + 1))
        statements, notifications = await asyncio.gather(
            self._read_statements(scope, permissions.statement is True, timezone, lower, upper, known_by),
            self._read_notifications(scope == DEMO_SCOPE and permissions.synthetic_notifications is True, live_until, known_by),
        )
        live = tuple(
            NotificationEvidence("fixture", scope if self._map_demo_notifications else None, row, self._map_demo_notifications)
            for row in notifications.rows
            if lower <= (row.transaction_at or row.observed_at).astimezone(zone).date() < upper
        )
        result = await asyncio.to_thread(reconcile, statements.rows, live, zone=zone, scope=scope)
        statement_check, live_check = await asyncio.gather(
            self._validate_statements(scope, statements),
            self._validate_notifications(notifications, live_until),
        )
        if statement_revision != self._statement_revision:
            statement_check = SourceCoverage("statement", "unavailable", reason="invalidated")
        if live_revision != self._live_revision:
            live_check = SourceCoverage("notification", "unavailable", reason="invalidated")
        if live_check.read_complete and live_until is not None and datetime.now(UTC) >= live_until:
            live_check = SourceCoverage("notification", "expired", reason="host_window_ended")
        if (statements.rows and not statement_check.read_complete) or (live and not live_check.read_complete):
            result = reconcile(
                statements.rows if statement_check.read_complete else (),
                live if live_check.read_complete else (), zone=zone, scope=scope,
            )

        transactions = tuple(item for item in result.transactions
                             if start_date <= item.local_date < end_date and (currency is None or item.currency == currency))
        refs = {ref for item in transactions for ref in item.observation_refs}
        groups = tuple(group for group in result.review_groups if not refs.isdisjoint(group.observation_refs))
        return LedgerView(scope, timezone, start_date, end_date, known_by, statement_check, live_check, transactions, groups)

    async def _read_statements(
        self, scope: Scope, allowed: bool, timezone: str, start: date, end: date, known_by: datetime | None,
    ) -> _SourceRead[StatementObservation, tuple[ImportBatch, ...]]:
        if not allowed:
            return _SourceRead(SourceCoverage("statement", "disabled"))
        try:
            batches = await asyncio.to_thread(self._statements.list_import_batches, scope)
        except Exception:
            return _SourceRead(SourceCoverage("statement", "error", reason="batch_index_unavailable"))
        if not isinstance(batches, tuple) or any(not isinstance(batch, ImportBatch) for batch in batches):
            return _SourceRead(SourceCoverage("statement", "error", reason="invalid_batch_index"))
        if any(batch.timezone != timezone for batch in batches):
            return _SourceRead(SourceCoverage("statement", "error", reason="timezone_mismatch"))

        async def page(limit, cursor):
            result = await asyncio.to_thread(
                self._statements.read_statement_observations, scope, start_date=start, end_date=end,
                before_id=cursor, limit=limit, known_by=known_by,
            )
            if not isinstance(result, StatementPage) or any(
                not isinstance(item, StatementObservation) or item.scope != scope or item.timezone != timezone
                for item in result.observations
            ):
                raise ValueError("invalid_statement_page")
            return result.observations, result.next_before_id

        coverage, rows = await self._paginate("statement", page)
        return _SourceRead(coverage, tuple(row for row in rows
                                           if start <= row.row.started.local_date < end
                                           and (known_by is None or row.imported_at <= known_by)), batches)

    async def _read_notifications(
        self, allowed: bool, live_until: datetime | None, known_by: datetime | None,
    ) -> _SourceRead[Observation, ListenerStatus]:
        if not allowed:
            return _SourceRead(SourceCoverage("notification", "disabled"))
        state, status = await self._notification_status(live_until)
        if state is None or not status.read_complete:
            return _SourceRead(status)

        async def page(limit, cursor):
            result = await self._notifications.read_observations(limit=limit, before_id=cursor)
            if not isinstance(result, ObservationPage):
                raise ValueError("invalid_notification_page")
            if result.status != "ok":
                raise _UnavailablePage(result.status)
            if any(not _synthetic_row(row) for row in result.observations):
                raise ValueError("unexpected_notification_scope")
            return result.observations, result.next_before_id

        coverage, rows = await self._paginate("notification", page)
        if not coverage.read_complete:
            return _SourceRead(replace(coverage, rows_read=0))
        coverage = replace(coverage, capture_dropped=state.dropped, capture_failed=state.failed)
        return _SourceRead(coverage, tuple(row for row in rows if known_by is None or row.capture_at <= known_by), state)

    async def _validate_statements(
        self, scope: Scope, result: _SourceRead[StatementObservation, tuple[ImportBatch, ...]],
    ) -> SourceCoverage:
        if not result.coverage.read_complete:
            return result.coverage
        try:
            batches = await asyncio.to_thread(self._statements.list_import_batches, scope)
        except Exception:
            return SourceCoverage("statement", "error", result.coverage.rows_read, "batch_index_unavailable")
        if batches != result.marker:
            return SourceCoverage("statement", "partial", result.coverage.rows_read, "scope_changed_during_read")
        return result.coverage

    async def _validate_notifications(
        self, result: _SourceRead[Observation, ListenerStatus], live_until: datetime | None,
    ) -> SourceCoverage:
        if not result.coverage.read_complete:
            return result.coverage
        state, status = await self._notification_status(live_until)
        if not status.read_complete:
            return status
        if state != result.marker:
            return SourceCoverage("notification", "partial", reason="source_changed_during_read")
        return result.coverage

    async def _notification_status(self, live_until: datetime | None) -> tuple[ListenerStatus | None, SourceCoverage]:
        if live_until is not None and datetime.now(UTC) >= live_until:
            return None, SourceCoverage("notification", "expired", reason="host_window_ended")
        if self._notifications is None:
            return None, SourceCoverage("notification", "unavailable", reason="feed_not_supplied")
        try:
            state = await self._notifications.status()
        except Exception:
            return None, SourceCoverage("notification", "error", reason="status_unavailable")
        if not isinstance(state, ListenerStatus):
            return None, SourceCoverage("notification", "error", reason="invalid_status")
        if state.status != "ok":
            status = state.status if state.status in _PAGE_STATUSES else "error"
        elif not state.granted:
            status = "denied"
        elif not state.consent or state.source_mode != "synthetic":
            status = "disabled"
        elif not state.connected:
            status = "disconnected"
        else:
            status = "ok"
        return state, SourceCoverage("notification", status)

    async def _paginate[Row](
        self, source: SourceKind, read_page: Callable[[int, int | None], Awaitable[tuple[tuple[Row, ...], int | None]]],
    ) -> tuple[SourceCoverage, tuple[Row, ...]]:
        rows: list[Row] = []
        seen: set[str] = set()
        cursor = None
        while len(rows) < self._max_rows:
            limit = min(PAGE_SIZE, self._max_rows - len(rows))
            try:
                page, following = await read_page(limit, cursor)
                identifiers = {row.observation_id for row in page}
            except _UnavailablePage as error:
                status = error.status if error.status in ("denied", "unavailable") else "partial" if rows else "error"
                return SourceCoverage(source, status, len(rows), "page_unavailable"), ()
            except Exception:
                return SourceCoverage(source, "partial" if rows else "error", len(rows), "page_unavailable"), ()
            if len(page) > limit or len(identifiers) != len(page) or not seen.isdisjoint(identifiers):
                return SourceCoverage(source, "partial", len(rows), "invalid_or_repeated_page"), ()
            if following is not None and (
                len(page) != limit or type(following) is not int or following <= 0
                or (cursor is not None and following >= cursor)
            ):
                return SourceCoverage(source, "partial", len(rows), "invalid_cursor"), ()
            seen.update(identifiers)
            rows.extend(page)
            if following is None:
                return SourceCoverage(source, "ok", len(rows)), tuple(rows)
            cursor = following
        return SourceCoverage(source, "partial", len(rows), "source_limit_reached"), ()


class _UnavailablePage(Exception):
    def __init__(self, status: str):
        self.status = status


def _utc_cutoff(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError("invalid_cutoff")
    return value.astimezone(UTC)


def _synthetic_row(row: object) -> bool:
    return (
        isinstance(row, Observation) and row.source_package == SYNTHETIC_PACKAGE
        and row.source_kind == "notification" and row.source_mode == "synthetic"
        and row.delivery_kind == "live" and row.direction == "outgoing"
        and row.status == "provisional" and row.currency in CURRENCIES
        and type(row.amount_minor) is int and row.amount_minor > 0
    )
