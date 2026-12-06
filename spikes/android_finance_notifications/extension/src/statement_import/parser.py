"""Strict parsing for the inspected English Revolut personal CSV schema."""

import csv
import hashlib
import io
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .models import (
    CURRENCY_EXPONENT, Classification, Direction, RowIssue, StatementError, StatementRow, StatementStatus, WallTime,
)


HEADER = ("Type", "Product", "Started Date", "Completed Date", "Description", "Amount", "Fee", "Currency", "State", "Balance")
MAX_BYTES = 10 * 1024 * 1024
MAX_ROWS = 50_000
MAX_MINOR = (1 << 63) - 1
CURRENCIES = frozenset(("EUR", "HUF", "USD"))
KNOWN_STATES: dict[str, StatementStatus] = {
    "COMPLETED": "completed", "PENDING": "pending", "REVERTED": "reverted",
    "DECLINED": "declined", "FAILED": "failed",
}
KNOWN_TYPES: dict[str, Classification] = {
    "Transfer": "transfer", "Topup": "top_up", "Exchange": "exchange", "Refund": "refund",
}
TYPE = re.compile(r"[A-Za-z][A-Za-z -]{0,39}")
STATE = re.compile(r"[A-Z][A-Z_ -]{0,39}")
DATE_TIME = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}")
MONEY = re.compile(r"[+-]?[0-9]{1,19}(?:\.[0-9]{1,2})?")
SENSITIVE_DESCRIPTION = re.compile(
    r"(?i)\b(?:[a-z]{2}[0-9]{2}(?:[ -]?[a-z0-9]){11,30}|"
    r"[0-9](?:[ -]?[0-9]){7,}|"
    r"(?:account|card|iban|pin|cvv|password|passcode|otp)\s*(?:no\.?|number|[:#=])\s*\S+)\b",
)


@dataclass(frozen=True, slots=True)
class ParsedStatement:
    rows: tuple[StatementRow, ...] = field(repr=False)
    issues: tuple[RowIssue, ...]
    balance_warnings: tuple[RowIssue, ...]
    type_counts: tuple[tuple[str, int], ...]
    state_counts: tuple[tuple[str, int], ...]


def confirmed_zone(name: str) -> ZoneInfo:
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_+\-/]{0,127}", name):
        raise StatementError("invalid_timezone")
    try:
        return ZoneInfo(name)
    except (ValueError, ZoneInfoNotFoundError):
        raise StatementError("invalid_timezone") from None


def read_content(file: Path) -> tuple[bytes, str]:
    try:
        if not file.is_file():
            raise StatementError("file_unreadable")
        with file.open("rb") as stream:
            content = stream.read(MAX_BYTES + 1)
    except OSError:
        raise StatementError("file_unreadable") from None
    if len(content) > MAX_BYTES:
        raise StatementError("file_too_large")
    return content, hashlib.sha256(content).hexdigest()


def parse_content(content: bytes, zone: ZoneInfo, *, now: datetime) -> ParsedStatement:
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise StatementError("invalid_encoding") from None
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    try:
        header = next(reader, None)
    except csv.Error:
        raise StatementError("invalid_header") from None
    if header is None or tuple(header) != HEADER:
        raise StatementError("invalid_header")

    rows: list[StatementRow] = []
    issues: list[RowIssue] = []
    warnings: list[RowIssue] = []
    type_counts: Counter[str] = Counter()
    state_counts: Counter[str] = Counter()
    previous_balances: dict[str, int] = {}
    position = 1
    try:
        for cells in reader:
            position += 1
            if position > MAX_ROWS + 1:
                raise StatementError("too_many_rows")
            try:
                row = _parse_row(cells, position, zone, now)
            except StatementError as error:
                issues.append(RowIssue(position, error.reason))
                # An invalid record can interrupt either currency's balance chain.
                previous_balances.clear()
                continue
            rows.append(row)
            type_counts[row.raw_type if row.raw_type in KNOWN_TYPES or row.raw_type == "Card Payment" else "UNKNOWN"] += 1
            state_counts[row.raw_state if row.raw_state in KNOWN_STATES else "UNKNOWN"] += 1
            previous = previous_balances.get(row.currency)
            if row.status == "completed":
                if previous is not None and row.balance_minor != previous + row.net_balance_change_minor:
                    warnings.append(RowIssue(position, "balance_discontinuity"))
                previous_balances[row.currency] = row.balance_minor
            else:
                previous_balances.pop(row.currency, None)
    except csv.Error:
        issues.append(RowIssue(position + 1, "malformed_csv"))
    if not rows and not issues:
        raise StatementError("empty_statement")
    return ParsedStatement(tuple(rows), tuple(issues), tuple(warnings),
                           tuple(sorted(type_counts.items())), tuple(sorted(state_counts.items())))


def _parse_row(cells: list[str], position: int, zone: ZoneInfo, now: datetime) -> StatementRow:
    if len(cells) != len(HEADER):
        raise StatementError("wrong_column_count")
    raw_type, product, started, completed, description, amount, fee, currency, raw_state, balance = cells
    if product != "Current":
        raise StatementError("unsupported_product")
    if not TYPE.fullmatch(raw_type) or not STATE.fullmatch(raw_state):
        raise StatementError("invalid_type_or_state")
    if currency not in CURRENCIES:
        raise StatementError("unsupported_currency")
    description = unicodedata.normalize("NFC", description).strip(" ")
    if not 1 <= len(description) <= 256 or any(unicodedata.category(c).startswith("C") for c in description):
        raise StatementError("invalid_description")
    if SENSITIVE_DESCRIPTION.search(description):
        raise StatementError("sensitive_description")
    start = _wall_time(started, zone)
    end = _wall_time(completed, zone)
    if any(instant is not None and instant > now for instant in (start.utc, end.utc)):
        raise StatementError("future_timestamp")
    if start.utc is not None and end.utc is not None and end.utc < start.utc:
        raise StatementError("completion_before_start")

    amount_minor, fee_minor, balance_minor = (_minor_units(value) for value in (amount, fee, balance))
    if fee_minor < 0:
        raise StatementError("negative_fee")
    direction: Direction = "outgoing" if amount_minor < 0 else "incoming" if amount_minor > 0 else "neutral"
    kind = KNOWN_TYPES.get(raw_type, "unknown")
    if raw_type == "Card Payment":
        kind = {"outgoing": "card_purchase", "incoming": "card_credit", "neutral": "unknown"}[direction]
    return StatementRow(
        position, product, currency, raw_type, raw_state, kind, direction, KNOWN_STATES.get(raw_state, "unknown"),
        description, amount_minor, fee_minor, balance_minor, start, end,
    )


def _minor_units(value: str) -> int:
    if not MONEY.fullmatch(value):
        raise StatementError("invalid_decimal")
    # Convert the Decimal coefficient directly so the caller's Decimal context cannot round it.
    sign, digits, exponent = Decimal(value).as_tuple()
    coefficient = 0
    for digit in digits:
        coefficient = coefficient * 10 + digit
    minor = coefficient * 10 ** (CURRENCY_EXPONENT + exponent)
    if minor > MAX_MINOR:
        raise StatementError("amount_overflow")
    return -minor if sign else minor


def _wall_time(value: str, zone: ZoneInfo) -> WallTime:
    if not DATE_TIME.fullmatch(value):
        raise StatementError("invalid_timestamp")
    try:
        local = datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
        valid = set()
        for fold in (0, 1):
            utc = local.replace(tzinfo=zone, fold=fold).astimezone(UTC)
            if utc.astimezone(zone).replace(tzinfo=None) == local:
                valid.add(utc)
    except (ValueError, OverflowError):
        raise StatementError("invalid_timestamp") from None
    if len(valid) == 1:
        return WallTime(value, valid.pop(), "exact")
    return WallTime(value, None, "ambiguous" if valid else "nonexistent")
