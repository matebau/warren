# Financial ledger and full demo statement verification

## Full fictional bundle

Validated the supplied exact CSV with independent stdlib CSV and Decimal arithmetic, the existing importer, and the new read model. Used the current local system clock and a disposable SQLite directory with synthetic account `demo`. Only the checksum-verified fictional CSV entered the importer. The totals JSON served only as a comparison. The generator and audit were unused.

- SHA-256 `bbf5bbae2bcecadf487bd0e4a7c2dee1fd11b37f724001e11b4a685f66861fc2`, matching the supplied metadata.
- 225 HUF rows, comprising 214 completed negative card payments and 11 transfers. No invalid rows, unresolved timestamps, identity ambiguity or balance warnings.
- Opening HUF 175,000 and closing HUF 80,930. The 224 consecutive balance transitions matched. Debits HUF 809,070, credits HUF 715,000 and fees HUF 0.
- Earliest initiation September 1, 2026 at 07:01:13 CEST. Latest initiation December 4 at 20:31:56 CET. All settlement times were within the supplied December 5 at 19:00 CET cutoff. The local December 5 date query returned no records. This is a property of the supplied file.
- Reopened SQLite returned pages of 100, 100 and 25, with 225 unique observations and identical source amounts, balances and timestamps. Exact file replay inserted zero and reused the single batch. Another synthetic account and the personal dataset returned zero rows.
- The ledger exposed 225 transactions and 214 confirmed purchases, with no review groups or live feed enabled. Daily and monthly confirmed sums each totaled **52,907,000 HUF minor units**.

| Started month | Purchase principal in HUF | Purchase principal in minor units |
|---|---:|---:|
| September 2026 | 163,780 | 16,378,000 |
| October 2026 | 188,700 | 18,870,000 |
| November 2026 | 139,400 | 13,940,000 |
| December 2026 | 37,190 | 3,719,000 |
| **Total** | **529,070** | **52,907,000** |

## Reproduce

From the repository root with Python 3.12 and the existing Flet environment, set `$bundle` to the directory containing the two supplied files.

```powershell
$spike = (Resolve-Path 'spikes/android_finance_notifications').Path
$env:PYTHONPATH = "$spike;$spike/extension/src"
python -B "$spike/validate_demo_ledger.py" (Join-Path $bundle 'warren_demo_revolut_huf.csv') (Join-Path $bundle 'expected_finance_totals.json')
python -B -m unittest discover -s "$spike/tests" -v
```

The development validator verifies the known checksum and fixed expected facts before loading the CSV. It compares all 225 parsed amounts, balances and timestamps against independently parsed values. It also walks all pages, compares the daily/monthly output and verifies an empty personal scope. It leaves no permanent test database.

## Automated tests and device scope

**77 Python tests passed** on Windows with Python 3.12.6. This includes 47 existing finance tests, 19 pure reconciliation tests, and 11 async ledger tests. New cases cover exact/missing/delayed evidence, currency and card conflicts, fee mismatch, competing candidates, transitive versus clique links, changed statement identity, unresolved DST, explicit account mapping, capture/ingestion cutoffs, revocation during a read, scoped clear, disconnect, host expiry, invalid or partial pages, stable IDs, midnight boundaries, and separate currency totals.

The notification acceptance test exercises the existing Python SDK status and synthetic page decoders with fictional native-wire envelopes. It produces no Android callback evidence. The full bundle check was statement-only. A combined Android device run and APK build are deferred to the next milestone. No personal statement or live pilot data entered validation. The importer, native connector and its format activation stayed outside this change.
