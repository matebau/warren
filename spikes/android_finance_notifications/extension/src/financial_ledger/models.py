"""Immutable financial read-model types. Source observations stay authoritative."""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import ClassVar, Literal

from statement_import import Scope, StatementObservation
from warren_finance_notifications import Observation


RECONCILIATION_VERSION = 1
SourceStatus = Literal["ok", "disabled", "denied", "expired", "disconnected", "unavailable", "error", "partial"]
SourceKind = Literal["statement", "notification"]
NotificationSource = Literal["fixture", "wallet", "revolut"]
Confidence = Literal["confirmed", "provisional", "ambiguous", "other"]


@dataclass(frozen=True, slots=True, order=True)
class ObservationRef:
    source: str
    observation_id: str = field(repr=False)


def statement_ref(item: StatementObservation) -> ObservationRef:
    return ObservationRef("statement", item.observation_id)


@dataclass(frozen=True, slots=True)
class NotificationEvidence:
    source: NotificationSource
    scope: Scope | None
    observation: Observation = field(repr=False)
    account_mapped: bool = False

    @property
    def ref(self) -> ObservationRef:
        return ObservationRef(self.source, self.observation.observation_id)


@dataclass(frozen=True, slots=True)
class Transaction:
    canonical_id: str = field(repr=False)
    observations: tuple[StatementObservation | NotificationEvidence, ...] = field(repr=False)
    amount_minor: int = field(repr=False)
    fee_minor: int | None = field(repr=False)
    currency: str
    classification: str
    status: str
    confidence: Confidence
    local_date: date
    date_basis: Literal["started_local", "notification_proxy"]
    initiated_at: datetime | None = field(repr=False)
    settled_at: datetime | None = field(repr=False)
    observed_at: datetime | None = field(repr=False)
    capture_at: datetime | None = field(repr=False)
    known_at: datetime = field(repr=False)
    description: str = field(repr=False)
    link_reason: str | None = None
    currency_exponent: ClassVar[int] = 2

    @property
    def observation_refs(self) -> tuple[ObservationRef, ...]:
        return tuple(statement_ref(item) if isinstance(item, StatementObservation) else item.ref
                     for item in self.observations)


@dataclass(frozen=True, slots=True)
class ReviewGroup:
    observation_refs: tuple[ObservationRef, ...] = field(repr=False)
    reasons: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Reconciliation:
    transactions: tuple[Transaction, ...]
    review_groups: tuple[ReviewGroup, ...]


@dataclass(frozen=True, slots=True)
class SourcePermissions:
    statement: bool = False
    synthetic_notifications: bool = False
    live_until: datetime | None = None


@dataclass(frozen=True, slots=True)
class SourceCoverage:
    source: SourceKind
    status: SourceStatus
    rows_read: int = 0
    reason: str | None = None
    capture_dropped: int | None = None
    capture_failed: int | None = None

    @property
    def read_complete(self) -> bool:
        return self.status == "ok"


@dataclass(frozen=True, slots=True)
class SpendingSummary:
    period_start: date
    currency: str
    confirmed_principal_minor: int | None = field(repr=False)
    confirmed_purchase_fees_minor: int | None = field(repr=False)
    provisional_principal_minor: int | None = field(repr=False)
    refund_credit_minor: int | None = field(repr=False)
    ambiguous_purchase_count: int
    confirmed_purchase_count: int | None
    provisional_purchase_count: int | None
    unresolved_group_count: int


@dataclass(frozen=True, slots=True)
class LedgerView:
    scope: Scope
    timezone: str
    start_date: date
    end_date: date
    known_by: datetime | None
    statement: SourceCoverage
    notification: SourceCoverage
    transactions: tuple[Transaction, ...] = field(repr=False)
    review_groups: tuple[ReviewGroup, ...] = field(repr=False)
    reconciliation_version: ClassVar[int] = RECONCILIATION_VERSION

    def purchase_series(self) -> tuple[Transaction, ...]:
        """Include uncertainty and source evidence for each purchase-shaped event."""
        return tuple(item for item in self.transactions if item.classification == "card_purchase")

    def spending_summary(self, period: Literal["day", "month"] = "day") -> tuple[SpendingSummary, ...]:
        if period not in ("day", "month"):
            raise ValueError("invalid_period")
        buckets: dict[tuple[date, str], list[Transaction]] = defaultdict(list)
        for item in self.transactions:
            period_start = item.local_date if period == "day" else item.local_date.replace(day=1)
            buckets[(period_start, item.currency)].append(item)

        summaries = []
        review_indices: dict[ObservationRef, set[int]] = defaultdict(set)
        for index, group in enumerate(self.review_groups):
            for ref in group.observation_refs:
                review_indices[ref].add(index)
        for (start, currency), items in sorted(buckets.items()):
            purchases = [item for item in items if item.classification == "card_purchase"]
            confirmed = [item for item in purchases if item.confidence == "confirmed"]
            provisional = [item for item in purchases if item.confidence == "provisional"]
            credits = [item for item in items if item.status == "completed" and item.amount_minor > 0
                       and item.classification in ("card_credit", "refund") and item.confidence != "ambiguous"]
            groups = {index for item in items for ref in item.observation_refs for index in review_indices.get(ref, ())}
            summaries.append(SpendingSummary(
                start, currency,
                sum(-item.amount_minor for item in confirmed) if self.statement.read_complete else None,
                sum(item.fee_minor or 0 for item in confirmed) if self.statement.read_complete else None,
                sum(-item.amount_minor for item in provisional) if self.notification.read_complete else None,
                sum(item.amount_minor for item in credits) if self.statement.read_complete else None,
                sum(item.confidence == "ambiguous" for item in purchases),
                len(confirmed) if self.statement.read_complete else None,
                len(provisional) if self.notification.read_complete else None,
                len(groups),
            ))
        return tuple(summaries)
