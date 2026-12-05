# Warren Demo Seeder

The standalone developer APK `com.warren.demoseeder` inserts the fictional student fixture into a confirmed synthetic Health Connect profile. Warren `com.warren.healthconnectspike` reads it through the native Android provider with an independent, app-private SQLite cache. The fixture contains no financial data.

## Install and run

1. Use the approved synthetic test profile. The seeder and Warren APKs can coexist with the official Health Connect Toolbox. Install each with `adb install -r <apk>` to retain the packages and existing state. The [test report](MILESTONE-5-TEST.md) records the artifact paths and Android verification.
2. Open **Warren Demo Seeder — SYNTHETIC ONLY**. Review the dataset, cutoff and record counts. Tap **Request write permissions** and grant Steps, Sleep and Exercise to the seeder in Android. Return, tick the isolation checkbox, then tap **Seed**. Repeat **Seed** after an interruption or to verify a retry. Each batch uses the same canonical IDs and version. All three grants are required, and the seeder checks them before each batch.
3. Open Warren and tap **Use demo seeder source**. Request basic access for Steps, Sleep and Exercise. Use the separate **Request older history** action for records beyond the basic cutoff. Tap **Enable local synthetic cache**. The report displays selected local-date values, source provenance and coverage. **Check demo live sessions** checks DST Sleep and the three Exercise types. After a cold restart, select the demo source again and use **Check cached history** or **Refresh history**.
4. To remove the fixture, tap **Remove demo records** in the seeder and confirm. It deletes the bundled client IDs under the seeder package in record-type batches. Then run **Reconcile retained history** in Warren's demo source mode to replace cached values with provider-confirmed empties. **Clear local cache and disconnect** affects only the selected app-private cache. Choose **Use Toolbox source** to return to the original isolated fixture mode.

## Fixture and coverage

| Kind | Records |
|---|---:|
| Steps | 2,732 |
| Sleep | 92 |
| Exercise | 49 |
| Total | 2,873 |

- Dataset ID `warren-demo-student-2026-v1`, schema 1, Europe/Budapest.
- Bundled JSON SHA-256 `f6a8501696f062acd83fa4ef31e43b3f625a686dc089668d89df98cd42b721d9`.
- The fixture covers September 1 through December 5, 2026 at 19:00 local time. If any record ends after the phone's clock, import stops before any write. December 5 has only partial observation, even after midnight. December 6 has no fixture records. Leave the phone clock unchanged.
- Warren reads 90 completed device-local days at most. On December 5 the range is September 6–December 4 inclusive. On December 6 it is September 7–December 5 inclusive. The mathematical Sleep reference uses elapsed overlap with each local day, including the October 25 offset transition. On the verified Android 15 phone, daily aggregation omitted some morning portions of sessions begun the previous night. Warren marks the provider's missing values as empty. Pending, stale, limited and denied rows also carry no measurement.
- The source-only reference was supplied separately. The audit CSV and offline generator remain independent inputs for any later financial scenario. The seeder does not calculate financial correlations or collect live health data. The Warren interface has no current-day snapshot or background job.

If Android declines a permission, use the app's explicit request action or adjust that app's access in Health Connect settings. If older rows are limited, check the separate older-history grant. If recent activity appears missing in one mode, confirm the exact source before reconciling. Both apps use Android's supported permission and provider APIs. [Write data](https://developer.android.com/health-and-fitness/health-connect/write-data) · [Client IDs and versions](https://developer.android.com/health-and-fitness/health-connect/sync-data) · [Sleep sessions](https://developer.android.com/health-and-fitness/health-connect/features/sleep-sessions)

For host configuration, see [the integration handoff](HANDOFF.md#demo-seeder-source). For build commands and mathematical versus provider results, see [the milestone 5 test report](MILESTONE-5-TEST.md).
