"""Development-only validation of the supplied fictional finance bundle."""

import argparse
import asyncio
import csv
import hashlib
import io
import json
import tempfile
from collections import Counter
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from financial_ledger import DEMO_SCOPE, FinancialLedger, SourcePermissions
from statement_import import Scope, StatementStore


DIGEST = "bbf5bbae2bcecadf487bd0e4a7c2dee1fd11b37f724001e11b4a685f66861fc2"
MONTHS = {"2026-09": 163780, "2026-10": 188700, "2026-11": 139400, "2026-12": 37190}
EXPECTED = {
    "row_count": 225, "card_payment_count": 214, "transfer_count": 11,
    "opening_balance_huf": 175000, "closing_balance_huf": 80930,
    "total_debits_huf": 809070, "total_credits_huf": 715000, "card_purchase_spend_huf": 529070,
    "fees_huf": 0, "currency": "HUF", "timezone": "Europe/Budapest",
    "statement_observation_cutoff": "2026-12-05T19:00:00+01:00",
    "first_initiation": "2026-09-01T07:01:13+02:00", "last_initiation": "2026-12-04T20:31:56+01:00",
}


class FixtureMismatch(ValueError):
    pass


def require(condition, label):
    if not condition:
        raise FixtureMismatch(label)


def verify_csv(content, metadata, zone):
    require(hashlib.sha256(content).hexdigest() == metadata["csv_sha256"] == DIGEST, "checksum")
    require(metadata["synthetic"] is True and metadata["timestamp_timezone_explicit_for_this_fixture_only"] is True,
            "fictional_export_metadata")
    require(all(metadata[key] == expected for key, expected in EXPECTED.items()), "metadata_totals")
    require(metadata["monthly_card_purchase_spend_huf"] == MONTHS, "metadata_months")
    source = list(csv.DictReader(io.StringIO(content.decode("utf-8-sig"), newline="")))
    require(len(source) == 225, "source_row_count")
    require({row["Currency"] for row in source} == {"HUF"} and {row["State"] for row in source} == {"COMPLETED"},
            "source_currency_and_state")
    require(Counter(row["Type"] for row in source) == {"Card Payment": 214, "Transfer": 11}, "source_types")
    amounts = tuple(Decimal(row["Amount"]) for row in source)
    fees = tuple(Decimal(row["Fee"]) for row in source)
    balances = tuple(Decimal(row["Balance"]) for row in source)
    require(balances[0] - amounts[0] + fees[0] == 175000 and balances[-1] == 80930, "source_balance_endpoints")
    require(all(balances[i - 1] + amounts[i] - fees[i] == balances[i] for i in range(1, len(source))),
            "source_balance_continuity")
    require(sum(-amount for amount in amounts if amount < 0) == 809070, "source_debits")
    require(sum(amount for amount in amounts if amount > 0) == 715000 and all(fee == 0 for fee in fees),
            "source_credits_and_fees")
    started = tuple(datetime.fromisoformat(row["Started Date"]).replace(tzinfo=zone) for row in source)
    completed = tuple(datetime.fromisoformat(row["Completed Date"]).replace(tzinfo=zone) for row in source)
    require((min(started).isoformat(), max(started).isoformat())
            == (EXPECTED["first_initiation"], EXPECTED["last_initiation"]), "source_date_bounds")
    cutoff = datetime.fromisoformat(EXPECTED["statement_observation_cutoff"])
    require(all(instant <= cutoff for instant in completed), "source_cutoff")
    principal = Counter()
    for row, instant, amount in zip(source, started, amounts, strict=True):
        if row["Type"] == "Card Payment":
            require(amount < 0, "source_card_debit")
            principal[instant.date().isoformat()[:7]] -= amount
    require(dict(principal) == MONTHS and sum(principal.values()) == 529070, "source_purchase_principal")
    return source, started, completed


def verify_import(file, directory, source, started, completed, zone):
    store = StatementStore(directory)
    preview = store.preview_statement(file, timezone=zone.key, scope=DEMO_SCOPE)
    require(not preview.issues and not preview.balance_warnings and not preview.unresolved_times
            and not preview.ambiguous_rows and preview.accepted_rows == 225 and preview.currencies == ("HUF",),
            "import_preview")
    require((preview.first_date, preview.last_date) == (date(2026, 9, 1), date(2026, 12, 4)), "preview_dates")
    imported = store.commit_import(preview, confirmed=True)
    require(imported.inserted_rows == 225, "initial_insert_count")
    repeat = store.commit_import(store.preview_statement(file, timezone=zone.key, scope=DEMO_SCOPE), confirmed=True)
    require(repeat.inserted_rows == 0 and repeat.matched_rows == 225 and repeat.batch_id == imported.batch_id,
            "exact_reimport")
    reopened = StatementStore(directory)
    cursor = None
    observations, sizes = [], []
    while True:
        page = reopened.read_statement_observations(DEMO_SCOPE, before_id=cursor)
        observations.extend(page.observations)
        sizes.append(len(page.observations))
        cursor, previous = page.next_before_id, cursor
        if cursor is None:
            break
        require(previous is None or cursor < previous, "cursor_order")
        require(len(sizes) < 3, "page_bound")
    require(sizes == [100, 100, 25] and len({item.observation_id for item in observations}) == 225, "pagination")
    require(len(reopened.list_import_batches(DEMO_SCOPE)) == 1, "batch_persistence")
    for scope in (Scope("synthetic", "other"), Scope("personal", "demo")):
        require(not reopened.read_statement_observations(scope).observations, "scope_isolation")
    require(not reopened.read_statement_observations(
        DEMO_SCOPE, start_date=date(2026, 12, 5), end_date=date(2026, 12, 6),
    ).observations, "december_fifth")
    ordered = sorted((item.row for item in observations), key=lambda row: row.position)
    for position, (row, cells, initiation, settlement) in enumerate(zip(ordered, source, started, completed, strict=True), 2):
        require((row.position, row.raw_type, row.raw_state, row.currency) ==
                (position, cells["Type"], cells["State"], cells["Currency"]), "import_source_fields")
        require((row.amount_minor, row.fee_minor, row.balance_minor) ==
                tuple(int(Decimal(cells[field]) * 100) for field in ("Amount", "Fee", "Balance")), "import_exact_money")
        require((row.started.utc, row.completed.utc) == (initiation, settlement), "import_timestamps")
    require(sum(row.is_completed_purchase for row in ordered) == 214, "import_purchase_count")
    return reopened


async def verify_ledger(store, zone):
    ledger = FinancialLedger(store)
    view = await ledger.read_view(
        DEMO_SCOPE, start_date=date(2026, 9, 1), end_date=date(2026, 12, 6), timezone=zone.key,
        permissions=SourcePermissions(statement=True),
    )
    require(view.statement.read_complete and view.statement.rows_read == 225 and view.notification.status == "disabled",
            "ledger_coverage")
    require(len(view.transactions) == 225 and len(view.purchase_series()) == 214 and not view.review_groups,
            "ledger_observation_counts")
    summary = view.spending_summary("month")
    daily = view.spending_summary()
    require(all(item.currency == "HUF" and item.provisional_principal_minor is None
                and item.confirmed_purchase_fees_minor == 0 for item in summary), "ledger_summary_scope")
    require({item.period_start.isoformat()[:7]: item.confirmed_principal_minor for item in summary}
            == {month: total * 100 for month, total in MONTHS.items()}, "ledger_monthly")
    require(sum(item.confirmed_principal_minor for item in daily) == 52907000
            and date(2026, 12, 5) not in {item.period_start for item in daily}, "ledger_daily")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("expected_totals", type=Path)
    args = parser.parse_args()
    try:
        content = args.csv.read_bytes()
        metadata = json.loads(args.expected_totals.read_text(encoding="utf-8"))
        zone = ZoneInfo(EXPECTED["timezone"])
        source, started, completed = verify_csv(content, metadata, zone)
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            file = path / "fictional.csv"
            file.write_bytes(content)
            store = verify_import(file, path / "private", source, started, completed, zone)
            asyncio.run(verify_ledger(store, zone))
    except FixtureMismatch as error:
        print(f"Fictional fixture validation failed ({error}).")
        return 1
    except (OSError, ValueError, KeyError, TypeError, ArithmeticError, csv.Error):
        print("Fictional fixture validation could not read or import the selected inputs.")
        return 1
    print("225 rows verified (214 completed card debits, 11 transfers). Pages: 100, 100, 25. Reimport added zero.")
    print("Verified 224 balance transitions, UTC and local date bounds, scope isolation and 52,907,000 HUF minor units.")
    print("Monthly HUF purchase principal: September 163780, October 188700, November 139400, December 37190.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
