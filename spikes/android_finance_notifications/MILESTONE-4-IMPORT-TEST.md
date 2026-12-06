# Historical Revolut statement import verification

## Automated Python tests

Run from the repository root with Python 3.12 and the existing Warren development environment. The importer uses the standard library. The notification suite also needs the existing Flet dependency.

```powershell
$spike = (Resolve-Path 'spikes/android_finance_notifications').Path
$env:PYTHONPATH = "$spike;$spike/extension/src"
python -B -m unittest discover -s "$spike/tests" -v
```

**47 passed** on Windows with Python 3.12.6, including 22 importer tests and 25 existing finance notification tests. Cases cover the exact header, UTF-8 BOM, Unicode and quoted commas, CRLF, multiple currencies and account separation, exact minor-unit arithmetic and fees, verified and hypothetical type/state handling, row and byte bounds, safe errors, nonsorted dates, local-date boundaries, DST gaps and folds, future timestamps, as-of visibility, reimports and overlaps, exact multiplicity, review of state or settlement changes, first-write and partial-write rollback, reopened persistence, batch provenance and scoped clearing.

The four fictional rows in the [import contract](REVOLUT-STATEMENT-IMPORT.md) produced these purchase totals. The transfer stayed outside spending.

| Started date | Account currency | Completed purchase principal, minor units | Separate fees, minor units |
|---|---|---:|---:|
| 2026-11-02 | EUR | 450 | 10 |
| 2026-11-03 | HUF | 490,000 | 0 |

## CLI and scope checks

From the spike directory, the local CLI imported four fictional rows with UTF-8 BOM, EUR and HUF, and a quoted comma in a description. Exact reimport inserted zero rows. The batch listing showed one batch, declined clear kept it, and confirmed clear removed all four observations from that scope. Declining personal consent created no dataset or batch. The CLI responses omitted source paths, descriptions, account IDs and fingerprints. Full commands and interactive confirmations are in the [import contract](REVOLUT-STATEMENT-IMPORT.md#run-locally).

## Validation scope

All inputs used by the importer were fictional. The original personal export was described in the supplied inspection notes and was never shared with or processed by this implementation. No separate student CSV bundle was provided with this milestone. Real user-selected import remains unverified.

APK builds, phone tests and native JVM reruns were deferred for this Python-only component. The existing notification Python regressions passed. The native listener, emitter, live pilot, Health Connect and host navigation were outside the change.
