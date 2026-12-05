# Warren Health Connect spike

Start with the [host handoff](HANDOFF.md) for integration. The [connector guide](CONNECTOR.md) covers live reads, and the [longitudinal guide](LONGITUDINAL.md) covers optional older-data access and local retention. The instructions below document the original Steps-only spike at [`f0c9720`](https://github.com/matebau/warren/commit/f0c972072132bc9ffd7a87390c30728230da243a).

## Milestone 1 reproduction

This Android-only Flet app reads the previous seven complete calendar days of Steps through Health Connect. It uses the phone's timezone and calculates each local midnight independently. AndroidX `StepsRecord.COUNT_TOTAL` applies Health Connect's native aggregation and source priority. A day without a total is `None`. The app uses `READ_STEPS` and keeps results in memory on the device.

## Build and install

Use Python 3.12, JDK 17, Flutter 3.47.9 and Android SDK 36. From `spikes/android_health_connect/app` in a virtual environment:

```powershell
python -m pip install 'flet[cli]==1.1.4'
flet build apk --arch arm64-v8a --no-android-splash --yes
adb devices -l
adb -s <device> shell getprop ro.build.version.release
adb -s <device> shell getprop ro.build.version.sdk
adb -s <device> shell service check healthconnect
adb -s <device> install build/apk/warren-health-connect-spike.apk
```

Use `aapt dump badging <apk>` and `apksigner verify <apk>` before installing. The Warren package is `com.warren.healthconnectspike`. Android 14 and later provide Health Connect through the system. On older supported versions, install the provider from Google Play. [Health Connect provider](https://play.google.com/store/apps/details?id=com.google.android.apps.healthdata)

Download the official Toolbox ZIP, verify its APK and install it on the same device. The official Toolbox 2.3.5 APK targets API 33 and can show a Play Protect warning on newer phones. If the device offers an app-specific installation approval, leave Play Protect enabled and use that approval for the verified Toolbox package. [Google's Toolbox download and instructions](https://developer.android.com/health-and-fitness/health-connect/test/health-connect-toolbox)

If the Windows host reports a desktop plugin symlink error after **Packaged Python app** and **Registered app user extensions**, move aside the generated Windows runner and retry from `spikes/android_health_connect/app`:

```powershell
Rename-Item -LiteralPath 'build/flutter/windows' -NewName windows-spike-disabled
flet build apk --arch arm64-v8a --no-android-splash --yes
```

## Verify on the phone

1. Open Warren and tap **Request Steps access**. Deny the request, then tap **Read seven complete days**. Warren should report that Steps access was denied or revoked.
2. Tap **Request Steps access** again and grant Steps. If the dialog does not appear again, enable Steps for Warren under **Health Connect → App permissions**. Tap **Read seven complete days**. On a clean test device before importing fixtures, expect seven missing totals. If data already exists, preserve it and use a clean test device for this sequence.
3. Before writing fixtures, verify **Health Connect → Manage data → Backup and restore → Scheduled export** is off if present. In Toolbox, open **Insert Health Record → Activity → Steps**. Grant Toolbox permission to write Steps. Add one record from 12:00 to 12:10 local time on each date below. Use complete days relative to the phone's date and avoid letting the date roll over during the test.

   | Day | Steps |
   | --- | ---: |
   | Six days ago | 111 |
   | Four days ago | 222 |
   | Two days ago | 444 |

4. In Warren, tap **Read seven complete days**. Confirm **Synthetic check passed in Python**, the three expected date/count pairs and four missing totals. Warren suppresses unexpected totals in the test UI. Supported phones may begin counting steps today when an app gains Steps access. Today's date is outside the query window.
5. In **Health Connect → App permissions → Warren Health Connect Spike**, turn off Steps. Reopen Warren and confirm the read reports **Steps access denied or revoked**.

## Call from Flet

Construct `HealthConnect()` in a Flet page callback and retain the service for the page lifetime. Call `await connector.status()` to check availability and permission. Wire `await connector.request_steps()` to an explicit user action. Call `await connector.read_daily_steps()` to receive the status and, on `ok` or `empty`, the timezone and seven `{date, steps}` entries in chronological order. `denied`, `unavailable`, `update_required` and `error` are separate outcomes.

Before widening the integration, confirm that the proposed use of Steps in Warren qualifies under Google's approved uses. [Google Play Health Connect policy](https://support.google.com/googleplay/android-developer/answer/16558241)
