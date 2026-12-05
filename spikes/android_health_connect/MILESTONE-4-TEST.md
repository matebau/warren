# Milestone 4 longitudinal verification

## Commands

From the spike directory, set `PYTHONPATH` to `extension/src` and run `python -B -m unittest discover -s tests -v`. Use the Kotlin `:warren_health_connect:testReleaseUnitTest --console=plain` command and build environment recorded in [Milestone 2](MILESTONE-2-TEST.md#commands). The Python tests use synthetic responses and a real temporary SQLite file. The Kotlin tests cover timezone and pagination primitives.

From `app/`, build the new artifact with `flet build apk --output build/milestone4 --arch arm64-v8a --no-android-splash --yes -v`. Inspect `build/milestone4/warren-health-connect-spike.apk` with `apksigner verify --verbose`, `aapt dump badging`, and `aapt dump permissions`. Check the merged manifest for disabled backup. Select the authorized synthetic phone with `adb devices` and verify its Android release, API, and local date using `adb shell getprop ro.build.version.release`, `adb shell getprop ro.build.version.sdk`, and `adb shell date +%Y-%m-%d`. Use `adb -s <device> install -r <apk>` to keep the existing Warren package and provider records.

## Phone procedure

Use the authorized synthetic test phone and Google's official Health Connect Toolbox. On Dec 5, 2026 the following three completed days are 10, 45, and 80 days back. Choose and confirm each start date in Toolbox and use local 12:00 with a 10-minute duration. Preserve the Milestone 2 records.

| Date | Steps | Expected with basic access | Expected with older access |
| --- | ---: | --- | --- |
| Nov 25, 2026 | 310 | Match | Match |
| Oct 21, 2026 | 345 | Outside the basic cache scope | Match |
| Sep 16, 2026 | 380 | Outside the basic cache scope | Match |

Use **Request basic access** for selected per-type grants and **Request older history** for the separate older-data prompt. Decline older data first. Use **Enable local synthetic cache** and confirm the recent match and limited older days. **Probe older Steps fixture** makes one explicitly selected synthetic aggregate call to test the provider cutoff without writing it to SQLite. Accept older data through the independent prompt, then **Refresh history**. Check exact match status, repeat refresh, and relaunch the same app to verify that older values remain while the foreground refresh rereads only recent days. When authorized, remove only the explicitly identified Nov 25 synthetic 310-step record and run **Reconcile retained history**. Check that the old value becomes a confirmed empty row. Revoke older history and an individually selected metric through Android Settings. Inspect the cache view before a new refresh and verify that unauthorized data is absent. Leave the prior fixture records intact.

The harness uses a Toolbox data-origin filter for this procedure. Other origins and identifiable records stay out of device output and test logs. Keep the provider's scheduled export settings as they are unless the user approves a change.

## Observed results on Dec 5, 2026

- 59 Python tests passed, including all 34 prior tests and 25 new bridge, lifecycle, reconciliation, and SQLite tests.
- Six Kotlin JVM tests passed, including the two new conservative-boundary cases.
- ADB confirmed the connected physical phone was Android 15/API 35 with the built-in provider and official Toolbox. The package's first install was Dec 5, so the 45- and 80-day fixtures are outside the earliest possible default grant window for this install.
- In the initial signed build, the separate native prompt was declined. Android showed history denied and Steps and Exercise granted with Sleep denied. Warren matched the 10-day Steps fixture, marked the 45- and 80-day positions limited, and confirmed 58 metric-days across the two granted metrics.
- After separately granting older history, ADB confirmed that Android granted the history permission. Warren matched all three Toolbox Steps fixtures and confirmed 180 complete metric-days across Steps and Exercise. The same results were visible after stopping and reopening only the Warren process.
- The final ARM64 build was installed with the same package identity. The APK signature and merged manifest verified Steps, Sleep, Exercise, and History read permissions, with no Health Connect write/background permission, no internet permission, and backup disabled.
- After reopening the final build, Warren still matched the 45- and 80-day fixtures and planned one recent window. The user removed only the Nov 25 Toolbox fixture through Health Connect's individual-entry controls. Before full reconciliation the old cached result still matched. After reconciling three windows, that date returned confirmed empty while the 45- and 80-day fixtures still matched. The explicitly scoped 45-day provider probe matched with older access granted.
- After revoking only history, Android reported that grant off and left Steps and Exercise on. Warren returned to a 58-metric-day basic window, with both older dates limited. Without changing the Oct 21 source record, the same native 45-day probe returned empty. The connector does not use this truncated provider result as proof that the older date had no data.
- After revoking Exercise separately, Android confirmed that only Steps remained granted. Warren exposed 29 confirmed Steps days and no Exercise or Sleep rows. The revoked history dates remained limited.
- The inherited seven-day Steps regression matched in the final installed APK. The previous Milestone 2 artifact and evidence remain available separately.

Android 13 was not tested. No external storage, clock changes, wearables, or source-record export was used. Current-day snapshots and background execution were deferred.
