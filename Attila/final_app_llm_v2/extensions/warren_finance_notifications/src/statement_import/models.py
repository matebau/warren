"""Immutable contract for locally imported Revolut statements."""

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path
from typing import ClassVar, Literal


DatasetScope = Literal["synthetic", "personal"]
TimeResolution = Literal["exact", "ambiguous", "nonexistent"]
Classification = Literal["card_purchase", "card_credit", "transfer", "top_up", "exchange", "refund", "unknown"]
Direction = Literal["outgoing", "incoming", "neutral"]
StatementStatus = Literal["completed", "pending", "reverted", "declined", "failed", "unknown"]
FORMAT = "revolut_personal_en_csv"
PARSER_VERSION = 1
SCHEMA_VERSION = 1
CURRENCY_EXPONENT = 2


class StatementError(ValueError):
    """Expected failure identified by a safe, fixed reason code."""

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(reason)


@dataclass(frozen=True, slots=True)
class Scope:
    dataset_scope: DatasetScope
    account_scope: str = field(repr=False)

    def __post_init__(self) -> None:
        if self.dataset_scope not in ("synthetic", "personal"):
            raise StatementError("invalid_dataset_scope")
        if not isinstance(self.account_scope, str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}", self.account_scope):
            raise StatementError("invalid_account_scope")


@dataclass(frozen=True, slots=True)
class WallTime:
    raw: str = field(repr=False)
    utc: datetime | None = field(repr=False)
    resolution: TimeResolution

    @property
    def local_date(self) -> date:
        return date.fromisoformat(self.raw[:10])


@dataclass(frozen=True, slots=True)
class StatementRow:
    position: int
    product: str
    currency: str
    raw_type: str = field(repr=False)
    raw_state: str = field(repr=False)
    classification: Classification
    direction: Direction
    status: StatementStatus
    description: str = field(repr=False)
    amount_minor: int = field(repr=False)
    fee_minor: int = field(repr=False)
    balance_minor: int = field(repr=False)
    started: WallTime
    completed: WallTime
    currency_exponent: ClassVar[int] = CURRENCY_EXPONENT
    precision: ClassVar[str] = "second"

    @property
    def is_completed_purchase(self) -> bool:
        return self.classification == "card_purchase" and self.status == "completed"

    @property
    def net_balance_change_minor(self) -> int:
        return self.amount_minor - self.fee_minor


@dataclass(frozen=True, slots=True)
class StatementObservation:
    observation_id: str = field(repr=False)
    scope: Scope
    batch_id: int = field(repr=False)
    imported_at: datetime = field(repr=False)
    timezone: str
    row: StatementRow = field(repr=False)
    requires_review: bool
    provider: ClassVar[str] = "revolut"
    source_kind: ClassVar[str] = "statement"
    source_format: ClassVar[str] = FORMAT
    parser_version: ClassVar[int] = PARSER_VERSION
    provider_transaction_id: ClassVar[None] = None
    original_purchase_amount_minor: ClassVar[None] = None
    original_purchase_currency: ClassVar[None] = None
    card_alias: ClassVar[None] = None
    card_last4: ClassVar[None] = None


@dataclass(frozen=True, slots=True)
class RowIssue:
    row: int
    reason: str


@dataclass(frozen=True, slots=True)
class ImportPreview:
    scope: Scope
    timezone: str
    accepted_rows: int
    currencies: tuple[str, ...]
    type_counts: tuple[tuple[str, int], ...]
    state_counts: tuple[tuple[str, int], ...]
    first_date: date | None = field(repr=False)
    last_date: date | None = field(repr=False)
    issues: tuple[RowIssue, ...]
    balance_warnings: tuple[RowIssue, ...]
    unresolved_times: int
    duplicate_rows: int
    ambiguous_rows: int
    already_imported: bool
    _file: Path = field(repr=False)
    _directory: Path = field(repr=False)
    _digest: str = field(repr=False)
    _personal_consent: bool = field(repr=False)

    @property
    def invalid_rows(self) -> int:
        return len(self.issues)


@dataclass(frozen=True, slots=True)
class ImportResult:
    batch_id: int = field(repr=False)
    inserted_rows: int
    matched_rows: int
    ambiguous_rows: int
    already_imported: bool


@dataclass(frozen=True, slots=True)
class ImportBatch:
    batch_id: int = field(repr=False)
    timezone: str
    row_count: int
    imported_at: datetime = field(repr=False)


@dataclass(frozen=True, slots=True)
class BatchRow:
    position: int
    occurrence: int
    observation_id: str = field(repr=False)


@dataclass(frozen=True, slots=True)
class ObservationPage:
    observations: tuple[StatementObservation, ...] = field(repr=False)
    next_before_id: int | None = field(repr=False)
