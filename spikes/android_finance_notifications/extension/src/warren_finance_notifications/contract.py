"""Typed version 1 contracts for scoped notification sources."""

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from types import MappingProxyType
from typing import Literal, Protocol
from unicodedata import category


SCHEMA_VERSION = 1
SYNTHETIC_PACKAGE = "com.warren.financefixture"
RealSource = Literal["wallet", "revolut"]
REAL_PACKAGES: Mapping[RealSource, str] = MappingProxyType({
    "wallet": "com.google.android.apps.walletnfcrel",
    "revolut": "com.revolut.revolut",
})
CURRENCIES = frozenset(("HUF", "EUR", "USD"))
MAX_MINOR = 99_999_999_999
MAX_PAGE = 100
MAX_SQL_ID = (1 << 63) - 1
REASONS = ("group_summary", "unrecognized_format", "invalid_event")
REAL_REASONS = REASONS + ("no_title", "no_text", "unverified_format")
COUNT_FIELDS = ("accepted", "rejected", "duplicates", "ambiguous_updates", "dropped", "failed")
STATUSES = ("ok", "denied", "invalid_input", "unavailable", "error")
ENVELOPE = {"status", "schema_version"}
OBSERVATION_FIELDS = {
    "observation_id", "source_package", "source_kind", "source_mode", "observed_at",
    "capture_at", "transaction_at", "amount_minor", "currency", "direction", "merchant",
    "card_alias", "card_last4", "status", "parser_version", "delivery_kind",
}
WireStatus = Literal["ok", "denied", "invalid_input", "unavailable", "error"]


@dataclass(frozen=True, slots=True)
class ListenerStatus:
    status: WireStatus
    consent: bool = False
    granted: bool = False
    connected: bool = False
    source_mode: Literal["synthetic", "real", "off"] = "off"
    accepted: int = 0
    rejected: int = 0
    duplicates: int = 0
    ambiguous_updates: int = 0
    dropped: int = 0
    failed: int = 0
    rejected_by_reason: Mapping[str, int] = field(default_factory=lambda: MappingProxyType({}))
    last_capture_at: datetime | None = None
    last_connection_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class Observation:
    observation_id: str
    observed_at: datetime
    capture_at: datetime
    amount_minor: int = field(repr=False)
    currency: str
    merchant: str = field(repr=False)
    source_package: str = SYNTHETIC_PACKAGE
    source_kind: Literal["notification"] = "notification"
    source_mode: Literal["synthetic", "real"] = "synthetic"
    transaction_at: datetime | None = None
    direction: Literal["outgoing"] = "outgoing"
    card_alias: str | None = None
    card_last4: str | None = None
    status: Literal["provisional"] = "provisional"
    parser_version: int = 1
    delivery_kind: Literal["live"] = "live"


@dataclass(frozen=True, slots=True)
class ObservationPage:
    status: WireStatus
    observations: tuple[Observation, ...] = field(default=(), repr=False)
    next_before_id: int | None = None


class ObservationFeed(Protocol):
    """Async staging input for a future ledger; provisional source only."""

    async def read_observations(self, *, limit: int = 20, before_id: int | None = None) -> ObservationPage: ...


def page_arguments(limit: int, before_id: int | None) -> dict[str, int | None]:
    if type(limit) is not int or not 1 <= limit <= MAX_PAGE:
        raise ValueError("Page limit must be between 1 and 100")
    if before_id is not None and (type(before_id) is not int or not 1 <= before_id <= MAX_SQL_ID):
        raise ValueError("Invalid page cursor")
    return {"limit": limit, "before_id": before_id}


def response_status(payload: object) -> WireStatus:
    if (not isinstance(payload, dict) or type(payload.get("schema_version")) is not int
            or payload["schema_version"] != SCHEMA_VERSION or payload.get("status") not in STATUSES):
        raise ValueError("Invalid native response")
    if payload["status"] != "ok" and set(payload) != ENVELOPE:
        raise ValueError("Unexpected data on native error")
    return payload["status"]


def _utc(value: object) -> datetime:
    if not isinstance(value, str) or not re.fullmatch(
        r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z", value,
    ):
        raise ValueError("Invalid UTC timestamp")
    parsed = datetime.fromisoformat(value)
    if parsed.utcoffset() != timedelta():
        raise ValueError("Expected UTC timestamp")
    return parsed.astimezone(UTC)


def _optional_utc(value: object) -> datetime | None:
    return None if value is None else _utc(value)


def _counter(value: object) -> int:
    if type(value) is not int or not 0 <= value <= MAX_SQL_ID:
        raise ValueError("Invalid native counter")
    return value


def decode_status(payload: object, *, source: RealSource | None = None) -> ListenerStatus:
    status = response_status(payload)
    if status != "ok":
        return ListenerStatus(status)
    expected = ENVELOPE | {
        "consent", "granted", "connected", "source_mode",
        "last_capture_at", "last_connection_at", "rejected_by_reason",
    } | set(COUNT_FIELDS)
    if source is not None:
        expected.add("source")
    if set(payload) != expected or source is not None and payload["source"] != source:
        raise ValueError("Invalid listener status")
    flags = {key: payload[key] for key in ("consent", "granted", "connected")}
    mode = payload["source_mode"]
    expected_mode = "synthetic" if source is None else "real"
    reason_keys = REASONS if source is None else REAL_REASONS
    if (any(type(flag) is not bool for flag in flags.values()) or mode not in (expected_mode, "off")
            or flags["consent"] != (mode == expected_mode)):
        raise ValueError("Invalid listener policy")
    counts = {key: _counter(payload[key]) for key in COUNT_FIELDS}
    rejected = payload["rejected_by_reason"]
    if not isinstance(rejected, dict) or set(rejected) != set(reason_keys):
        raise ValueError("Invalid rejection counters")
    reasons = {key: _counter(rejected[key]) for key in reason_keys}
    captured = _optional_utc(payload["last_capture_at"])
    last_connection = _optional_utc(payload["last_connection_at"])
    if not (flags["consent"] and flags["granted"]) and (
        any(counts.values()) or any(reasons.values()) or captured is not None
    ):
        raise ValueError("Unauthorized diagnostic data")
    return ListenerStatus(
        status, **flags, source_mode=mode, **counts, rejected_by_reason=MappingProxyType(reasons),
        last_capture_at=captured, last_connection_at=last_connection,
    )


def _synthetic_merchant(value: object) -> bool:
    if not isinstance(value, str) or not value.startswith("Fixture "):
        return False
    name = value.removeprefix("Fixture ")
    return (1 <= len(name) <= 60 and name[0].isalpha() and not name.endswith(" ")
            and all(character.isalpha() or character in " '-" for character in name))


def _real_merchant(value: object) -> bool:
    if not isinstance(value, str) or not 1 <= len(value) <= 60 or value.endswith(" "):
        return False
    return value[0].isalpha() and all(
        character.isalpha() or character in " .'-" or category(character).startswith("M")
        for character in value
    )


def _observation(row: object, source: RealSource | None) -> Observation:
    if not isinstance(row, dict) or set(row) != OBSERVATION_FIELDS:
        raise ValueError("Invalid observation fields")
    package = SYNTHETIC_PACKAGE if source is None else REAL_PACKAGES[source]
    mode = "synthetic" if source is None else "real"
    valid_merchant = _synthetic_merchant if source is None else _real_merchant
    if (
        row["source_package"] != package or row["source_kind"] != "notification"
        or row["source_mode"] != mode or row["status"] != "provisional"
        or row["delivery_kind"] != "live" or row["direction"] != "outgoing"
        or type(row["parser_version"]) is not int or row["parser_version"] != 1
        or any(row[key] is not None for key in ("transaction_at", "card_alias", "card_last4"))
    ):
        raise ValueError("Unexpected observation scope")
    identifier, amount, currency, merchant = (row[key] for key in (
        "observation_id", "amount_minor", "currency", "merchant",
    ))
    if (
        not isinstance(identifier, str) or not re.fullmatch(r"[a-f0-9]{64}", identifier)
        or type(amount) is not int or not 1 <= amount <= MAX_MINOR
        or not isinstance(currency, str) or currency not in CURRENCIES
        or not valid_merchant(merchant)
    ):
        raise ValueError("Invalid normalized observation")
    observed, captured = _utc(row["observed_at"]), _utc(row["capture_at"])
    if observed > captured:
        raise ValueError("Invalid observation chronology")
    return Observation(
        identifier, observed, captured, amount, currency, merchant, source_package=package, source_mode=mode,
    )


def decode_page(
    payload: object, *, limit: int, before_id: int | None, source: RealSource | None = None,
) -> ObservationPage:
    status = response_status(payload)
    if status != "ok":
        return ObservationPage(status)
    if set(payload) != ENVELOPE | {"observations", "next_before_id"}:
        raise ValueError("Invalid native page")
    rows, cursor = payload["observations"], payload["next_before_id"]
    if not isinstance(rows, list) or len(rows) > limit:
        raise ValueError("Invalid native page size")
    page_arguments(limit, cursor)
    if cursor is not None and (len(rows) != limit or before_id is not None and cursor >= before_id):
        raise ValueError("Invalid native pagination order")
    decoded = tuple(_observation(row, source) for row in rows)
    if len({item.observation_id for item in decoded}) != len(decoded):
        raise ValueError("Repeated observation in one page")
    return ObservationPage("ok", decoded, cursor)
