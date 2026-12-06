# Financial ledger read model

`financial_ledger` composes the existing historical statement API and the typed synthetic notification API. It builds a fresh immutable snapshot in Python. Statements and notifications keep their original evidence and storage. The ledger has no database, upload path, or Android permissions of its own.

## Host API and packaging

Use Python 3.12 and Flet 1.1.4 with the existing `warren-finance-notifications` extension. For local work, put the spike directory and `extension/src` on the Python import path. For a future Flet package, include the `financial_ledger/` and `statement_import/` package directories on the app's Python import path under its existing source staging. Keep the existing extension packaging. Supply only the selected fictional CSV to the import flow. The validator, expected totals, generator and audit are development inputs and stay outside the app package.

```python
from datetime import date

from financial_ledger import DEMO_SCOPE, FinancialLedger, SourcePermissions
from statement_import import StatementStore
from warren_finance_notifications import FinanceNotifications

# Within the host page. Use its private local storage directory and one service.
native_feed = FinanceNotifications()
store = StatementStore(private_statement_directory)
ledger = FinancialLedger(store, native_feed, map_demo_notifications=True)

async def refresh():
    # Set each permission from current host selection. The native grant and
    # local synthetic consent are checked independently by the service.
    return await ledger.read_view(
        DEMO_SCOPE, start_date=date(2026, 9, 1), end_date=date(2026, 12, 6),
        timezone="Europe/Budapest",
        permissions=SourcePermissions(
            statement=statement_view_allowed,
            synthetic_notifications=synthetic_view_allowed,
        ),
    )
```

The example mapping is only for a designated fictional integration test. By default `map_demo_notifications` is off. Even when the synthetic feed can be viewed, its evidence lacks an account mapping unless the host explicitly enables the demo mapping. The only supported coordinator scope is `Scope("synthetic", "demo")`. Real Wallet/Revolut pilot observations and personal statements cannot enter this ledger. The coordinator uses `status()`, `read_observations()`, `list_import_batches()`, and `read_statement_observations()`. Blocking statement and SQLite calls run off the UI thread.

The host should render only the current result. On pause, clear, scope change, revoke, disconnect or expiry, clear the rendered snapshot and call `ledger.invalidate(statement=..., notification=...)` for the affected sources before any refresh. Use a host request token to ignore overtaken results, then recheck on resume. The coordinator invalidates in-flight work, rechecks native access and statement batch identity before returning, and keeps no snapshot to fall back to. A caller-owned immutable view is a point-in-time value. The host owns its display lifetime.

## Coverage, dates and availability

- Each source reports `ok`, `disabled`, `denied`, `expired`, `disconnected`, `unavailable`, `error` or `partial` as applicable. `read_complete` says the selected query finished walking the available local pages. It provides no guarantee of complete bank or notification delivery. Native drop and failure counters are exposed only while an authorized synthetic read remains current. Native capture can miss posts, and the retained store has its own limits. `SourcePermissions.live_until` optionally bounds the host's read window. This setting does not activate or extend real pilot consent.
- Pages are at most 100 records. Each source reads at most 5,000 records, including a one-day overlap on either side of the requested dates for statement matching. Native pages are read from the bounded store and then filtered. Loops, repeated IDs, unsafe scopes and incomplete or changing page sets discard that source's rows. A failed source yields unavailable totals for its side of any returned summary. Stable successful empty queries only establish absence in the selected local data.
- Pass inclusive `start_date`, exclusive `end_date` and the selected statement IANA timezone. The coordinator rejects a mismatch with the statement account timezone. An optional `currency` filters returned transactions after candidate evaluation. Review groups can reference related boundary or other-currency evidence IDs. They do not expose hidden amounts or descriptions.
- A statement uses its original started local date and preserves both raw times, DST resolution, and UTC values where available. `initiated_at` and `settled_at` are distinct. A notification retains `observed_at` and `capture_at`. An explicit usable transaction timestamp can date the purchase. Otherwise, the observation date is a labeled proxy and `initiated_at` stays null. Multiparty event times remain in each constituent. A transaction's `known_at` is the latest constituent's first import or capture instant.
- Omit `known_by` for retrospective views. An aware `known_by` excludes imports and captures after that instant before matching. The statement API also withholds later identity review flags. Historical live snapshots use evidence still retained and currently authorized. They cannot reconstruct missing notifications or past access, and they provide no claim of real-time historical coverage.

## How evidence is matched

A `Transaction` carries a deterministic projection ID, distinct constituent observation IDs and typed original evidence, signed amount, optional fee, currency, classification, source status, confidence and date basis. Projection IDs hash the reconciliation version and constituent ID set. They remain stable for the same set. Linking and later unlinking changes the ID as the set changes. Historical source IDs and independent notification IDs remain the continuity anchors.

- Completed statement debits are confirmed purchases unless the importer marked their identity for review. Ambiguous source occurrences and revised rows stay visible as individual events and stay out of headline spending. Transfers, top-ups, exchange, credits, refunds and noncompleted rows retain their flags. Completed credit/refund amounts are separate. A standalone recognized notification is provisional with no settlement claim.
- Positive matches use NFC, casefold and collapsed whitespace for merchant comparison, with exact minor-unit principal and currency. They require the same explicitly mapped synthetic account and compatible source/card information. Statement matching uses the resolved initiation instant and its account-currency principal. Settlement, an assumed timezone, inferred FX and fee-inclusive amounts cannot establish a link.
- The default eligible interval is 60 seconds inclusive. A notification's explicit transaction time takes precedence over its observed proxy. An observation proxy that precedes statement initiation is review-only. Delays up to five minutes, missing mappings, incompatible currency/card evidence, unresolved statement time with a matching same-day purchase, and fee-inclusive matches can supply review reasons. Longer delays supply no edge. Missing issuer/card information remains unknown.
- The candidate graph permits a unique independent-source pair or a compatible three-way clique with one statement and two independent notifications. Competition and incomplete cliques stay separate, with typed review references and reasons. A linked statement is confirmed bank evidence with heuristic linkage. Two matched notifications without a statement remain provisional. Only independent statement confirmations contribute to confirmed totals when notifications compete.

`view.purchase_series()` returns purchase-shaped events with the original observations, status, confidence and timing. For conservative analytics, use `confidence == "confirmed"` for headline purchases, `"provisional"` for a separate provisional series, and `"ambiguous"` for review. Intraday consumers should require a resolved initiation instead of using date-only or proxy rows. `view.spending_summary("day")` and `"month"` group by canonical local date and exact currency. Confirmed purchase principal, purchase fees, provisional principal and refunds/credits are separate integer minor-unit values. Unresolved groups are counted per bucket they touch. Review and partial coverage remain visible. EUR stays EUR. This projection does not fit Attila's HUF-only spending placeholder and should retain all fields for future reconciliation.

The [verification report](MILESTONE-5-LEDGER-TEST.md) includes the complete 225-row fixture run and commands. The [import contract](REVOLUT-STATEMENT-IMPORT.md) and [notification contract](FINANCE-NOTIFICATION-CONTRACT.md) define the authoritative source boundaries.
