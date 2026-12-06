"""Source-scoped SQLite persistence and import approval boundary."""

import hashlib
import json
import sqlite3
from collections import Counter, defaultdict
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

from .models import (
    FORMAT, PARSER_VERSION, SCHEMA_VERSION, BatchRow, ImportBatch, ImportPreview, ImportResult, ObservationPage, Scope,
    StatementError, StatementObservation, StatementRow, WallTime,
)
from .parser import MAX_MINOR, confirmed_zone, parse_content, read_content


_APPLICATION_IDS = {"synthetic": 0x57525301, "personal": 0x57525302}
_SCHEMA = (
    """CREATE TABLE account_scope (
        account TEXT PRIMARY KEY,
        timezone TEXT NOT NULL
    )""",
    """CREATE TABLE import_batch (
        _id INTEGER PRIMARY KEY AUTOINCREMENT,
        account TEXT NOT NULL REFERENCES account_scope(account) ON DELETE CASCADE,
        content_hash TEXT NOT NULL,
        timezone TEXT NOT NULL,
        source_format TEXT NOT NULL,
        parser_version INTEGER NOT NULL,
        imported_at TEXT NOT NULL,
        row_count INTEGER NOT NULL,
        UNIQUE (account, content_hash),
        UNIQUE (account, _id)
    )""",
    """CREATE TABLE statement_observation (
        _id INTEGER PRIMARY KEY AUTOINCREMENT,
        account TEXT NOT NULL REFERENCES account_scope(account) ON DELETE CASCADE,
        observation_id TEXT NOT NULL UNIQUE,
        first_batch INTEGER NOT NULL,
        source_row INTEGER NOT NULL,
        fingerprint TEXT NOT NULL,
        occurrence INTEGER NOT NULL CHECK (occurrence > 0),
        anchor TEXT NOT NULL,
        review_marked_at TEXT,
        product TEXT NOT NULL,
        currency TEXT NOT NULL CHECK (currency IN ('EUR', 'HUF', 'USD')),
        raw_type TEXT NOT NULL,
        raw_state TEXT NOT NULL,
        classification TEXT NOT NULL,
        direction TEXT NOT NULL,
        status TEXT NOT NULL,
        description TEXT NOT NULL,
        amount_minor INTEGER NOT NULL,
        fee_minor INTEGER NOT NULL CHECK (fee_minor >= 0),
        balance_minor INTEGER NOT NULL,
        started_local TEXT NOT NULL,
        started_utc TEXT,
        started_resolution TEXT NOT NULL,
        completed_local TEXT NOT NULL,
        completed_utc TEXT,
        completed_resolution TEXT NOT NULL,
        UNIQUE (account, fingerprint, occurrence),
        UNIQUE (account, _id),
        FOREIGN KEY (account, first_batch) REFERENCES import_batch(account, _id) ON DELETE CASCADE
    )""",
    "CREATE INDEX statement_anchor ON statement_observation(account, anchor)",
    "CREATE INDEX statement_local_date ON statement_observation(account, started_local)",
    """CREATE TABLE batch_row (
        account TEXT NOT NULL,
        batch_id INTEGER NOT NULL,
        source_row INTEGER NOT NULL,
        observation_row INTEGER NOT NULL,
        PRIMARY KEY (batch_id, source_row),
        FOREIGN KEY (account, batch_id) REFERENCES import_batch(account, _id) ON DELETE CASCADE,
        FOREIGN KEY (account, observation_row) REFERENCES statement_observation(account, _id) ON DELETE CASCADE
    )""",
    "CREATE INDEX batch_observation ON batch_row(account, observation_row)",
)
_INSERT_OBSERVATION = """INSERT INTO statement_observation (
    account, observation_id, first_batch, source_row, fingerprint, occurrence, anchor, review_marked_at,
    product, currency, raw_type, raw_state, classification, direction, status, description, amount_minor, fee_minor,
    balance_minor, started_local, started_utc, started_resolution, completed_local, completed_utc, completed_resolution
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"""


@dataclass(frozen=True, slots=True)
class _Candidate:
    row: StatementRow
    fingerprint: str
    anchor: str
    occurrence: int
    prior_id: int | None
    review: bool


@dataclass(frozen=True, slots=True)
class _Plan:
    candidates: tuple[_Candidate, ...]

    @property
    def matched(self) -> int:
        return sum(item.prior_id is not None for item in self.candidates)

    @property
    def ambiguous(self) -> int:
        return sum(item.review for item in self.candidates)


class StatementStore:
    """Open one local connection per operation. The caller supplies a private directory."""

    def __init__(self, directory: str | Path) -> None:
        self.directory = Path(directory).absolute()

    def preview_statement(
        self, file: str | Path, *, timezone: str, scope: Scope, personal_consent: bool = False,
    ) -> ImportPreview:
        _check_scope(scope)
        if scope.dataset_scope == "personal" and personal_consent is not True:
            raise StatementError("personal_consent_required")
        zone = confirmed_zone(timezone)
        try:
            path = Path(file).absolute()
        except (ValueError, TypeError, OSError):
            raise StatementError("file_unreadable") from None
        content, digest = read_content(path)
        parsed = parse_content(content, zone, now=datetime.now(UTC))
        with self._connection(scope) as db:
            _require_timezone(db, scope, timezone)
            plan = _plan(db, scope, timezone, parsed.rows)
            prior = _prior_batch(db, scope, digest)

        dates = [row.started.local_date for row in parsed.rows]
        unresolved = sum(time.utc is None for row in parsed.rows for time in (row.started, row.completed))
        return ImportPreview(
            scope, timezone, len(parsed.rows), tuple(sorted({row.currency for row in parsed.rows})),
            parsed.type_counts, parsed.state_counts, min(dates, default=None), max(dates, default=None),
            parsed.issues, parsed.balance_warnings, unresolved, plan.matched, plan.ambiguous, prior is not None,
            path, self.directory, digest, personal_consent is True,
        )

    def commit_import(self, preview: ImportPreview, *, confirmed: bool = False) -> ImportResult:
        if confirmed is not True:
            raise StatementError("import_confirmation_required")
        if not isinstance(preview, ImportPreview) or preview.issues or preview._directory != self.directory:
            raise StatementError("invalid_preview")
        scope = preview.scope
        _check_scope(scope)
        if scope.dataset_scope == "personal" and preview._personal_consent is not True:
            raise StatementError("personal_consent_required")
        zone = confirmed_zone(preview.timezone)
        content, digest = read_content(preview._file)
        if digest != preview._digest:
            raise StatementError("file_changed_after_preview")
        parsed = parse_content(content, zone, now=datetime.now(UTC))
        if parsed.issues or len(parsed.rows) != preview.accepted_rows:
            raise StatementError("invalid_preview")

        with self._connection(scope, write=True) as db:
            _require_timezone(db, scope, preview.timezone)
            prior = _prior_batch(db, scope, digest)
            plan = _plan(db, scope, preview.timezone, parsed.rows)
            if prior is not None:
                return ImportResult(prior, 0, len(parsed.rows), plan.ambiguous, True)
            if plan.matched != preview.duplicate_rows or plan.ambiguous != preview.ambiguous_rows:
                raise StatementError("scope_changed_after_preview")

            db.execute("INSERT OR IGNORE INTO account_scope VALUES (?, ?)", (scope.account_scope, preview.timezone))
            imported_at = _instant_text(datetime.now(UTC))
            batch = db.execute(
                """INSERT INTO import_batch(account, content_hash, timezone, source_format, parser_version, imported_at, row_count)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (scope.account_scope, digest, preview.timezone, FORMAT, PARSER_VERSION,
                 imported_at, len(parsed.rows)),
            ).lastrowid
            _write_plan(db, scope, batch, plan, imported_at)
            return ImportResult(batch, len(parsed.rows) - plan.matched, plan.matched, plan.ambiguous, False)

    def read_statement_observations(
        self, scope: Scope, *, start_date: date | None = None, end_date: date | None = None,
        before_id: int | None = None, limit: int = 100, purchases_only: bool = False, known_by: datetime | None = None,
    ) -> ObservationPage:
        """Filter by selected-zone started calendar date or actual local import availability."""
        _check_scope(scope)
        if type(limit) is not int or not 1 <= limit <= 500:
            raise StatementError("invalid_page_limit")
        if before_id is not None:
            _validate_id(before_id, "invalid_cursor")
        if any(value is not None and type(value) is not date for value in (start_date, end_date)):
            raise StatementError("invalid_date_range")
        if start_date is not None and end_date is not None and start_date >= end_date:
            raise StatementError("invalid_date_range")
        known_text = _validate_cutoff(known_by)

        filters = ["o.account=?"]
        values: list[str | int] = [scope.account_scope]
        for expression, value in (
            ("o.started_local>=?", start_date.isoformat() if start_date is not None else None),
            ("o.started_local<?", end_date.isoformat() if end_date is not None else None),
            ("o._id<?", before_id),
            ("b.imported_at<=?", known_text),
        ):
            if value is not None:
                filters.append(expression)
                values.append(value)
        if purchases_only:
            filters.append("o.classification='card_purchase' AND o.status='completed'")
        conditions = " AND ".join(filters)
        with self._connection(scope) as db:
            if db is None:
                return ObservationPage((), None)
            rows = db.execute(
                f"""SELECT o.*, b.imported_at, b.timezone FROM statement_observation AS o
                    JOIN import_batch AS b ON b.account=o.account AND b._id=o.first_batch
                    WHERE {conditions} ORDER BY o._id DESC LIMIT ?""",
                (*values, limit + 1),
            ).fetchall()

        observations = tuple(_observation(scope, row, known_text) for row in rows[:limit])
        return ObservationPage(observations, rows[limit - 1]["_id"] if len(rows) > limit else None)

    def statement_date_bounds(self, scope: Scope) -> tuple[date, date] | None:
        """Return inclusive started dates of saved observations for this account."""
        _check_scope(scope)
        with self._connection(scope) as db:
            if db is None:
                return None
            first, last = db.execute(
                "SELECT MIN(started_local), MAX(started_local) FROM statement_observation WHERE account=?",
                (scope.account_scope,),
            ).fetchone()
        return (date.fromisoformat(first[:10]), date.fromisoformat(last[:10])) if first is not None else None

    def list_import_batches(self, scope: Scope) -> tuple[ImportBatch, ...]:
        _check_scope(scope)
        with self._connection(scope) as db:
            if db is None:
                return ()
            rows = db.execute(
                "SELECT _id, timezone, row_count, imported_at FROM import_batch WHERE account=? ORDER BY _id DESC",
                (scope.account_scope,),
            ).fetchall()
        return tuple(ImportBatch(row[0], row[1], row[2], datetime.fromisoformat(row[3])) for row in rows)

    def read_batch_rows(self, scope: Scope, batch_id: int) -> tuple[BatchRow, ...]:
        """Read provenance for every source record in one imported content batch."""
        _check_scope(scope)
        _validate_id(batch_id, "invalid_batch")
        with self._connection(scope) as db:
            if db is None:
                return ()
            rows = db.execute(
                """SELECT r.source_row, o.occurrence, o.observation_id FROM batch_row AS r
                   JOIN statement_observation AS o ON o.account=r.account AND o._id=r.observation_row
                   WHERE r.account=? AND r.batch_id=? ORDER BY r.source_row""",
                (scope.account_scope, batch_id),
            ).fetchall()
        return tuple(BatchRow(*row) for row in rows)

    def delete_import_batch(self, scope: Scope, batch_id: int, *, confirmed: bool = False) -> bool:
        """Remove one import and retain transactions that also appear in other imports."""
        _check_scope(scope)
        _validate_id(batch_id, "invalid_batch")
        if confirmed is not True:
            raise StatementError("delete_confirmation_required")
        account = scope.account_scope
        with self._connection(scope, write=True, create=False) as db:
            if db is None:
                return False
            # Move shared transactions before deleting their first batch cascades.
            db.execute(
                """UPDATE statement_observation AS o
                   SET (first_batch, source_row) = (
                       SELECT r.batch_id, r.source_row FROM batch_row AS r
                       WHERE r.account=o.account AND r.observation_row=o._id AND r.batch_id<>:batch
                       ORDER BY r.batch_id, r.source_row LIMIT 1
                   )
                   WHERE o.account=:account AND o.first_batch=:batch AND EXISTS (
                       SELECT 1 FROM batch_row AS r
                       WHERE r.account=o.account AND r.observation_row=o._id AND r.batch_id<>:batch
                   )""",
                {"account": account, "batch": batch_id},
            )
            deleted = db.execute("DELETE FROM import_batch WHERE account=? AND _id=?", (account, batch_id)).rowcount
            if not deleted:
                return False
            db.execute(
                """UPDATE statement_observation AS o SET review_marked_at=NULL
                   WHERE o.account=? AND o.review_marked_at IS NOT NULL AND NOT EXISTS (
                       SELECT 1 FROM statement_observation AS other
                       WHERE other.account=o.account AND other.anchor=o.anchor AND other._id<>o._id
                   )""",
                (account,),
            )
            db.execute(
                """DELETE FROM account_scope WHERE account=?
                   AND NOT EXISTS (SELECT 1 FROM import_batch WHERE import_batch.account=account_scope.account)""",
                (account,),
            )
            return True

    def clear_scope(self, scope: Scope, *, confirmed: bool = False) -> int:
        _check_scope(scope)
        if confirmed is not True:
            raise StatementError("clear_confirmation_required")
        with self._connection(scope, write=True, create=False) as db:
            if db is None:
                return 0
            count = db.execute(
                "SELECT COUNT(*) FROM statement_observation WHERE account=?", (scope.account_scope,),
            ).fetchone()[0]
            db.execute("DELETE FROM account_scope WHERE account=?", (scope.account_scope,))
            return count

    @contextmanager
    def _connection(self, scope: Scope, *, write: bool = False, create: bool = True):
        path = self.directory / f"revolut-statement-{scope.dataset_scope}-v1.sqlite3"
        db = None
        try:
            if (not write or not create) and not path.exists():
                yield None
                return
            if write and create:
                self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
            mode = "rwc" if write and create else "rw" if write else "ro"
            db = sqlite3.connect(path.as_uri() + f"?mode={mode}", uri=True, isolation_level=None)
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            if write:
                db.execute("PRAGMA secure_delete=ON")
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            ready = _verify_schema(db, scope, initialize=write and create)
            yield db if ready else None
            db.commit()
        except (sqlite3.Error, OSError):
            raise StatementError("storage_unavailable") from None
        finally:
            # Close rolls back any uncommitted transaction, including approval or identity conflicts.
            if db is not None:
                db.close()


def _verify_schema(db: sqlite3.Connection, scope: Scope, *, initialize: bool) -> bool:
    version = db.execute("PRAGMA user_version").fetchone()[0]
    application_id = db.execute("PRAGMA application_id").fetchone()[0]
    expected_id = _APPLICATION_IDS[scope.dataset_scope]
    if version == SCHEMA_VERSION and application_id == expected_id:
        return True
    if version == 0 and application_id == 0 and db.execute("SELECT COUNT(*) FROM sqlite_schema").fetchone()[0] == 0:
        if not initialize:
            return False
        for statement in _SCHEMA:
            db.execute(statement)
        db.execute(f"PRAGMA application_id={expected_id}")
        db.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
        return True
    raise StatementError("unsupported_storage_schema")


def _check_scope(scope: Scope) -> None:
    if not isinstance(scope, Scope):
        raise StatementError("invalid_scope")


def _require_timezone(db: sqlite3.Connection | None, scope: Scope, timezone: str) -> None:
    if db is None:
        return
    row = db.execute("SELECT timezone FROM account_scope WHERE account=?", (scope.account_scope,)).fetchone()
    if row is not None and row[0] != timezone:
        raise StatementError("account_timezone_conflict")


def _prior_batch(db: sqlite3.Connection | None, scope: Scope, digest: str) -> int | None:
    if db is None:
        return None
    row = db.execute(
        "SELECT _id FROM import_batch WHERE account=? AND content_hash=?", (scope.account_scope, digest),
    ).fetchone()
    return row[0] if row is not None else None


def _plan(db: sqlite3.Connection | None, scope: Scope, timezone: str, rows: tuple[StatementRow, ...]) -> _Plan:
    keys: list[tuple[str, str]] = []
    fingerprints_per_anchor: dict[str, set[str]] = defaultdict(set)
    counts: Counter[str] = Counter()
    for row in rows:
        anchor = _hash(scope.dataset_scope, scope.account_scope, timezone, row.product, row.currency,
                       row.raw_type, row.started.raw, row.description, row.amount_minor)
        fingerprint = _hash(anchor, row.completed.raw, row.fee_minor, row.balance_minor, row.raw_state)
        keys.append((anchor, fingerprint))
        fingerprints_per_anchor[anchor].add(fingerprint)
        counts[fingerprint] += 1

    existing: dict[tuple[str, int], int] = {}
    prior_counts: Counter[str] = Counter()
    if db is not None:
        anchors = list(fingerprints_per_anchor)
        for start in range(0, len(anchors), 500):
            chunk = anchors[start:start + 500]
            placeholders = ",".join("?" for _ in chunk)
            for prior in db.execute(
                f"""SELECT _id, anchor, fingerprint, occurrence FROM statement_observation
                    WHERE account=? AND anchor IN ({placeholders})""",
                (scope.account_scope, *chunk),
            ):
                existing[(prior["fingerprint"], prior["occurrence"])] = prior["_id"]
                fingerprints_per_anchor[prior["anchor"]].add(prior["fingerprint"])
                prior_counts[prior["fingerprint"]] += 1

    seen: Counter[str] = Counter()
    candidates = []
    for row, (anchor, fingerprint) in zip(rows, keys, strict=True):
        seen[fingerprint] += 1
        occurrence = seen[fingerprint]
        review = len(fingerprints_per_anchor[anchor]) > 1 or max(counts[fingerprint], prior_counts[fingerprint]) > 1
        candidates.append(_Candidate(row, fingerprint, anchor, occurrence, existing.get((fingerprint, occurrence)), review))
    return _Plan(tuple(candidates))


def _write_plan(db: sqlite3.Connection, scope: Scope, batch: int, plan: _Plan, imported_at: str) -> None:
    account = scope.account_scope
    for candidate in plan.candidates:
        row = candidate.row
        row_id = candidate.prior_id
        if row_id is None:
            row_id = db.execute(_INSERT_OBSERVATION, (
                account, _hash(candidate.fingerprint, candidate.occurrence), batch, row.position,
                candidate.fingerprint, candidate.occurrence, candidate.anchor, imported_at if candidate.review else None,
                row.product, row.currency, row.raw_type, row.raw_state, row.classification, row.direction, row.status,
                row.description, row.amount_minor, row.fee_minor, row.balance_minor,
                row.started.raw, _instant_text(row.started.utc), row.started.resolution,
                row.completed.raw, _instant_text(row.completed.utc), row.completed.resolution,
            )).lastrowid
        db.execute("INSERT INTO batch_row VALUES (?, ?, ?, ?)", (account, batch, row.position, row_id))
    db.executemany(
        "UPDATE statement_observation SET review_marked_at=? WHERE account=? AND anchor=? AND review_marked_at IS NULL",
        ((imported_at, account, anchor) for anchor in {item.anchor for item in plan.candidates if item.review}),
    )


def _hash(*fields: str | int) -> str:
    data = json.dumps(fields, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def _validate_id(value: int, reason: str) -> None:
    if type(value) is not int or not 0 < value <= MAX_MINOR:
        raise StatementError(reason)


def _instant_text(value: datetime | None) -> str | None:
    return value.isoformat(timespec="microseconds") if value is not None else None


def _validate_cutoff(value: datetime | None) -> str | None:
    if value is None:
        return None
    try:
        if isinstance(value, datetime) and value.utcoffset() is not None:
            return _instant_text(value.astimezone(UTC))
    except (ValueError, OverflowError):
        pass
    raise StatementError("invalid_availability_cutoff")


def _observation(scope: Scope, data: sqlite3.Row, known_by: str | None) -> StatementObservation:
    def wall_time(prefix: str) -> WallTime:
        instant = data[f"{prefix}_utc"]
        return WallTime(data[f"{prefix}_local"], datetime.fromisoformat(instant) if instant else None,
                        data[f"{prefix}_resolution"])

    row = StatementRow(
        data["source_row"], data["product"], data["currency"], data["raw_type"], data["raw_state"],
        data["classification"], data["direction"], data["status"], data["description"], data["amount_minor"],
        data["fee_minor"], data["balance_minor"], wall_time("started"), wall_time("completed"),
    )
    review = data["review_marked_at"]
    return StatementObservation(
        data["observation_id"], scope, data["first_batch"], datetime.fromisoformat(data["imported_at"]),
        data["timezone"], row, review is not None and (known_by is None or review <= known_by),
    )
