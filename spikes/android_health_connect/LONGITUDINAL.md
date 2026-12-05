# Foreground longitudinal Health Connect acquisition

The v2 cache adds [derived Sleep features](SLEEP-FEATURES.md) for the two fixed synthetic source modes. Existing native daily rows and consent migrate in place.

Prototype for synthetic data on an Android device. The [connector guide](CONNECTOR.md) covers live readings and [host handoff](HANDOFF.md) covers Flet packaging. The isolated APK preserves the original live session and Steps regression controls.

## Explicit permissions and local consent

1. On a user action, `await connector.request_permissions((Metric.STEPS, Metric.SLEEP, Metric.EXERCISE))`, or pass only the metrics selected by the user. Each grant remains independent.
2. Separately, `await connector.history_status()` checks feature availability and actual permission. `await connector.request_history_permission()` is for an explicit older-history action. It requests `READ_HEALTH_DATA_HISTORY` alone and leaves per-metric grants independent. The status can be `ready`, `denied`, `unsupported`, `unavailable`, `update_required`, or `error`. Concurrent native permission launches are rejected while the current request is active. The platform permission authorizes access beyond the provider's default cutoff. Warren applies its own rolling 90-completed-day cap.
3. Use a separate local consent action to enable SQLite acquisition through `initialize()`. Status, launch, resume, and cache reads never open permission dialogs. The harness has distinct modes for the official Toolbox and Warren Demo Seeder, each using its own cache and native Health Connect source filter. It displays match or coverage states for synthetic checks. [Demo source configuration](HANDOFF.md#demo-seeder-source)

Without extended access, the platform's default limit starts 30 days before the app's first grant. The public AndroidX API exposes grant state and feature status. Warren computes a conservative estimate from the first observed permission snapshot and rounds forward to the next safe local midnight, skipping the potentially truncated boundary day. The per-metric floor is saved across launches. The accessible span grows over time up to retention. Days before that floor remain `limited`, even if the provider would allow a slightly older read. Android can truncate reads at the provider boundary. An off-app revoke-and-regrant cycle that returns to the same visible grants can escape observation by the public API. The adapter purges on a detected history or metric revocation and treats provider availability as authoritative. [Read history on Health Connect](https://developer.android.com/health-and-fitness/health-connect/read-data#read-data-older-than-30-days) · [Runtime feature availability](https://developer.android.com/health-and-fitness/health-connect/features/availability)

## Flet lifecycle example

The host should construct the connector and one coordinator per database within its local Flet page. Choose a separate app-private file per consent/source mode. The packaged Flet runtime supplies `FLET_APP_STORAGE_DATA`. The existing harness in `app/src/main.py` runs the following component methods from foreground events. Host packaging must independently verify the absence of internet and backup if it runs this synthetic prototype.

```python
from os import environ
from pathlib import Path

from warren_health_connect import HealthConnect, Metric
from warren_health_connect.longitudinal import HistoryRepository, LongitudinalHealth

# Inside main(page), for the Toolbox-only synthetic app.
connector = HealthConnect()
repository = HistoryRepository(Path(environ["FLET_APP_STORAGE_DATA"]) / "toolbox-history-v1.sqlite3")
history = LongitudinalHealth(connector, repository, toolbox_only=True)

async def grant_basic(_):
    return await connector.request_permissions((Metric.STEPS, Metric.SLEEP, Metric.EXERCISE))

async def grant_older(_):
    return await connector.request_history_permission()

async def enable_local_cache(_):
    return await history.initialize()

# Await history.on_resume() on launch/resume and call history.on_pause() on hide/pause.
# Bind history.refresh() to manual refresh and history.disconnect() to clear and disable.
```

`refresh()` processes successful independent metrics in disjoint windows of at most 30 local dates, checking authorization before each read and before publishing each completed transaction. Refreshes coalesce while one runs. Completed nonmanual resumes within 20 seconds coalesce by default unless grants or the local date changed. On each eligible launch or refresh it reads the latest seven completed days and catches up missing or failed ranges. Any older daily value becomes due at seven days after its last successful read. Reconciliation happens on the next foreground run after it becomes due. Use `refresh(reconcile=True)` to reread the entire permitted retained span immediately, including to verify a known correction. The optional `on_progress(done, total)` reports window progress. Interrupted runs keep committed windows and schedule unfinished windows next time. Cancelling a caller cancels a shared in-flight refresh. A permission, timezone, or local-date transition observed mid-sync stops the batch. The next sync replans from current access. A timezone change clears previously bucketed data.

`get_history()` checks current access before exposing a cache view. `HistoryView` carries the provider snapshot, timezone, `[start_date, end_date)`, and daily rows for currently granted metrics. Top-level states include `ok`, `limited`, `partial`, `denied`, `disconnected`, `unavailable`, `update_required`, and `error`. Rows have `ok`, `empty`, `limited`, `pending`, or `stale` states. `None` for an `empty` row is a confirmed absence for the query scope. For other null states, coverage is incomplete or unavailable. A numeric zero stays zero. Stale rows hide the old value and source, and a successful reread with no record clears the old value. `observed_at` records the successful acquisition time in UTC and carries no information about when a wearable last synced. If access cannot be checked the API returns no readings. Metric revocation purges its rows. History revocation purges and reacquires under a new conservative basic floor. Disconnect clears local storage and disables future refreshes until explicit reinitialization. It has no effect on provider records or Android permissions. The host owns invalidation of any derived data.

The stdlib SQLite schema starts at version 1. Each write batch is transactional and each connection closes after its operation. Storage keeps per-metric daily values, units, provider provenance, freshness, and access/coverage metadata for up to 90 completed local dates. The app-private SQLite file is unencrypted. Production requires a storage protection, backup, access, and policy review. The date-scoped Toolbox filter makes the fixture run independent of other data origins. Source priority and unfiltered host behavior need their own tests.

Only provider-native daily aggregates are persisted. The existing live `read()` still returns original intervals with aware UTC timestamp and source fields, and retains its bounded seven-day raw session lookback. No cross-chunk session identity is inferred and no sessions are stored. Very early starts or the provider's history limit can restrict raw overlap coverage. Native sleep duration remains a local-calendar-day measure. Overnight session elapsed time must never be treated as an exact wake-day sleep total. [Native aggregation](https://developer.android.com/health-and-fitness/health-connect/aggregate-data)

## Deferred current state and background design

A future separate `read_current_state()` could return timezone, local midnight, a fixed UTC as-of instant, `is_partial=True`, and per-metric status for native Steps and Exercise aggregates. Keep it ephemeral and outside the completed-day database. An optional completed sleep interval needs its own source and overlap rules. The existing historical reader keeps rejecting incomplete days.

A future Kotlin `CoroutineWorker` can create `HealthConnectClient` with the Android application context and run with Flet and Python absent. Schedule unique periodic work only after a separate opt-in, a successful `FEATURE_READ_HEALTH_DATA_IN_BACKGROUND` check, and explicit `PERMISSION_READ_HEALTH_DATA_IN_BACKGROUND` grant. Check consent and actual grants before reading and before committing. Two hours is a best-effort interval. Doze and source sync latency can delay results. Use WorkManager with no network requirement for local reads, no wake-lock or foreground-service shortcuts, and cancel unique work and purge affected staging on opt-out or revocation.

Prefer a separate versioned, app-private native SQLite staging database. Native workers write atomic batches with a consent generation, zone, coverage, provenance, observed time, and batch ID. On foreground resume, Python rechecks grants and consent, then promotes valid batches transactionally and records processed batches for idempotency. Sharing the live Python schema directly would avoid staging but couple migrations, locking, and revocation handling to the worker. Validate process death, reboot after unlock, Doze deferral, permission revocation during work, duplicate batches, native/foreground write races, and delayed source updates. Force-stop is a separate Android restriction. Independent warnings or analysis while the app is closed would need another execution pipeline. Background permission, workers, and notifications are outside this milestone. [Health Connect sync guidance](https://developer.android.com/health-and-fitness/health-connect/sync-data) · [WorkManager documentation](https://developer.android.com/develop/background-work/background-tasks/persistent)
