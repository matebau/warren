"""Read-only loaders for Warren's 4 real on-device data stores (stdlib sqlite3 + json)."""

from __future__ import annotations

import csv
import io
import json
import sqlite3
import sys
from collections.abc import Sequence
from contextlib import closing
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from importlib.resources import files
from pathlib import Path


@dataclass(frozen=True, slots=True)
class FinanceTx:
    day: date
    started_local: str
    merchant: str
    amount_major: float  # Always positive magnitude for outflows
    signed_minor: int
    fee_minor: int
    currency: str
    classification: str
    direction: str
    status: str

    @property
    def is_completed_outflow(self) -> bool:
        st = self.status.strip().lower()
        if st not in {"completed", "booked", "posted", "confirmed"}:
            return False
        return self.signed_minor < 0 or self.direction.strip().lower() in {"out", "debit", "outflow", "outgoing"}


@dataclass(frozen=True, slots=True)
class ReceiptItemRecord:
    name: str
    quantity: float | None
    unit: str | None
    unit_price: float | None
    line_total: float | None


@dataclass(frozen=True, slots=True)
class ReceiptRecord:
    day: date | None
    merchant: str
    total: float | None
    currency: str
    items: tuple[ReceiptItemRecord, ...]


@dataclass(frozen=True, slots=True)
class CalendarRecord:
    event_id: str
    title: str
    start: datetime
    end: datetime
    is_all_day: bool
    location: str
    source: str

    @property
    def duration_minutes(self) -> int:
        return max(0, int((self.end - self.start).total_seconds() // 60))


@dataclass(frozen=True, slots=True)
class FreeWindow:
    start: datetime
    end: datetime
    duration_minutes: int


@dataclass(frozen=True, slots=True)
class HealthDay:
    day: date
    steps: int | None = None
    sleep_hours: float | None = None
    exercise_minutes: int | None = None


def _parse_iso_date(raw: str | None) -> date | None:
    if not raw:
        return None
    s = str(raw).strip()
    if len(s) >= 10:
        try:
            return date.fromisoformat(s[:10])
        except ValueError:
            return None
    return None


def _parse_iso_dt(raw: str | None) -> datetime | None:
    if not raw:
        return None
    s = str(raw).strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(s)
    except ValueError:
        return None


def _open_readonly(path: Path) -> sqlite3.Connection:
    resolved = path.resolve()
    try:
        return sqlite3.connect(resolved.as_uri() + "?mode=ro", uri=True, timeout=2.0)
    except sqlite3.Error:
        return sqlite3.connect(str(resolved), timeout=2.0)


def _list_finance_dbs(storage_root: Path) -> list[Path]:
    finance_dir = storage_root / "finance-statements"
    if not finance_dir.is_dir():
        return []
    ordered: list[Path] = []
    seen: set[Path] = set()
    preferred = [
        finance_dir / "revolut-statement-personal-v1.sqlite3",
        finance_dir / "personal-revolut-v1.sqlite3",
        finance_dir / "revolut-statement-synthetic-v1.sqlite3",
        finance_dir / "demo-statement-v1.sqlite3",
    ]
    for candidate in preferred:
        if candidate.is_file():
            resolved = candidate.resolve()
            if resolved not in seen:
                ordered.append(candidate)
                seen.add(resolved)
    for candidate in sorted(finance_dir.glob("*.sqlite3")):
        if candidate.is_file():
            resolved = candidate.resolve()
            if resolved not in seen:
                ordered.append(candidate)
                seen.add(resolved)
    return ordered


def _read_finance_db(db_path: Path) -> list[FinanceTx]:
    rows: list[FinanceTx] = []
    try:
        with closing(_open_readonly(db_path)) as db:
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if "statement_observation" not in tables:
                return []
            cursor = db.execute(
                """
                SELECT started_local, description, amount_minor, fee_minor, currency,
                       classification, direction, status
                FROM statement_observation
                ORDER BY started_local ASC
                """
            )
            for started_local, desc, amt_minor, fee_minor, curr, cls, direction, status in cursor.fetchall():
                d = _parse_iso_date(started_local)
                if d is None:
                    continue
                amt_int = int(amt_minor or 0)
                rows.append(
                    FinanceTx(
                        day=d,
                        started_local=str(started_local or ""),
                        merchant=str(desc or "").strip() or "Unknown merchant",
                        amount_major=abs(amt_int) / 100.0,
                        signed_minor=amt_int,
                        fee_minor=int(fee_minor or 0),
                        currency=str(curr or "HUF").upper(),
                        classification=str(cls or ""),
                        direction=str(direction or ""),
                        status=str(status or ""),
                    )
                )
    except (OSError, sqlite3.Error):
        return []
    return rows


def _read_legacy_json_statements(storage_root: Path) -> list[FinanceTx]:
    """Also read any legacy JSON statements saved under statements/*.json."""
    stmt_dir = storage_root / "statements"
    if not stmt_dir.is_dir():
        return []
    rows: list[FinanceTx] = []
    for path in sorted(stmt_dir.glob("*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                continue
        except (OSError, ValueError):
            continue
        for raw_tx in data.get("transactions") or []:
            if not isinstance(raw_tx, dict):
                continue
            d = _parse_iso_date(raw_tx.get("date"))
            if d is None or raw_tx.get("amount") is None:
                continue
            try:
                amt = float(raw_tx["amount"])
            except (TypeError, ValueError):
                continue
            signed_minor = int(round(amt * 100))
            rows.append(
                FinanceTx(
                    day=d,
                    started_local=d.isoformat(),
                    merchant=str(raw_tx.get("description") or "Unknown merchant").strip() or "Unknown merchant",
                    amount_major=abs(amt),
                    signed_minor=signed_minor,
                    fee_minor=0,
                    currency=str(raw_tx.get("currency") or "HUF").upper(),
                    classification="statement",
                    direction="out" if signed_minor < 0 else "in",
                    status="completed",
                )
            )
    return rows


_SAMPLE_MARKER = "finance-sample-v1.initialized"
_SAMPLE_CSV_NAME = "warren_demo_revolut_huf.csv"


def ensure_sample_finance_seeded(storage_root: Path) -> None:
    """Lazily seed the bundled Revolut sample SQLite DB once if neither marker nor synthetic DB exists."""
    root = Path(storage_root)
    if (root / _SAMPLE_MARKER).is_file():
        return
    synth_db = root / "finance-statements" / "revolut-statement-synthetic-v1.sqlite3"
    if synth_db.is_file():
        return

    app_dir = Path(__file__).resolve().parent.parent
    ext_src = app_dir / "extensions" / "warren_finance_notifications" / "src"
    added_paths: list[str] = []
    for candidate in (app_dir, ext_src):
        s = str(candidate)
        if candidate.is_dir() and s not in sys.path:
            sys.path.insert(0, s)
            added_paths.append(s)
    try:
        from finance_dashboard_model import seed_sample
        from statement_import import StatementStore

        store = StatementStore(root / "finance-statements")
        seed_sample(store, root)
    except Exception:
        # Fall back cleanly to _read_bundled_sample_csv() if StatementStore isn't available or rejects timestamps.
        pass
    finally:
        for s in added_paths:
            if s in sys.path:
                sys.path.remove(s)


def _read_bundled_sample_csv() -> list[FinanceTx]:
    """Pure-stdlib fallback reader for the bundled Revolut sample CSV when SQLite seeding cannot run."""
    csv_text: str | None = None
    try:
        asset = files("warren_finance_notifications").joinpath("assets", _SAMPLE_CSV_NAME)
        csv_text = asset.read_bytes().decode("utf-8-sig")
    except Exception:
        fallback_path = (
            Path(__file__).resolve().parent.parent
            / "extensions"
            / "warren_finance_notifications"
            / "src"
            / "warren_finance_notifications"
            / "assets"
            / _SAMPLE_CSV_NAME
        )
        if fallback_path.is_file():
            try:
                csv_text = fallback_path.read_bytes().decode("utf-8-sig")
            except OSError:
                csv_text = None
    if not csv_text:
        return []

    rows: list[FinanceTx] = []
    for rec in csv.DictReader(io.StringIO(csv_text)):
        started = str(rec.get("Started Date") or "").strip()
        d = _parse_iso_date(started)
        if d is None:
            continue
        try:
            amt = float(rec.get("Amount") or 0)
            fee = float(rec.get("Fee") or 0)
        except (TypeError, ValueError):
            continue
        signed_minor = int(round(amt * 100))
        fee_minor = max(0, int(round(fee * 100)))
        raw_type = str(rec.get("Type") or "").strip()
        raw_state = str(rec.get("State") or "").strip().lower()
        direction = "outgoing" if signed_minor < 0 else "incoming" if signed_minor > 0 else "neutral"
        cls = "card_purchase" if (raw_type == "Card Payment" and signed_minor < 0) else raw_type.lower()
        rows.append(
            FinanceTx(
                day=d,
                started_local=started,
                merchant=str(rec.get("Description") or "").strip() or "Unknown merchant",
                amount_major=abs(signed_minor) / 100.0,
                signed_minor=signed_minor,
                fee_minor=fee_minor,
                currency=str(rec.get("Currency") or "HUF").strip().upper() or "HUF",
                classification=cls,
                direction=direction,
                status=raw_state,
            )
        )
    rows.sort(key=lambda t: (t.day, t.started_local, t.merchant))
    return rows


def load_finance_observations_with_source(
    storage_root: Path, *, include_sample: bool = True
) -> tuple[list[FinanceTx], str]:
    """Read finance rows, returning (transactions, source_kind) where source_kind is 'personal'|'sample'|'none'."""
    root = Path(storage_root)

    # 1. Personal Revolut SQLite DBs take priority over sample data
    personal_rows: list[FinanceTx] = []
    seen_keys: set[tuple[str, str, int, str]] = set()
    for db_path in _list_finance_dbs(root):
        if "personal" not in db_path.stem.lower():
            continue
        for tx in _read_finance_db(db_path):
            dedup_key = (tx.started_local, tx.merchant, tx.signed_minor, tx.currency)
            if dedup_key not in seen_keys:
                seen_keys.add(dedup_key)
                personal_rows.append(tx)
    if personal_rows:
        personal_rows.sort(key=lambda t: (t.day, t.started_local, t.merchant))
        return personal_rows, "personal"

    # 2. Legacy personal JSON statements
    legacy_rows: list[FinanceTx] = []
    for tx in _read_legacy_json_statements(root):
        dedup_key = (tx.started_local, tx.merchant, tx.signed_minor, tx.currency)
        if dedup_key not in seen_keys:
            seen_keys.add(dedup_key)
            legacy_rows.append(tx)
    if legacy_rows:
        legacy_rows.sort(key=lambda t: (t.day, t.started_local, t.merchant))
        return legacy_rows, "personal"

    if not include_sample:
        return [], "none"

    # 3. Sample / synthetic SQLite DBs (auto-seeding once if never initialized yet)
    ensure_sample_finance_seeded(root)
    sample_rows: list[FinanceTx] = []
    for db_path in _list_finance_dbs(root):
        if "personal" in db_path.stem.lower():
            continue
        for tx in _read_finance_db(db_path):
            dedup_key = (tx.started_local, tx.merchant, tx.signed_minor, tx.currency)
            if dedup_key not in seen_keys:
                seen_keys.add(dedup_key)
                sample_rows.append(tx)
    if sample_rows:
        sample_rows.sort(key=lambda t: (t.day, t.started_local, t.merchant))
        return sample_rows, "sample"

    # 4. Pure-CSV fallback if SQLite seeding couldn't run and sample wasn't explicitly cleared
    synth_db = root / "finance-statements" / "revolut-statement-synthetic-v1.sqlite3"
    if not (root / _SAMPLE_MARKER).is_file() and not synth_db.is_file():
        csv_rows = _read_bundled_sample_csv()
        if csv_rows:
            return csv_rows, "sample"

    return [], "none"


def load_finance_observations(storage_root: Path, *, include_sample: bool = True) -> list[FinanceTx]:
    """Read transactions across ALL finance SQLite stores (personal + synthetic fallback) & legacy JSON."""
    rows, _source = load_finance_observations_with_source(storage_root, include_sample=include_sample)
    return rows


def load_receipts(storage_root: Path) -> list[ReceiptRecord]:
    """Read receipt-*.json files written by read_receipt.py (no pydantic dependency required)."""
    receipts_dir = storage_root / "receipts"
    if not receipts_dir.is_dir():
        return []
    records: list[ReceiptRecord] = []
    for path in sorted(receipts_dir.glob("receipt-*.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, dict):
                continue
        except (OSError, ValueError):
            continue
        items: list[ReceiptItemRecord] = []
        for raw_item in data.get("items") or []:
            if not isinstance(raw_item, dict):
                continue
            name = str(raw_item.get("name") or "").strip()
            if not name:
                continue
            items.append(
                ReceiptItemRecord(
                    name=name,
                    quantity=float(raw_item["quantity"]) if raw_item.get("quantity") is not None else None,
                    unit=str(raw_item["unit"]).strip() if raw_item.get("unit") else None,
                    unit_price=float(raw_item["unit_price"]) if raw_item.get("unit_price") is not None else None,
                    line_total=float(raw_item["line_total"]) if raw_item.get("line_total") is not None else None,
                )
            )
        total_val = float(data["total"]) if data.get("total") is not None else None
        records.append(
            ReceiptRecord(
                day=_parse_iso_date(data.get("date")),
                merchant=str(data.get("merchant") or "Unknown merchant").strip() or "Unknown merchant",
                total=total_val,
                currency=str(data.get("currency") or "HUF").upper(),
                items=tuple(items),
            )
        )
    return records


def load_calendar_events(storage_root: Path) -> list[CalendarRecord]:
    """Read calendar_events from calendar/calendar.sqlite3."""
    db_path = storage_root / "calendar" / "calendar.sqlite3"
    if not db_path.is_file():
        return []
    events: list[CalendarRecord] = []
    try:
        with closing(_open_readonly(db_path)) as db:
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if "calendar_events" not in tables:
                return []
            rows = db.execute(
                "SELECT id, title, start_iso, end_iso, is_all_day, location, source "
                "FROM calendar_events ORDER BY start_iso ASC"
            ).fetchall()
            for eid, title, s_iso, e_iso, all_day, loc, src in rows:
                s_dt = _parse_iso_dt(s_iso)
                e_dt = _parse_iso_dt(e_iso)
                if s_dt is None or e_dt is None:
                    continue
                events.append(
                    CalendarRecord(
                        event_id=str(eid),
                        title=str(title or "Untitled event").strip(),
                        start=s_dt,
                        end=e_dt,
                        is_all_day=bool(all_day),
                        location=str(loc or "").strip(),
                        source=str(src or "phone"),
                    )
                )
    except (OSError, sqlite3.Error):
        return []
    return events


def compute_free_windows(
    day_events: Sequence[CalendarRecord],
    day: date,
    *,
    waking_start_hour: int = 8,
    waking_end_hour: int = 22,
    min_minutes: int = 45,
) -> list[FreeWindow]:
    """Compute unoccupied waking-hours gaps on `day` (ignoring all-day reminders)."""
    tz = day_events[0].start.tzinfo if day_events else None
    win_start = datetime.combine(day, time(waking_start_hour, 0), tzinfo=tz)
    win_end = datetime.combine(day, time(waking_end_hour, 0), tzinfo=tz)

    busy: list[tuple[datetime, datetime]] = []
    for ev in day_events:
        if ev.is_all_day:
            continue
        s = ev.start.replace(tzinfo=tz) if ev.start.tzinfo != tz else ev.start
        e = ev.end.replace(tzinfo=tz) if ev.end.tzinfo != tz else ev.end
        s = max(s, win_start)
        e = min(e, win_end)
        if e > s:
            busy.append((s, e))

    busy.sort()
    merged: list[tuple[datetime, datetime]] = []
    for s, e in busy:
        if merged and s <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))
        else:
            merged.append((s, e))

    slots: list[FreeWindow] = []
    cursor = win_start
    for s, e in merged:
        if s > cursor:
            mins = int((s - cursor).total_seconds() // 60)
            if mins >= min_minutes:
                slots.append(FreeWindow(cursor, s, mins))
        cursor = max(cursor, e)
    if win_end > cursor:
        mins = int((win_end - cursor).total_seconds() // 60)
        if mins >= min_minutes:
            slots.append(FreeWindow(cursor, win_end, mins))
    return slots


def _read_health_db(db_path: Path) -> dict[date, HealthDay]:
    steps_by_day: dict[date, int | None] = {}
    sleep_by_day: dict[date, float | None] = {}
    exercise_by_day: dict[date, int | None] = {}
    all_days: set[date] = set()

    try:
        with closing(_open_readonly(db_path)) as db:
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if "daily" in tables:
                for metric, day_str, val in db.execute("SELECT metric, day, value FROM daily").fetchall():
                    d = _parse_iso_date(day_str)
                    if d is None:
                        continue
                    all_days.add(d)
                    m = str(metric).strip().lower()
                    if m == "steps":
                        steps_by_day[d] = int(val) if val is not None else None
                    elif m == "sleep":
                        sleep_by_day[d] = round(int(val) / 3600.0, 2) if val is not None else None
                    elif m == "exercise":
                        exercise_by_day[d] = int(round(int(val) / 60.0)) if val is not None else None

            # Prefer derived_sleep.wake_duration_seconds when available (matches SLEEP-FEATURES.md)
            if "derived_sleep" in tables:
                for day_str, wake_sec, status in db.execute(
                    "SELECT day, wake_duration_seconds, status FROM derived_sleep"
                ).fetchall():
                    d = _parse_iso_date(day_str)
                    if d is None:
                        continue
                    all_days.add(d)
                    if wake_sec is not None and str(status).lower() in {"ok", "complete", "partial"}:
                        sleep_by_day[d] = round(int(wake_sec) / 3600.0, 2)
    except (OSError, sqlite3.Error):
        return {}

    return {
        d: HealthDay(
            day=d,
            steps=steps_by_day.get(d),
            sleep_hours=sleep_by_day.get(d),
            exercise_minutes=exercise_by_day.get(d),
        )
        for d in sorted(all_days)
    }


def load_health_days(storage_root: Path, *, include_sample: bool = True) -> dict[date, HealthDay]:
    """Read daily aggregates and derived_sleep from warren_health_connect SQLite cache.

    Checks the personal DBs first (Apple Health on iOS, then an imported Apple Health export,
    then the Health Connect toolbox on Android) and
    falls back to the demo-seeder DB when include_sample=True, so an empty initialized SQLite
    file never shadows a populated one.
    """
    personal = ("healthkit-history-v1.sqlite3", "health-export-history-v1.sqlite3", "toolbox-history-v1.sqlite3")
    candidates = personal + (("demo-seeder-history-v1.sqlite3",) if include_sample else ())
    fallback: dict[date, HealthDay] = {}
    for name in candidates:
        db_path = storage_root / name
        if not db_path.is_file():
            continue
        parsed = _read_health_db(db_path)
        if any(
            h.steps is not None or h.sleep_hours is not None or h.exercise_minutes is not None
            for h in parsed.values()
        ):
            return parsed
        if parsed and not fallback:
            fallback = parsed
    return fallback
