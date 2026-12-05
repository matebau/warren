# Finance notification staging contract

## Python host boundary

Construct one Flet service in the host page context. Preserve the existing Flet 1.1.4 stack, package the local `warren-finance-notifications` extension, and review the merged Android manifest. A host should recheck grant and consent on foreground resume and clear rendered observations when access cannot be verified.

```python
from warren_finance_notifications import FinanceNotifications, ObservationFeed

# In the host's Flet main(page)
service = FinanceNotifications()
feed: ObservationFeed = service

async def latest_observations():
    access = await service.status()
    if access.status == "ok" and access.consent and access.granted:
        return await feed.read_observations(limit=20)
    return None

async def older_observations(cursor: int):
    return await feed.read_observations(limit=20, before_id=cursor)
```

`enable_synthetic()`, `open_notification_access_settings()`, and `clear_and_disconnect()` belong to separate explicit user actions. Confirm the local clear before invoking it. The API returns immutable dataclasses. Non-OK pages carry no rows. The last successful connection timestamp and connected flag describe the binding, and the OS grant and app consent describe authorization. The native database is accessed through the method channel only. Stable descending pagination uses an exclusive SQLite row cursor, `next_before_id`. New posts do not shift an older page.

## Version 1 synthetic records

| Field | Meaning |
|---|---|
| `observation_id` | SHA-256 identity derived from the hashed synthetic notification key and the first accepted post time |
| `source_package`, `source_kind`, `source_mode` | `com.warren.financefixture`, `notification`, `synthetic` |
| `observed_at` | UTC Android post time. It does not establish payment time. |
| `capture_at` | UTC native callback capture time |
| `transaction_at` | Null, pending verified evidence of an explicit payment timestamp |
| `amount_minor` and `currency` | Positive integer minor units with HUF, EUR or USD ISO 4217 code. All three use exponent 2 in this wire contract. A displayed HUF 1,250 is 125,000 minor units. |
| `direction`, `status` | `outgoing` and `provisional` |
| `merchant` | Validated bounded synthetic merchant text |
| `card_alias` and `card_last4` | Null |
| `parser_version` and `delivery_kind` | `1` and `live` |

The synthetic grammar positively recognizes the emitter's exact purchase title and delimited merchant and currency/amount. Localized decimal forms and supported space grouping are parsed exactly with integer units. An ambiguous separator, unsupported currency, invalid post metadata, group summary or any other unrecognized format contributes no observation. The harness displays each amount in its original currency without aggregating across currencies. [ISO 4217 reference](https://www.six-group.com/en/products-services/financial-information/market-reference-data/data-standards.html) · [Currency exponent table](https://www.raiffeisen.hu/documents/10423/0/vpos_fejlesztoi_segedlet/18da95b3-23f7-4d53-5571-be2bfce47371#page=67)

A second callback with the same notification key and normalized fields counts as duplicate. With changed normalized fields it counts as an ambiguous update and keeps the first accepted record. Separate keys remain separate observations even when merchant and amount match. Publishing IDs may be reused, so this is an observation identity within retained data and cannot identify an underlying bank transaction. Dismissal is not a transaction reversal.

## Access and storage boundaries

- A system-bound Android listener handles live posts independently of the activity. It checks the fixed source before reading any extras. The package check never expands to a list of installed apps. There is no active snapshot or notification history recovery.
- Local consent, the native listener grant and a generation check protect callbacks and import commits. Read access is denied when either consent or grant is absent. A disconnected process can miss posts. Android and OEM behavior can interrupt capture during process killing, force-stop, profile restrictions, shutdown and before unlock. Returning Home or leaving the app is a separate condition.
- The synthetic cache is app-private and unencrypted. SQLite schema v1 retains up to 500 observations and prunes entries beyond 30 days by capture time at the next authorized operation. The serialized callback queue can hold 64 pending events. Keep confirmed local disconnect and clear behavior distinct from Android's grant in Settings. Local deletion does not guarantee flash erasure. Capture persists normalized fields only. Raw Android keys or tags, title, body, actions, attachments and unrelated package details stay out of synthetic storage and diagnostics.
- Accepted and rejection counters are scoped to one consent generation and can include observations already pruned. Dropped and failed counts and the last connection timestamp are process-local. The service uses the Android system binding permission. It does not publish a data-reading service or request sensitive-notification privileges. The separately packaged emitter alone requests permission to post fixture notifications. The app has no Internet permission and disables backup. Production handling requires separate design and policy review.

The existing Attila `ReceiptProvider.fetch_spending(start, end)` and `SpendingEntry` expect a synchronous date-range API and an integer `amount_huf` plus a category. This asynchronous feed carries multiple original currencies, two UTC times, provisional state and native origin. A future ledger projection should retain those fields, keep settlement separate, and reconcile with authoritative statements. The host placeholder remains outside this spike.


## Version 1 real pilot routes

Use `real_status("wallet")` or `real_status("revolut")`. Real status includes an exact `source` and the real-specific reason counters. The existing synthetic status and read response shapes remain unchanged. The real routes reuse the observation fields with `source_mode="real"` and the exact Android package for the requested source. The SDK rejects rows whose package or mode differ from that request. Only authorized real source routes can return real observations. Carry the cursor with the source and use it within the same pilot window.

```python
# Run start_pilot only after an affirmative user action selecting each source.
await service.start_pilot("wallet", "revolut")

# An example host read after consent. Any rows shown to the user stay on-device.
access = await service.real_status("wallet")
if access.status == "ok" and access.consent and access.granted and access.connected:
    wallet_page = await service.read_real_observations("wallet", limit=20)

# Separate user actions for stop and confirmed clear.
await service.stop_pilot("wallet")  # Revolut can remain active.
await service.stop_pilot(clear=True)  # Clear both real caches after confirmation.
```

- The session lasts up to 15 minutes using Android elapsed time. It is process-local, requires a live connection at start, and ends on disconnect or process restart. Synthetic and real acquisition are mutually exclusive. Each source can be stopped independently. Stopping hides that source's rows. Start again with explicit source consent for a new generation. OS-level access must remain granted, and the native service rechecks scope and generation before SQLite commit and before returning gated data over IPC.
- Google Wallet uses `com.google.android.apps.walletnfcrel` and Revolut uses `com.revolut.revolut`. A source-specific grammar uses a recognized successful or authorized purchase title, an explicit allowlisted currency and integer minor units, and a bounded merchant. The live format allowlist is empty pending sanitized verification. Safe diagnostics report missing or unusable title, missing or unusable text after a candidate title match, unknown formats and candidates withheld pending verification. The title gate avoids reading the body for other notices. No raw fields or summaries are stored.
- Separate app-private SQLite v1 files use the existing observation and counter tables for each real source. The synthetic filename and schema are preserved. No migration or cross-source reconciliation is required. The real stores are unencrypted. Each retains up to 100 rows and prunes rows older than 24 hours by capture time at the next authorized operation on that source. Explicit clear removes that source's rows and counters. Prior generations are hidden. There is no background deletion scheduler or secure-erasure guarantee.
- Real keys are hashed with the exact source package before storage. A stored observation ID includes that digest and the first accepted post timestamp. A same-key replay within the generation and retention window retains the original row, with duplicates and changed content counted separately. Distinct keys and distinct sources remain separate. Key reuse and pruning can limit replay detection. Observation IDs convey no bank transaction identity.
- `observed_at` is Android's post timestamp and `capture_at` is the callback time. Their difference measures delivery to Warren. `transaction_at`, `card_alias`, and `card_last4` remain null. Direction is outgoing and the record stays provisional. Check platform policy, production retention and storage design separately before release.
