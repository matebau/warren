# Google Wallet and Revolut pilot verification

## Source identity and format evidence

| Source | Official Android package | Fictitious candidate grammar | Callback and fields |
|---|---|---|---|
| Google Wallet | `com.google.android.apps.walletnfcrel` | EN `Payment successful` with `USD 1,234.56 at Example Books`. HU `Sikeres fizetés` with `1 234,50 Ft · Minta Bolt`. | REAL GOOGLE WALLET UNVERIFIED |
| Revolut | `com.revolut.revolut` | EN `Card payment approved` with `€7 at Example Shop`. HU `Jóváhagyott kártyás fizetés` with `1 234,50 Ft · Minta Bolt`. | REAL REVOLUT UNVERIFIED |

The package identities come from the Play listings. BudgetBakers describes reading successful Google Pay notifications, and Expense Notification Helper describes its Wallet integration. Neither establishes the actual wording on the test phone. The table uses invented examples. The native allowlist of verified grammars is empty. The callback can count a candidate match as unverified, and every such match produces zero rows. No real callback, merchant, amount, card field, payment time or latency has been verified. [Google Wallet on Play](https://play.google.com/store/apps/details?id=com.google.android.apps.walletnfcrel) · [Revolut on Play](https://play.google.com/store/apps/details?id=com.revolut.revolut) · [BudgetBakers support](https://support.budgetbakers.com/hc/en-us/articles/27357560590098-Notification-Access-Permission) · [Expense Notification Helper](https://github.com/fanis/expense-notification)

The service uses the live posted callback and Android's posting time. Android 15 may redact sensitive notifications for listeners. The pilot uses the ordinary OS grant and requests no additional notification access privileges. It reads a bounded title after exact source, session, listener and grant checks, then title-gates access to the bounded text. It never uses active or dismissed notification history. [Listener API](https://developer.android.com/reference/android/service/notification/NotificationListenerService) · [Posting metadata](https://developer.android.com/reference/android/service/notification/StatusBarNotification) · [Notification extras](https://developer.android.com/reference/android/app/Notification#EXTRA_TEXT) · [Android 15 redaction](https://developer.android.com/about/versions/15/behavior-changes-all#otp-redaction)

## Offline checks

| Suite | Command | Result |
|---|---|---|
| Python | Set `PYTHONPATH` to the absolute `extension/src` directory and run `python -B -m unittest discover -s spikes/android_finance_notifications/tests -v` from the checkout | 22 passed |
| Native listener | Stage the extension Android `src/main` and `src/test` in the same standalone local Gradle test runner described in [Milestone 1](MILESTONE-1-TEST.md). Run `gradle.bat -p $env:TEMP/warren-finance-native-jvm-01a2 --offline --console=plain testReleaseUnitTest`. | 13 passed |
| Existing emitter | Run `gradle.bat -p spikes/android_finance_notifications/fixture_emitter --offline --console=plain testDebugUnitTest` | 5 passed. The unchanged cached JVM result was verified from the Gradle report. |

The new suites exercise exact package and simulated consent gating before snapshots, timed and independent source policy, fictional localized integer money, missing/redacted/malformed fields, non-purchase rejection, withheld candidate matches, exact Python source envelopes, source-scoped pagination and independent SQLite files. Existing checks cover the synthetic behavior, generation policy, bounded queue, replays and local persistence in SQLite. The standalone tests and SQLite schema smoke tests use fictional inputs and provide no live callback evidence for either financial source.

## ARM64 APK

The signed test APK is `app/build/milestone2/warren-finance-notifications-spike.apk`. Its SHA-256 is `577246900e72d33e1483c7870875cf663a3bbd54d3e1984487be480168db0ce4`. Application ID `com.warren.financenotificationspike`, version code 2, min SDK 28 and target SDK 36. APK Signature Scheme v2 verified with the same debug signer as the in-place Milestone 1 install. The listener remains non-exported and protected by `android.permission.BIND_NOTIFICATION_LISTENER_SERVICE`. The merged manifest disables backup and requests no Internet or sensitive platform permissions. Its only uses-permission is the existing private AndroidX internal permission.

The Windows build reused the [Milestone 1 staging recovery](MILESTONE-1-TEST.md) with local JDK 17, SDK 36, Gradle 9.3.1, Flutter 3.47.9 and Flet 1.1.4. Copy the updated Kotlin and Dart sources into the matching ignored `app/build/flutter-packages/warren_finance_notifications` paths. Compile the Python 3.12 entry point and extension files with `py_compile.compile` into their corresponding `.pyc` paths under `app/build/python-app` and `app/build/site-packages/arm64-v8a`. Reuse the embedded Python environment variables and confirm JNI and the finance plugin are present in `GeneratedPluginRegistrant.java`. From `app/build/flutter` run:

```powershell
flutter build apk --target-platform android-arm64 --build-name 0.1.0 --build-number 2 --no-pub --no-version-check --suppress-analytics
```

Copy `build/app/outputs/flutter-apk/app-release.apk` to the milestone path above. Inspect with `apksigner verify --verbose --print-certs`, `aapt dump badging`, `aapt dump permissions`, `aapt dump xmltree <apk> AndroidManifest.xml`, and `Get-FileHash -Algorithm SHA256`. The separate emitter APK was retained.

## Android device

The approved Android 15/API 35 synthetic profile accepted the APK in place over version code 1. The updated Flet activity opened after unlock. The native listener was connected and the existing Android notification grant remained on. The default synthetic consent and each real source consent were off. No real pilot was launched on this profile.

A normal post made while synthetic consent was off left the newly enabled synthetic cache empty. With synthetic consent on, native callbacks captured both posts while the emitter was in the foreground.

| Synthetic fixture | Expected and observed | Android posted CET | Native captured CET |
|---|---:|---|---|
| Fixture Grocery, normal | 125,000 HUF minor units | 23:29:24.192 | 23:29:24.416 |
| Fixture Cafe, silent | 350 EUR minor units | 23:29:25.153 | 23:29:25.381 |

After the rejected-fixture sequence, Warren showed 2 accepted, 9 rejected, 0 duplicates, 0 ambiguous updates, 0 drops and 0 failures. The nine rejections comprised two group summaries and seven unrecognized events. Both accepted records survived an app-scoped force-stop and a cold launch with a new process. No delivery during force-stop was tested.

Confirmed clear removed the two synthetic observations. Re-enabling synthetic capture showed an empty cache and zero counters. The final confirmed disconnect left synthetic capture off, both real source consents off and the Android grant on. The real caches were unused. F1 Android grant revocation evidence remains in the [previous report](MILESTONE-1-TEST.md). The OS grant was kept in place during this milestone. Real-mode transitions on the phone remain pending. The offline checks cover source removal, expiration and an authorization change before UI display.

## Remaining live evidence

Use an already-planned ordinary purchase during an explicitly approved local window. Record source callback and parser outcome separately. A zero-callback result can reflect notification delivery, app settings or a disconnected listener. A rejected callback can supply reason counts only. The device owner can provide sanitized purchase wording with fictional values to review a narrow grammar. Compare a future recognized native row locally for merchant, amount and currency, and report only match outcomes and timing summaries. Raiffeisen card payments via Wallet, real normal versus silent behavior, Android 13, reboot/DND and continuous capture during process death have no Milestone 2 evidence. After the pilot, stop capture and confirm a scoped clear. The unencrypted cache and production policy review are documented in the [contract](FINANCE-NOTIFICATION-CONTRACT.md).
