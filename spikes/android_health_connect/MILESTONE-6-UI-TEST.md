# Milestone 6 Health Data verification

## Reproduce the checks

- Set `PYTHONPATH` to the absolute `extension/src` directory from `spikes/android_health_connect/`. Run `python -B -m unittest discover -s tests -v` in the Python 3.12 environment with Flet 1.1.4 and tzdata 2026.6.
- Run `gradlew.bat :warren_health_connect:testReleaseUnitTest --offline --console=plain` using the [existing Kotlin runner setup](MILESTONE-2-TEST.md#commands). The connector JVM suite covers source filtering, pagination, DST boundaries, basic history lead-in and grant/date transitions.
- The unchanged seeder passed all 11 JVM tests with `gradle.bat -p spikes/android_health_connect/demo_seeder --offline --console=plain testDebugUnitTest --rerun-tasks` from the repository root.
- From `app/` run `flet build apk --output build/milestone6 --arch arm64-v8a --no-android-splash --yes -v` using the established local toolchain. Inspect the signed `app/build/milestone6/warren-health-connect-spike.apk` with `apksigner verify --verbose`, `aapt dump badging`, `aapt dump permissions` and `aapt dump xmltree <apk> AndroidManifest.xml`.

The isolated app has two menu entries, **Health Data** and **Connector diagnostics**. Health Data has locally rendered bars with date labels and values, textual permission and gap statuses, and touch controls for metric and date selection. Summary values exclude the configured partial fixture date and average observed readings only. [Host mount and lifecycle](HEALTH-DATA-VIEW.md)

The full Python suite passed 116 tests, including 18 pure projection tests and eight Flet 1.1.4 control/interaction tests. It exercises date bounds, observed-only summaries, missing versus zero, fixture cutoff, source provenance, permission narrowing, separate onboarding actions, local-cache consent and disconnect, refresh coalescing and disposal. The connector passed 12 JVM tests.

The final APK verifies with APK Signature Scheme v2, targets `arm64-v8a`, and has SHA-256 `bd12d9297f7f7a1f04bc8a844f4883446c6fe1ccf782a1e97679de7d670164c4`. Its package is `com.warren.healthconnectspike`. The merged manifest has only Steps, Sleep, Exercise and History Health Connect read permissions, with no Health Connect write or background grant and no Internet permission. Android application backup is disabled.

## Physical Sleep correction

The signed Phase A APK updated `com.warren.healthconnectspike` in place on the synthetic Android 15/API 35 phone. The existing permission grants and storage consent remained available. On December 5, 2026 in Budapest, the retained window was September 6–December 4 inclusive. One full three-window reconciliation produced native fingerprint `033e62e45bb67295`, identical to Milestone 5, and matched both derived measures for all four canonical checks:

| Date | Native Sleep (s) | Corrected calendar overlap (s) | Wake-date elapsed duration (s) |
|---|---:|---:|---:|
| Oct 19 | empty | 24,360 | 26,520 |
| Oct 25 | 32,400 | 32,400 | 27,240 |
| Nov 16 | 3,960 | 27,660 | 28,680 |
| Nov 20 | empty | 27,000 | 27,540 |

Warren read only the selected `com.warren.demoseeder` source. The date had not advanced to December 6, so the December 5 cutoff row could only be exercised by offline UI tests. No provider records or device clock settings were changed.

## Physical Health Data screen

- The in-place ARM64 install used the same package and existing locally consented source. Selecting **Health Data** rendered the three metric summaries without opening a permission prompt. The 7-day window showed 7 observed Steps dates averaging 9,625 and 7 recorded Sleep dates averaging 7h 02m. The Exercise card showed 2 observed dates and explicitly marked the gaps.
- Selecting **Last 30 days** showed November 5–December 4 inclusive and 29 observed Steps dates. **Last 90 days** showed September 6–December 4 inclusive and 88 observed Steps dates. The Sleep tab displayed 87 observed wake dates. The local date labels and values came from the existing authorized cache.
- With the user's manual approval, Sleep and older history were revoked while Steps and Exercise remained granted. ADB verified the grant flags. On foreground resume the Sleep card showed **Access denied** with no duration, while the 30-day view retained permitted Steps and Exercise and explicitly marked the early boundary outside authorized coverage.
- Physical testing found that Flet dispatches a selected local midnight as a UTC timestamp. The date-picker handler now converts that timestamp to the current device IANA zone before extracting the date. The regression test sends the previous evening’s UTC instant and expects the inclusive local date the user picked.
- In the final signed APK, after restoring Sleep and older history separately and refreshing, choosing October 19 for both endpoints displayed October 19–19 inclusive with **7h 22m** wake-date elapsed time and one observed date. The value matches 26,520 seconds from the source session, including the previous evening's portion.
- Back and reopen returned to the default seven-day view. A cold restart preserved the local consent and readings. The separate Toolbox diagnostics still matched the 45- and 80-day Steps fixtures and the previously empty 10-day slot.
- With explicit approval, **Disconnect local cache** showed a local-only confirmation. After confirmation, access remained granted and the view showed the cache disabled with no readings. **Enable local synthetic cache** rebuilt from the same native Health Connect source, and the seven-day Sleep average returned to 7h 02m. The demo cache is enabled, all four read grants are restored, and both sets of provider fixtures remain on the device.
- The synthetic Android screenshot in the local build directory shows the overview’s dark theme, wrapped touch controls, all seven date labels and the corresponding bars visible on the phone. The 90-day chart uses a horizontally scrollable row and spaced date labels.

Android 13 remains unverified. December 5 was outside the completed-day range during this phone test, so the partial-date display and its exclusion from summaries were validated offline. The teammate host was inspected read-only. [Mounting guide](HEALTH-DATA-VIEW.md)
