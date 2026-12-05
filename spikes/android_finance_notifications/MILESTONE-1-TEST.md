# Finance notification spike verification

## Offline build and tests

Use the approved local toolchain. The listener Flet extension targets Python 3.12 and Flet 1.1.4. The Android build uses Flutter 3.47.9, JDK 17, SDK 36 and Gradle 9.3.1.

| Check | Command |
|---|---|
| Python contract and Flet diagnostic controls | With `PYTHONPATH` set to the absolute `spikes/android_finance_notifications/extension/src` path, run `python -B -m unittest discover -s spikes/android_finance_notifications/tests -v` |
| Listener build | From `spikes/android_finance_notifications/app` run `flet build apk --output build/milestone1 --arch arm64-v8a --no-android-splash --yes -v` |
| Emitter build and JVM tests | From the repo root run `gradle -p spikes/android_finance_notifications/fixture_emitter --offline --daemon assembleDebug testDebugUnitTest` with the initialized Gradle cache |
| APK inspection | `apksigner verify --verbose`, `aapt dump badging`, `aapt dump permissions` and `aapt dump xmltree <apk> AndroidManifest.xml` |

The Python suite passed all 14 tests. They exercise typed integer amounts and UTC timestamps, strict source and shape, immutable rows, stable cursor validation, local consent, authorization changes, lifecycle race handling and confirmation before disconnect. A temporary SQLite smoke test executes the listener's table definitions, checks stored fields and confirms that a raw synthetic key marker is absent. The emitter passed all five JVM fixture tests. It uses `com.warren.financefixture` and produces `fixture_emitter/build/outputs/apk/debug/warren-finance-fixture-debug.apk`. Its SHA-256 is `8c45d9965c9545234b32d0913cc7c56d540f41753c477e5caf82c0dc8fbddaed`. The APK signature v2 verified, backup is disabled, and only the emitter requests `POST_NOTIFICATIONS`.

The final generated Android listener library passed all seven JVM tests with `gradlew.bat :warren_finance_notifications:testReleaseUnitTest --offline --console=plain` from `app/build/flutter/android` using the embedded Python variables below. The independent build also passed with
`gradle.bat -p $env:TEMP/warren-finance-native-jvm-01a2 --offline --console=plain testReleaseUnitTest`
under the same JDK and SDK. It tests safe source gating before field access, exact parsing,
replay identity, gate changes and bounded queued work. The native SQLite
on-device checks are separate.

On the Windows build host, a local wheelhouse supplied the pinned universal Flet wheel and the Android ARM64 `msgpack==1.2.4` wheel after direct packaging could not resolve Flet. The initial Windows symlink failure occurred after Flutter resolved packages but before it generated the Android plugin registrant. A subsequent build that skipped pub resolution packaged but crashed at launch in Flutter's JNI bootstrap.

The recovery used Flet's existing app staging output. From `app/build/flutter`, move the generated Windows runner aside inside the ignored build directory, run `flutter pub get --offline --suppress-analytics`, and verify that `android/app/src/main/java/io/flutter/plugins/GeneratedPluginRegistrant.java` includes JNI and the finance plugin. Point `SERIOUS_PYTHON_SITE_PACKAGES` and `SERIOUS_PYTHON_APP` to absolute `app/build/site-packages` and `app/build/python-app`, set `SERIOUS_PYTHON_VERSION=3.12` and `SERIOUS_PYTHON_BUNDLE_ID=com.warren.financenotificationspike`, then run `flutter build apk --target-platform android-arm64 --build-name 0.1.0 --no-pub --no-version-check --suppress-analytics`. Copy `build/app/outputs/flutter-apk/app-release.apk` to the listener output path below. The host settings stayed unchanged.

The signed listener output is `app/build/milestone1/warren-finance-notifications-spike.apk`, SHA-256 `c10ee053a4150f0e83c748a56c42a1e88e31a0f71f3c329c6cb57ad391e4d5fa`. It verifies under APK Signature Scheme v2, is ARM64, has min SDK 28 and target SDK 36, and uses `com.warren.financenotificationspike`. Merged backup is disabled. The APK requests no platform permissions. The listener component is non-exported and protected by the Android binding permission. The package's only uses-permission is its generated private AndroidX internal permission.

## Synthetic Android device procedure

Use Android 15/API 35 on the approved synthetic profile. Installation uses `adb -s <device> install -r <apk>`. Use Android settings for any grants or notification channel changes. Read only the two test apps' own foreground fields and normalized diagnostics. Avoid system notification dumps, raw notifications, other packages' content and real payments.

1. Verify the fresh listener shows local consent off and the OS grant off. With emitter posting permission, post a fixture while the listener is unauthorized. A later explicit enable should still show an empty cache. The JVM gate test verifies unrelated packages cannot reach the extras reader.
2. With both grants and local consent active, record exactly one normal and one silent observation. Try the dedicated block-test channel while blocked, then restore it and try again. Compare accepted/rejected counters before and after the disabled-channel test.
3. Post the replay and changed update with the original fixture key. Check that the duplicate and ambiguity counters increment while the first row remains. Post two identical payments with distinct keys and check both survive. Send eight negative fixtures and verify no observations.
4. Close Warren's activity with Back, use the emitter's delayed transit fixture, and reopen Warren. A separate lock fixture is available if safe, and process restart is a separate test. These checks do not imply continuous capture.
5. Turn off listener access in Android Settings and verify rows are hidden. While off, post a previously unused fixture if available. App-level confirmed clear disables capture and deletes only the synthetic staging cache. On manual regrant and explicit local enable, no prior active notifications should reappear. Keep the health packages and fixtures intact.

## Physical Android 15/API 35 observations

Both verified APKs installed on the approved phone. The corrected listener opened its diagnostics after JNI registration was restored. The emitter posting permission was granted manually. Warren started with app consent off, the Android listener grant off, and the listener disconnected. A single normal synthetic post was attempted during that starting state.

After the user enabled local consent and granted Android access separately, Warren showed connected with zero accepted observations. The active pre-authorization post did not backfill. The first two authorized fixtures matched via the native Android listener and local SQLite:

| Fixture | Amount | Android posted CET | Native captured CET |
|---|---:|---|---|
| Fixture Grocery, normal | 125,000 HUF minor units | 22:34:59.518 | 22:34:59.771 |
| Fixture Cafe, silent | 350 EUR minor units | 22:35:39.739 | 22:35:39.960 |

Both fixtures were posted from the emitter while Warren's Flet activity was in the background. After returning to Warren, an explicit refresh displayed the stored rows. These timestamps measure notification delivery, with no underlying payment timing. With two accepted observations, the listener had also rejected one group summary. Replay kept the first row and added one duplicate count. A changed update kept the first row and added one ambiguity count. Two distinct keys created two Fixture Market observations of 199,000 HUF minor units each, with different post timestamps. Sending eight negative fixtures added eight rejections and zero rows. The total afterward was 4 accepted, 9 rejected, 1 duplicate, 1 ambiguous update, 0 drops and 0 failures.

The user disabled only the emitter's dedicated block-test channel. The emitter reported one notify call on a disabled channel. After an explicit refresh, Warren still reported 4 accepted, 9 rejected, 1 duplicate and 1 ambiguous update. Android blocked delivery before Warren could parse it.

The user restored the dedicated channel. Fixture Books appeared as 725 USD minor units, posted at 22:51:50.231 and captured at 22:51:50.481 CET. After leaving Warren for Home and scheduling a 12-second delayed post, the Home test also left the emitter's activity in the background. Warren recovered Fixture Transit as 247,500 HUF minor units on reopening. Android posted it at 22:52:11.677 and the native service captured it at 22:52:11.936 CET.

An app-scoped force-stop terminated Warren's original process. A cold launch had a different PID and still showed six accepted observations, including Fixture Transit. The Android grant was still on, and the listener reported disconnected after the restart. This is evidence of storage persistence after process death. It provides no capture guarantee during force-stop.

The user revoked the Android listener grant while local consent remained on. Warren reported disconnected and withheld all observations and counters. The emitter made one enabled-channel notify call for the previously unused Fixture Lock Test during this interval. After the user restored the grant, Warren reconnected and still reported six accepted, nine rejected, and one duplicate. The missed post did not backfill.

After the grant was restored, the emitter scheduled Fixture Lock Test for 12 seconds later. Android reported Dozing at 22:56:26 and 22:56:41 CET. Within that screen-off interval, Android posted the fixture at 22:56:37.093 and Warren captured it at 22:56:37.364 CET. After unlocking and refreshing, Warren showed the expected 267,500 HUF minor units and seven accepted observations, with zero drops and zero failures.

With the user's approval, Warren cleared and disconnected its local synthetic cache while the Android grant stayed on. The emitter posted a normal fixture while local consent was off. Explicitly enabling local consent showed zero accepted, zero rejected, zero duplicates and no observations. A final clear and disconnect left local capture off and the Android listener grant on.

DND, reboot and Android 13 were not tested.

## Real Google Wallet capture

**REAL GOOGLE WALLET UNVERIFIED.** The app's only allowlisted source is the synthetic emitter. The fixture data establishes the listener and staging mechanics only. The next step is a separate, user-approved test using an ordinary transaction and sanitized on-device comparison as described in the [handoff](README.md#next-phase).
