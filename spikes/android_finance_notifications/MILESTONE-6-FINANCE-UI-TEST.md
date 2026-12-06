# Financial Data verification

## Offline checks

From the repository root with Python 3.12 and Flet 1.1.4:

```powershell
$spike = (Resolve-Path 'spikes/android_finance_notifications').Path
$env:PYTHONPATH = "$spike;$spike/extension/src"
python -B -m unittest discover -s "$spike/tests" -q
```

**89 tests passed** on Windows with Python 3.12.6, including 12 added view and import-control tests. They exercise date presets and picker timezone conversion, partial today, zero versus absent data, exact currency totals and activity filters, explicit fixture import and confirmation, exact full-fixture replay, scoped clear, picker failure and sanitization, independent notification consent, revocation, and in-flight pause, resume and disposal. The importer and ledger implementations were moved into the finance extension without changing their APIs or data semantics. The isolated wheel contains the two canonical packages and the verified CSV with SHA-256 `bbf5bbae2bcecadf487bd0e4a7c2dee1fd11b37f724001e11b4a685f66861fc2`. The simulation audit, generator and totals JSON are outside the application.

The unchanged offline Gradle listener and emitter test tasks completed successfully using cached results. Their XML reports show 13 listener tests and 5 emitter tests with zero failures, errors or skips. Run `gradle.bat -p $env:TEMP/warren-finance-native-jvm-01a2 --offline --console=plain testReleaseUnitTest` and `gradle.bat -p spikes/android_finance_notifications/fixture_emitter --offline --console=plain testDebugUnitTest`.

## Signed Android build

The signed ARM64 APK is `app/build/milestone6/warren-finance-notifications-spike.apk`. Its SHA-256 is `0b30b0ef46bfd494e5e5a9b74bfee0441da709ade872115dafe5d44344a3780c`. APK Signature Scheme v2 verified with the same debug signer as the previous in-place build. Application ID `com.warren.financenotificationspike`, version code 3, min SDK 28, target SDK 36. The merged manifest disables backup. Its one uses-permission is the existing app-private AndroidX dynamic receiver permission. The listener remains non-exported with `BIND_NOTIFICATION_LISTENER_SERVICE`. The app requests no Internet, broad file, health or write permissions.

Reused the [Windows staging build](MILESTONE-1-TEST.md) with Flutter 3.47.9, Gradle 9.3.1, JDK 17 and local SDK 36. The same staging tree had JNI, the finance plugin and the Android picker in `GeneratedPluginRegistrant.java`. Compile Python 3.12 bytecode from the three canonical extension packages into their matching package paths under `app/build/site-packages/arm64-v8a`. Copy the checksum-verified CSV to `warren_finance_notifications/assets` there and compile the app entry point to `app/build/python-app/main.pyc`. Keep the staged Flutter plugin aligned with the extension source. With the embedded Python variables from the Windows build instructions, run from `app/build/flutter`:

```powershell
flutter build apk --target-platform android-arm64 --build-name 0.1.0 --build-number 3 --no-pub --no-version-check --suppress-analytics
```

Copy `build/app/outputs/flutter-apk/app-release.apk` to the milestone path above. Inspect with `apksigner verify --verbose --print-certs`, `aapt dump badging`, `aapt dump permissions`, `aapt dump xmltree <apk> AndroidManifest.xml`, and `Get-FileHash -Algorithm SHA256`. The embedded app, view and canonical package bytecode matched the freshly staged files. The bundled CSV matched the fixture checksum, and expected totals, simulation audit and generator were absent.

## Physical Android 15/API 35

Android 15/API 35 accepted the approved in-place update from version code 2 to 3. The user unlocked the device, opened Financial Data, selected the fictional demo and used **Choose demo CSV** to choose the exact file from Downloads. The app reported `Verified selected local demo CSV`, with 225 valid rows and zero invalid rows. The confirmed import added 225 rows. A separate bundled preview showed 225 previously imported rows and zero unresolved times, balance warnings or rows for review. The confirmed repeat added 0 and reused 225.

| Phone date selection | Confirmed purchase principal |
|---|---:|
| Last 7 days, November 30?December 6, 2026 | 43,870 HUF |
| Last 30 days, November 7?December 6, 2026 | 151,790 HUF |
| Last 90 days, September 8?December 6, 2026 | 493,140 HUF |
| Custom dates, September 1?December 5, 2026 | 529,070 HUF |

The custom date picker applied both inclusive endpoints. The screen showed 214 completed card purchases and zero fees in the full interval. The three preset amounts independently matched arithmetic over the supplied fictional CSV.

The daily chart showed December 5 as having no statement rows. The user-approved demo capture was enabled separately while the existing Android grant was on. The fixture emitter scheduled Fixture Transit and both apps left the foreground. On returning to Warren, Financial Data showed the exact 2,475 HUF fixture as provisional with observation time December 6 at 01:49:03 CET, while the seven-day confirmed statement total remained 43,870 HUF. The chart labeled December 6 partial and showed the provisional amount separately. The test screenshot contains the fictional chart and transaction list.

The user revoked Warren's Android notification grant. The resumed view showed `Synthetic feed Access denied` and `Provisional Unavailable`. The Transit row was absent from the recent list and the confirmed total stayed at 43,870 HUF. With separate approval, the statement clear removed exactly 225 fictional rows and left the selected range empty. Reload added 225 rows. A cold launch with a new Warren process reopened the demo and showed the expected 43,870 HUF again while Android notification access was still off.

The user restored the original Android notification grant. The confirmed synthetic-only notification clear left local capture off and the listener connected with Android access on. Financial Data still showed 43,870 HUF from the reloaded statement. The fictional CSV remains in Downloads for rehearsal and the demo scope remains loaded. A real purchase pilot was never started during these checks.

The physical EUR filter showed an empty selection. HUF restored the 43,870 HUF confirmed subtotal. The transfers and other activity filter showed the completed fictional transfers while leaving purchase totals intact. Both filters were restored to their defaults.

The run used only the verified fictional CSV and the existing synthetic emitter. Real notification fields and acquisition, Android 13, reboot/capture continuity, and production encryption or release policy were outside the test.
