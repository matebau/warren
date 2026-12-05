# Milestone 2 verification

## Fixture and checks

The harness queries Nov 28 to Dec 5, 2026 in `Europe/Budapest` with Dec 5 excluded. Preserve the previously verified Steps fixture and its historical verification. Use Google's Health Connect Toolbox for the other records. Choose only the read permissions needed for the Warren check and only the write permissions needed for Toolbox fixture entry.

| Metric | Synthetic fixture | Expected native read |
| --- | --- | --- |
| Steps | Existing three Toolbox records | Daily sequence `null, 111, null, 222, null, 444, null` |
| Sleep | Dec 2 23:30 to Dec 3 07:00, with no stages | Dec 2 `1800 s`, Dec 3 `25200 s`, one original `27000 s` session with Toolbox source |
| Exercise | Running on Dec 3, 12:00 to 12:30, with no segments or route | Dec 3 `1800 s`, one original `1800 s` session with type `56` and Toolbox source |

In Toolbox 2.3.5, choose and confirm the start date, enter the local start time, and set **Duration** to 7 h 30 min for Sleep or 30 min for Running. The end time is computed by Toolbox. Its date state can retain sub-minute precision while its time picker displays whole minutes. The harness verifies the original timestamps at the precision Toolbox exposes and verifies elapsed duration exactly. For Sleep, it computes both exact whole-second totals from the synthetic session's original timestamps and independently checks the provider's daily totals against them. The one-day Dec 3 query must return the same after-midnight total and original full interval once. All other queried days should be missing. The harness emits aggregate numbers only after matching the known synthetic Sleep source, time and duration. Unexpected values and session details stay off its screen and out of logs.

Verify the existing Steps grant with Sleep and Exercise still denied. Next check that sleep and exercise return empty with grants before writing their fixtures. Check the synthetic fixtures after saving the records and confirm stability across two reads. Revoke a single metric through Android Settings and confirm the remaining metrics are still readable.

## Commands

Build in `app/` using Python 3.12, JDK 17, Flutter 3.47.9 and Android SDK 36. On Windows, use the generated-runner workaround in the [connector guide](CONNECTOR.md) if needed.

```powershell
flet build apk --arch arm64-v8a --no-android-splash --yes -v
apksigner verify --verbose build/apk/warren-health-connect-spike.apk
aapt dump badging build/apk/warren-health-connect-spike.apk
aapt dump permissions build/apk/warren-health-connect-spike.apk
adb devices
adb -s <device> shell getprop ro.build.version.release
adb -s <device> shell getprop ro.build.version.sdk
adb -s <device> shell service check healthconnect
adb -s <device> install -r build/apk/warren-health-connect-spike.apk
```

From the spike root, point `PYTHONPATH` to `extension/src` and run `python -B -m unittest discover -s tests -v`. From `app/build/flutter/android`, set `SERIOUS_PYTHON_SITE_PACKAGES` and `SERIOUS_PYTHON_APP` to the absolute `app/build/site-packages` and `app/build/python-app` paths, `SERIOUS_PYTHON_VERSION` to `3.12` and `SERIOUS_PYTHON_BUNDLE_ID` to `com.warren.healthconnectspike`. Then run `gradlew.bat :warren_health_connect:testReleaseUnitTest --console=plain`.

## Observed results on Dec 5, 2026

- The Python contract, harness, and mocked service tests passed 29 of 29. The Kotlin JVM date and paginator tests passed 4 of 4. The pagination tests exercise an empty intermediate page, an empty end token, repeated-token failure, and duplicate provider IDs. Multi-page reads on the physical phone were not part of this fixture.
- The signed ARM64 release built and updated the installed spike on the physical Android 15/API 35 phone. Inspection confirmed exactly the three health read grants, no internet permission and disabled app backup.
- The Steps grant and Exercise denial were applied in separate native prompts. The app returned the exact Steps fixture on repeated explicit reads while Sleep and Exercise were denied. The legacy relative Steps wrapper independently matched the same fixture.
- After the separate Sleep and Exercise grants, both metrics returned an empty seven-day series on two successive reads. The existing Steps fixture continued to match.
- The first comparison expected zero seconds in Toolbox's timestamps and correctly reported a mismatch. The same saved records matched after the harness compared the visible times to minute precision and independently verified exact whole-second totals. The original Sleep session lasted `27000 s`. Its native daily contributions were `1791 s` on Dec 2 and `25208 s` on Dec 3 after each day's sub-second part was truncated. The one-day Dec 3 read returned `25208 s` and the same original full interval once. Running matched the expected type `56`, elapsed `1800 s`, and Dec 3 total `1800 s`. All three metrics matched on the repeated read.
- After Sleep-only revocation in Android Settings, Android reported Sleep denied with Steps and Exercise still granted. Warren returned Sleep denied on both reads, and Steps and Exercise continued to match their fixtures. The existing Steps fixture and the two new synthetic sessions were preserved on the phone.

Android 13 was reviewed against the provider and rationale documentation. A physical Android 13 test was not run. Resting heart rate and HRV were deferred. Release eligibility for financial-behavior use remains open.
