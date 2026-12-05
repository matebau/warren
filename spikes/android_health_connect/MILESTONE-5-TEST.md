# Milestone 5 synthetic seeder verification

## Reproduce the local checks

- From `spikes/android_health_connect`, set `PYTHONPATH` to the absolute `extension/src` path and run `python -B -m unittest discover -s tests -v` in the Python 3.12 environment with Flet installed.
- Run `gradlew.bat :warren_health_connect:testReleaseUnitTest --console=plain` from the generated `app/build/flutter/android` directory with the [existing Kotlin test environment](MILESTONE-2-TEST.md#commands).
- From the repository root with Gradle 9.3.1, JDK 17 and Android SDK 36, run `gradle -p spikes/android_health_connect/demo_seeder --offline --daemon --continue assembleDebug testDebugUnitTest` after populating the Gradle cache. The standalone output is `demo_seeder/build/outputs/apk/debug/warren-demo-seeder-debug.apk` relative to the spike.
- Build Warren from `app/` with `flet build apk --output build/milestone5 --arch arm64-v8a --no-android-splash --yes -v`. The output is `app/build/milestone5/warren-health-connect-spike.apk`.
- Use `apksigner verify --verbose`, `aapt dump badging`, `aapt dump permissions`, and `aapt dump xmltree <apk> AndroidManifest.xml` on both APKs. Install with `adb -s <device> install -r <apk>`. Check the device with `adb shell getprop ro.build.version.release`, `adb shell getprop ro.build.version.sdk`, and `adb shell date`.

The supplied JSON SHA-256 matched the publisher's bundle README. An independent Python check verified 2,873 unique IDs and recomputed the supplied mathematical totals across all 96 dates using UTC instants and Budapest local midnight boundaries. The expected reference was left as supplied.

Warren passed 68 Python tests and 9 Kotlin JVM tests. JVM and Python coverage includes fixed source selection, every native aggregate and session request's filter, per-metric denial, provenance validation, legacy Toolbox behavior, independent cache content and consent, and retry fingerprint stability. The Windows build used Flet 1.1.4, Flutter 3.47.9, JDK 17, Android SDK 36 and Gradle 9.3.1. The signed `arm64-v8a` APK's merged manifest has only Steps, Sleep, Exercise and History Health Connect read grants, with backup disabled and no Internet, write or background health permission.

The final Warren APK verified with APK Signature Scheme v2 and has SHA-256 `b376f5a216f73cda87b19b0dab96bea9eb61ba953b1908c2e54219db758776a3`.

The standalone seeder passed 11 Kotlin JVM tests for strict schema and malformed inputs, stable client IDs and versions, DST elapsed time and offsets, overnight Sleep, exercise mappings, future-time rejection, batching, retries and exact typed cleanup targets. The debug APK verifies with APK Signature Scheme v2 and has SHA-256 `1871c5bad5192664594c54bd24999ca6b91ceb438732b2d3d95a4c777a473ec4`. Its sole bundled asset matches the canonical checksum. The APK contains managed code and runs on the ARM64 test phone. The merged manifest has only Steps, Sleep and Exercise Health Connect write grants, both rationale intents and disabled backup. It contains no health read, history, background, Internet or external-storage grant.

## Reference and provider results

Steps are counts. Sleep and Exercise are elapsed seconds. An em dash marks no source record for the metric. Mathematical values come from the supplied source-only reference.

| Date | Steps expected / native | Sleep expected / native | Exercise expected / native |
|---|---:|---:|---:|
| Sep 16 | 10,801 / 10,801 | 33,240 / 33,240 | — / empty |
| Oct 19 | 10,488 / 10,488 | 24,360 / empty | 2,640 / 2,640 |
| Oct 21 | 4,976 / 4,976 | 25,920 / 25,920 | — / empty |
| Oct 25 | 10,055 / 10,055 | 32,400 / 32,400 | — / empty |
| Nov 16 | 10,434 / 10,434 | 27,660 / 3,960 | 2,520 / 2,520 |
| Nov 20 | 8,728 / 8,728 | 27,000 / empty | 3,300 / 3,300 |
| Nov 25 | 8,922 / 8,922 | 25,380 / 25,380 | — / empty |
| Nov 28 | 11,968 / 11,968 | 28,140 / 28,140 | 1,860 / 1,860 |
| Dec 3 | 9,874 / 9,874 | 21,300 / 21,300 | — / empty |
| Dec 4 | 16,060 / 16,060 | 25,200 / 25,200 | 3,240 / 3,240 |
| Dec 5 (partial through 19:00) | 14,936 / excluded | 28,380 / excluded | 3,300 / excluded |

## Physical Android 15/API 35

The approved synthetic profile was on its real December 5, 2026 Budapest date, past the 19:00 fixture cutoff. ADB showed no preexisting seeder package. The updated Warren APK was installed in place. Android reported all three per-metric read permissions and the separate older-health permission granted after the user enabled them in Health Connect settings.

- In Toolbox mode, Warren still matched the 45- and 80-day Steps fixtures and confirmed the 10-day slot was empty following the prior milestone's intentional deletion.
- Before installing the seeder, Warren initialized the separately consented demo cache and confirmed all 270 metric-days empty in the September 6–December 4 inclusive window. The existing Toolbox values did not appear in the demo scope.
- The original unscoped live regression run before any seeder writes reported matching Toolbox Steps and Exercise and a stable Sleep daily/boundary mismatch. The same run found the matching Sleep session. This pre-seed baseline is separate from the demo source results.
- Android granted all three seeder write permissions. The seeder reported 2,873 of 2,873 fixture IDs processed across 15 batches. Warren reconciled three 30-day windows through native Health Connect and received 197 populated metric-days, all attributed to `com.warren.demoseeder`. Every selected Steps and Exercise value matched, including the October 19 Exercise total beyond basic history access.
- The provider's selected mismatches agree with clipping Sleep sessions whose starts occur inside each queried date. The supplied reference also includes the morning portion of sessions that started the previous day. The canonical dataset has starts on 64 distinct dates in this window and overlaps 88. October 19 and November 20 have only carry-in Sleep. On November 16, the reported 3,960 seconds is exactly the late session's overlap after 22:54. The 23,700 seconds from the earlier night's session are absent from that daily aggregate. Warren retains the native totals and keeps raw sessions available through the scoped live interface.
- After Warren restarted in the final in-place APK update, the consented local demo cache still held all 270 metric-days. Native queries returned an exact single match for each of the three carry-in Sleep sessions, the October 25 DST Sleep session (02:50 +02:00 to 09:24 +01:00, 27,240 elapsed seconds), and Strength training, Stretching and Running. That confirms the three omitted daily portions correspond to records present in Health Connect. [Sleep aggregate API](https://developer.android.com/reference/kotlin/androidx/health/connect/client/records/SleepSessionRecord)
- Repeating Seed completed all 15 batches. An immediate full reconciliation returned the same daily result fingerprint `033e62e45bb67295`, the same 197 populated metric-days, and the same displayed synthetic values. The fingerprint covers the dates, metric states, values and origins of all 270 rows. It excludes cache timestamps.
- The user ran exact-ID cleanup twice, including a retry on the already-clean source. The UI reported 2,873 fixture IDs processed across 16 typed batches on the retry. Warren reconciled the demo-only cache and confirmed all 270 rows empty. A separate three-window reconciliation of the retained Toolbox cache still found the original 45- and 80-day Steps fixtures and the prior empty 10-day slot.
- With explicit user approval, the seeder restored all 2,873 fixture IDs in 15 batches. Warren's final three-window reconciliation returned `033e62e45bb67295` again, with all 197 populated rows attributed exclusively to `com.warren.demoseeder`. The demo records are present on the test phone and Warren was left in Demo Seeder source mode.

Android 13 remains unverified. These checks cover one approved synthetic profile, the Health Connect module present on that phone, and its real December 5 query window. The completed December 5 row and December 6 demo window were outside the device's completed-day query range during this run. The profile's clock, export settings and source priority were never changed.
