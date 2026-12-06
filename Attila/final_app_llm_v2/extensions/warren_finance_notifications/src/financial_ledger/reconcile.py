"""Conservative, deterministic reconciliation of already-authorized evidence."""

import json
import unicodedata
from bisect import bisect_left
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from itertools import chain
from zoneinfo import ZoneInfo

from statement_import import Scope, StatementObservation
from warren_finance_notifications.contract import CURRENCIES

from .models import (
    RECONCILIATION_VERSION, NotificationEvidence, ObservationRef, Reconciliation, ReviewGroup, Transaction, statement_ref,
)


_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
_MICROSECOND = timedelta(microseconds=1)
_SECOND = 1_000_000
_REVIEW_SECONDS = 300
_REVIEW_MICROS = _REVIEW_SECONDS * _SECOND


class _Candidates:
    """Track connected components, edge counts and reasons without retaining every edge."""

    def __init__(self, count: int) -> None:
        self.parents = list(range(count))
        self.sizes = [1] * count
        self.edge_counts = [0] * count
        self.reasons: list[set[str]] = [set() for _ in range(count)]

    def root(self, index: int) -> int:
        while self.parents[index] != index:
            self.parents[index] = self.parents[self.parents[index]]
            index = self.parents[index]
        return index

    def link(self, first: int, second: int, reasons: set[str]) -> None:
        left, right = self.root(first), self.root(second)
        if left != right:
            if self.sizes[left] < self.sizes[right]:
                left, right = right, left
            self.parents[right] = left
            self.sizes[left] += self.sizes[right]
            self.edge_counts[left] += self.edge_counts[right]
            self.reasons[left].update(self.reasons[right])
        self.edge_counts[left] += 1
        self.reasons[left].update(reasons)

    def flag(self, index: int, reason: str) -> None:
        self.reasons[self.root(index)].add(reason)


def reconcile(
    statements: tuple[StatementObservation, ...],
    notifications: tuple[NotificationEvidence, ...],
    *,
    zone: ZoneInfo,
    scope: Scope,
    match_seconds: int = 60,
) -> Reconciliation:
    """Project a selected snapshot without asserting bank-level transaction identity."""
    if type(match_seconds) is not int or not 0 <= match_seconds <= _REVIEW_SECONDS:
        raise ValueError("invalid_match_seconds")

    evidence = (*statements, *notifications)
    refs = tuple(_ref(item) for item in evidence)
    ref_keys = tuple(map(_ref_key, refs))
    if len(set(ref_keys)) != len(ref_keys):
        raise ValueError("duplicate_observation")

    graph = _Candidates(len(evidence))
    limit = match_seconds * _SECOND
    by_merchant, by_day = _notification_index(notifications, offset=len(statements), zone=zone, scope=scope)
    _link_notification_pairs(graph, evidence, by_merchant, scope, limit)
    _link_statements(graph, statements, evidence, by_merchant, by_day, scope, limit)

    components = defaultdict(list)
    for index in range(len(evidence)):
        components[graph.root(index)].append(index)

    transactions = []
    review_groups = []
    for root, indices in components.items():
        indices.sort(key=ref_keys.__getitem__)
        reasons = graph.reasons[root]
        size = len(indices)
        complete = graph.edge_counts[root] == size * (size - 1) // 2
        group = tuple(evidence[index] for index in indices)
        includes_statement = any(isinstance(item, StatementObservation) for item in group)
        allowed_size = size == 2 or (size == 3 and includes_statement)
        if allowed_size and complete and not reasons:
            link = "statement_heuristic" if includes_statement else "notification_heuristic"
            transactions.append(_transaction(group, zone, link_reason=link))
            continue
        if size > 1 and (not complete or not allowed_size):
            reasons.add("competing_candidates")
        if reasons:
            review_groups.append(ReviewGroup(tuple(refs[index] for index in indices), tuple(sorted(reasons))))
        transactions.extend(
            _transaction((evidence[index],), zone, ambiguous=bool(reasons))
            for index in indices
        )

    transactions.sort(key=lambda item: (item.local_date, item.canonical_id))
    review_groups.sort(key=lambda item: tuple(map(_ref_key, item.observation_refs)))
    return Reconciliation(tuple(transactions), tuple(review_groups))


def _ref(item: StatementObservation | NotificationEvidence) -> ObservationRef:
    return statement_ref(item) if isinstance(item, StatementObservation) else item.ref


def _ref_key(ref: ObservationRef) -> tuple[str, str]:
    return ref.source, ref.observation_id


def _canonical_id(evidence: tuple[StatementObservation | NotificationEvidence, ...]) -> str:
    fields = sorted(_ref_key(_ref(item)) for item in evidence)
    payload = json.dumps(["financial-ledger", RECONCILIATION_VERSION, fields], separators=(",", ":"), ensure_ascii=False)
    return sha256(payload.encode("utf-8")).hexdigest()


def _merchant(name: str) -> str:
    normalized = unicodedata.normalize("NFC", name)
    return " ".join(unicodedata.normalize("NFC", normalized.casefold()).split())


def _notification_time(item: NotificationEvidence) -> datetime:
    return item.observation.transaction_at or item.observation.observed_at


def _utc_time(instant: datetime) -> datetime:
    if instant.utcoffset() is None:
        raise ValueError("invalid_observation_time")
    return instant.astimezone(UTC)


def _time_micros(instant: datetime) -> int:
    return (_utc_time(instant) - _EPOCH) // _MICROSECOND


def _notification_purchase(item: NotificationEvidence) -> bool:
    observation = item.observation
    return (
        observation.source_kind == "notification" and observation.delivery_kind == "live"
        and observation.direction == "outgoing" and observation.status == "provisional"
        and type(observation.amount_minor) is int and observation.amount_minor > 0
        and observation.currency in CURRENCIES
    )


def _notification_index(notifications, *, offset, zone, scope):
    by_merchant = defaultdict(list)
    by_day = defaultdict(list)
    for index, item in enumerate(notifications, start=offset):
        if not _notification_purchase(item) or (item.scope is not None and item.scope != scope):
            continue
        merchant = _merchant(item.observation.merchant)
        if merchant:
            time = _notification_time(item)
            by_merchant[merchant].append((_time_micros(time), index))
            by_day[(merchant, time.astimezone(zone).date())].append(index)
    for entries in by_merchant.values():
        entries.sort()
    return by_merchant, by_day


def _near(entries: list[tuple[int, int]], instant: int):
    low = bisect_left(entries, (instant - _REVIEW_MICROS, 0))
    high = bisect_left(entries, (instant + _REVIEW_MICROS + 1, 0), lo=low)
    for position in range(low, high):
        yield entries[position]


def _mapping_reasons(item: NotificationEvidence, scope: Scope) -> set[str]:
    reasons = set()
    if not item.account_mapped or item.scope != scope:
        reasons.add("account_mapping_unverified")
    if item.observation.source_mode != "synthetic" or scope.dataset_scope != "synthetic":
        reasons.add("outside_synthetic_reconciliation")
    return reasons


def _link_notification_pairs(graph, evidence, by_merchant, scope, limit):
    for entries in by_merchant.values():
        for first_at, first_index in entries:
            first = evidence[first_index]
            left = first.observation
            for second_at, second_index in _near(entries, first_at):
                if second_index <= first_index:
                    continue
                second = evidence[second_index]
                if first.source == second.source:
                    continue
                right = second.observation
                if left.currency == right.currency and left.amount_minor != right.amount_minor:
                    continue
                reasons = _mapping_reasons(first, scope) | _mapping_reasons(second, scope)
                if left.currency != right.currency:
                    reasons.add("currency_mismatch")
                if abs(second_at - first_at) > limit:
                    reasons.add("outside_match_window")
                if left.source_package == right.source_package:
                    reasons.add("source_conflict")
                if (
                    left.card_last4 is not None and right.card_last4 is not None and left.card_last4 != right.card_last4
                    or left.card_alias is not None and right.card_alias is not None
                    and _merchant(left.card_alias) != _merchant(right.card_alias)
                ):
                    reasons.add("card_conflict")
                graph.link(first_index, second_index, reasons)


def _statement_identity_anchor(item: StatementObservation) -> tuple:
    row = item.row
    return (item.timezone, row.product, row.currency, row.raw_type, row.started.raw, row.description, row.amount_minor)


def _link_statements(graph, statements, evidence, by_merchant, by_day, scope, limit):
    review_anchors = {}
    for index, statement in enumerate(statements):
        row = statement.row
        if statement.requires_review:
            graph.flag(index, "statement_identity_ambiguous")
            if statement.scope == scope:
                first = review_anchors.setdefault(_statement_identity_anchor(statement), index)
                if first != index:
                    graph.link(first, index, {"statement_identity_ambiguous"})
        if statement.scope != scope or not row.is_completed_purchase or row.amount_minor >= 0:
            continue
        merchant = _merchant(row.description)
        if row.started.utc is None:
            for other in by_day.get((merchant, row.started.local_date), ()):
                notification = evidence[other]
                if (
                    notification.observation.currency == row.currency
                    and notification.observation.amount_minor == -row.amount_minor
                ):
                    reasons = _mapping_reasons(notification, scope) | {"statement_time_unresolved"}
                    graph.link(index, other, reasons)
            continue

        started = _time_micros(row.started.utc)
        for when, other in _near(by_merchant.get(merchant, []), started):
            notification = evidence[other]
            observation = notification.observation
            reasons = _mapping_reasons(notification, scope)
            debit = -row.amount_minor
            if row.currency != observation.currency:
                reasons.add("currency_mismatch")
            elif debit != observation.amount_minor:
                if not row.fee_minor or debit + row.fee_minor != observation.amount_minor:
                    continue
                reasons.add("fee_included_amount")
            if abs(when - started) > limit:
                reasons.add("outside_match_window")
            if observation.transaction_at is None and when < started:
                reasons.add("notification_precedes_initiation")
            graph.link(index, other, reasons)


def _transaction(
    evidence: tuple[StatementObservation | NotificationEvidence, ...],
    zone: ZoneInfo,
    *,
    ambiguous: bool = False,
    link_reason: str | None = None,
) -> Transaction:
    statement = next((item for item in evidence if isinstance(item, StatementObservation)), None)
    notes = sorted(
        (item for item in evidence if isinstance(item, NotificationEvidence)),
        key=lambda item: (_utc_time(item.observation.observed_at), _ref_key(item.ref)),
    )
    note = notes[0].observation if notes else None
    observed = note.observed_at if note is not None else None
    captured = note.capture_at if note is not None else None
    instants = chain(
        (statement.imported_at,) if statement is not None else (),
        (item.observation.capture_at for item in notes),
    )
    known_at = max(map(_utc_time, instants))
    fields = {
        "canonical_id": _canonical_id(evidence),
        "observations": evidence,
        "observed_at": observed,
        "capture_at": captured,
        "known_at": known_at,
        "link_reason": link_reason,
    }
    if statement is not None:
        row = statement.row
        completed_purchase = row.is_completed_purchase and row.amount_minor < 0
        confidence = "ambiguous" if statement.requires_review else "confirmed" if completed_purchase else "other"
        return Transaction(
            **fields,
            amount_minor=row.amount_minor,
            fee_minor=row.fee_minor,
            currency=row.currency,
            classification=row.classification,
            status=row.status,
            confidence=confidence,
            local_date=row.started.local_date,
            date_basis="started_local",
            initiated_at=row.started.utc,
            settled_at=row.completed.utc if row.status == "completed" else None,
            description=row.description,
        )

    is_purchase = _notification_purchase(notes[0])
    explicit_times = {
        _utc_time(item.observation.transaction_at) for item in notes
        if item.observation.transaction_at is not None
    }
    initiated = next(iter(explicit_times)) if len(explicit_times) == 1 else None
    confidence = ("ambiguous" if ambiguous else "provisional") if is_purchase else "other"
    return Transaction(
        **fields,
        amount_minor=-note.amount_minor if note.direction == "outgoing" else note.amount_minor,
        fee_minor=None,
        currency=note.currency,
        classification="card_purchase" if is_purchase else "unknown",
        status=note.status,
        confidence=confidence,
        local_date=(initiated or observed).astimezone(zone).date(),
        date_basis="started_local" if initiated is not None else "notification_proxy",
        initiated_at=initiated,
        settled_at=None,
        description=note.merchant,
    )
