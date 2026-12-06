# Local Revolut statement import

The `statement_import` package imports the inspected English Revolut personal-account CSV layout into local SQLite. The user-provided inspection notes describe 40 November 2026 rows across EUR and HUF, with `Card Payment`, `Transfer`, `Current` and `COMPLETED`. They report a within-currency balance equation of previous balance plus signed amount minus fee. The original export was never used by this implementation.

```csv
Type,Product,Started Date,Completed Date,Description,Amount,Fee,Currency,State,Balance
Card Payment,Current,2026-11-02 12:20:30,2026-11-03 08:15:00,Example Cafe,-4.50,0.10,EUR,COMPLETED,95.40
Transfer,Current,2026-11-03 09:00:00,2026-11-03 09:00:08,Example Incoming Transfer,20.00,0.00,EUR,COMPLETED,115.40
Card Payment,Current,2026-11-03 17:00:15,2026-11-04 10:00:00,Example Grocery,-2450.00,0.00,HUF,COMPLETED,37550.00
Card Payment,Current,2026-11-03 17:01:15,2026-11-04 10:00:03,Example Grocery,-2450.00,0.00,HUF,COMPLETED,35100.00
```

All example rows are fictional. The importer accepts UTF-8 with optional BOM, quoted fields and CRLF or LF, using the exact header order. It reads at most 10 MiB and 50,000 data records. Row numbers count logical CSV records starting at 2. A malformed record, unsupported currency or product, bad date or decimal, or empty required field blocks the whole import. English `Current` is the supported product. CSV variants with missing completion or balance require a separate format. PDF, XLSX and other localized layouts are deferred.

## Run locally

From the repository root, use Python 3.12:

```powershell
Set-Location spikes/android_finance_notifications
python -B -m statement_import --data-dir <private-dir> import <fictional.csv> --dataset synthetic --account demo --timezone Europe/Budapest
python -B -m statement_import --data-dir <private-dir> batches --dataset synthetic --account demo
python -B -m statement_import --data-dir <private-dir> clear --dataset synthetic --account demo
```

Use a timezone verified for the particular export. The fictional example assumes Europe/Budapest. The source inspection supplied no timezone for the personal statement. Python needs an IANA timezone database available to `zoneinfo`, such as the OS database or the existing Warren Python environment's timezone data on Windows. The importer has no network operations or additional Python dependencies.

The CLI requests timezone confirmation and shows a summary before committing. For `--dataset personal`, it additionally requests consent before accessing the selected file. Use an opaque local account identifier that contains no name or account number. With no directory override, the CLI uses the current user's local application data under `Warren/statements`. Use a private, local, non-synced directory when overriding it.

## Python API and Flet integration

Put the spike directory on Python's import path. `Scope` combines the dataset and opaque account group. `StatementStore` uses one SQLite connection per operation. The host can run blocking work off the UI thread after explicit user actions.

```python
import asyncio
from datetime import date
from pathlib import Path

from statement_import import Scope, StatementStore

store = StatementStore(Path("example-private-dir"))
scope = Scope("synthetic", "demo")

async def preview_selected(selected_file, chosen_zone):
    # Call after explicit file selection and acknowledgement of chosen_zone.
    return await asyncio.to_thread(
        store.preview_statement, selected_file, timezone=chosen_zone, scope=scope,
    )

async def confirm_import(preview):
    # Call from the explicit commit-confirmation action.
    return await asyncio.to_thread(store.commit_import, preview, confirmed=True)

async def read_november(cursor=None):
    return await asyncio.to_thread(
        store.read_statement_observations, scope,
        start_date=date(2026, 11, 1), end_date=date(2026, 12, 1),
        purchases_only=True, before_id=cursor,
    )
```

A personal host flow requires separate consent before passing `personal_consent=True` to preview. Render permitted row text as plain Flet text. `preview_statement` returns immutable metadata including issue codes, row counts, safe types and states, currency, inclusive started-date bounds, overlap and ambiguity counts, unresolved timestamp count, and balance warnings. Unknown type/state labels aggregate into `UNKNOWN`. `commit_import` re-reads the selected file and checks the exact content hash against the preview in the same store. Changed file bytes or overlap/ambiguity totals require a new preview. An exact committed file is idempotent. Batch reads and confirmed `clear_scope(scope, confirmed=True)` use the selected scope.

`read_statement_observations` returns immutable rows using an exclusive descending SQLite cursor. Carry the cursor with the same scope and filters. Dates are started local dates with an inclusive start and exclusive end. `known_by` accepts an aware instant and includes only records imported by that instant. `list_import_batches` exposes local metadata. `read_batch_rows(scope, batch_id)` maps each original record position to its stored observation ID and multiplicity occurrence.

## Record and storage contract

| Field | Meaning |
|---|---|
| `observation_id`, `scope`, `batch_id` | Stable local observation ID, dataset/account scope and first import batch |
| `provider`, `source_kind`, `source_format`, `parser_version` | `revolut`, `statement`, `revolut_personal_en_csv`, 1 |
| `row.position`, `imported_at`, `timezone` | First source record position, locally observed import time in UTC and selected IANA timezone |
| `row.started`, `row.completed` | Original wall-clock strings, second precision, optional resolved UTC instants, and `exact`, `ambiguous` or `nonexistent` resolution |
| `row.raw_type`, `row.raw_state`, `row.product`, `row.description` | Source labels and bounded plain-text description. A description may be a merchant or counterparty. |
| `row.classification`, `row.direction`, `row.status` | Classification by explicit type, signed direction, and a separate canonical state |
| `row.amount_minor`, `row.fee_minor`, `row.balance_minor`, `row.currency`, `row.currency_exponent` | Exact signed integer amount and balance, nonnegative separate fee, account currency, exponent 2 |
| `original_purchase_amount_minor`, `original_purchase_currency`, `card_alias`, `card_last4`, `provider_transaction_id` | Null in this CSV |
| `requires_review` | Indistinguishable repeated occurrences or a different row sharing the same candidate anchor |

The three supported currencies are EUR, HUF and USD at exponent 2, consistent with Warren's notification staging contract. `2450.00 HUF` is 245,000 minor units. Plain decimal strings may have up to two fractional digits and a leading sign. Stored amounts are bounded to the symmetric signed SQLite 64-bit range. Values requiring rounding, locale grouping, or exponent notation are rejected.

Zone resolution tests both folds by round-tripping through UTC. Ambiguous and nonexistent times retain their original local strings with null instants. When both UTC instants are known, completion must follow or equal initiation. Known future timestamps are rejected. Date grouping uses the raw local date even when the time is unresolved. Use resolved instants only for later time matching or intraday features.

A negative `Card Payment` with `COMPLETED` state is a completed purchase. Positive card entries become card credits. Transfers, top-ups, exchange, refunds, unknown types, and noncompleted rows stay out of completed purchase reads. Top-up, exchange, refund and alternate-state handling uses fictional regression cases. For a daily breakdown group by `(row.started.local_date, row.currency)`. Report `-row.amount_minor` as purchase principal and `row.fee_minor` as a separate fee column. For balance continuity the observed net change is `amount_minor - fee_minor`. The heuristic compares consecutive completed rows within a currency in **file order** and reports a warning when a pair differs. It skips first rows and resets after an invalid or noncompleted record as applicable. It never uses the balance check to reorder or silently filter valid rows.

Start and completion describe different source events. The original moment Warren could have observed a historical payment is unknown. `imported_at` is local first ingestion, and `known_by` also withholds review flags added by later imports. These filters do not reconstruct a bank's historical reporting feed. Do not mix currencies, assume a rate, or cast EUR to Attila's `SpendingEntry.amount_huf`.

## Identity and privacy

- The SHA-256 file digest is scoped to the local account. A canonical row fingerprint uses dataset, account, timezone, product, currency, type, source dates, normalized description, signed amount, fee, balance and state. Decimal spelling, CSV quoting and record order do not affect normalized identity.
- Each fingerprint gets occurrences 1 through its count in an export. An overlap reuses matching occurrences and adds only new ones, so the retained count for that fingerprint is the maximum seen in any single export. A repeated fingerprint is flagged for review because different exports cannot identify which indistinguishable occurrence was which. A singleton exact fingerprint is treated as an overlap for local staging. This is a conservative heuristic with no bank-level identity guarantee.
- Changed state, fee, completion or balance creates a separate observation. Shared product, currency, type, started wall time, description and signed amount produce a candidate anchor for review. Edits to those anchor fields can escape review. Provenance stays in the `batch_row` mapping for every distinct file. Corrections to the selected timezone require a confirmed clear of that account scope and reimport with the correct timezone. IDs depend on the timezone.
- SQLite schema v1 uses `account_scope`, `import_batch`, `statement_observation` and `batch_row` tables. Synthetic and personal datasets use distinct files with distinct SQLite application IDs. Foreign keys and unique scoped indexes enforce relationships and occurrence identity. Commits and clears are atomic.
- The prototype stores normalized personal descriptions and amounts in unencrypted app-private storage after explicit selection and consent. The importer keeps no source copies, raw lines, filenames, account-number fields, card numbers or credentials. Descriptions containing recognizable account/card patterns or labeled credentials are rejected. This check is conservative and cannot certify arbitrary source text as free of identifiers. Logs and errors report only safe codes and row numbers. Scoped deletion carries no secure-erasure guarantee.
- Statement rows preserve their provenance for future reconciliation alongside the distinct notification feed. They never alter its store, claim canonical transactions, or add two source observations together.
