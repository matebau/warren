# Warren on iOS

The iOS app is the **same Flet app** as the Android build (`Attila/final_app_llm_v2`). The Python UI code, screens and layout are shared. Swift is added only where iOS needs a native bridge:

| Feature | Android | iOS |
|---|---|---|
| UI (Home, Import, Finance, Calendar, Health, Warren Chat, Profile) | Flet | Same Flet code |
| Bank statement import (Revolut CSV) | FilePicker → `statement_import` | Same flow. The iOS file picker hands over bytes, which are written to a temp file under app storage. |
| Receipt photo (camera / gallery) | flet-camera, FilePicker | Same (`NSCameraUsageDescription`, `NSPhotoLibraryUsageDescription`) |
| Health data | Health Connect (Kotlin) | **Apple HealthKit (Swift)**, same channel and JSON contract |
| Device calendar | CalendarContract (Kotlin) | **EventKit (Swift)**, same channel and payload |
| Automatic payment capture from bank notifications | NotificationListenerService | **Not possible on iOS.** Apps can't read other apps' notifications. The same section is shown disabled, with a button to Import. |
| Location in chat | flet-geolocator | Same (`GeolocatorIosConfiguration`) |
| App data (SQLite, receipts) | App-private storage | App Support directory in the sandbox (`platform_support.resolve_storage_root`) |

Platform checks live in one place: `platform_support.py` (`is_android`, `is_ios`, `is_native_mobile`).

## Prerequisites (macOS)

1. **Xcode 15 or later** from the App Store. Open it once, accept the license, and install an iOS Simulator runtime (Xcode → Settings → Components).
2. Point the command-line tools at it:

   ```bash
   sudo xcode-select -s /Applications/Xcode.app/Contents/Developer
   ```

3. **CocoaPods 1.16 or later**: `brew install cocoapods`.
4. **uv** (Python). Flet downloads the matching Flutter SDK (3.47.9 for Flet 1.1.4) on the first build.

## Run in the iOS Simulator (no Apple account needed)

From `Attila/final_app_llm_v2`:

```bash
uv run --with flet-cli==1.1.4 flet build ios-simulator -v
xcrun simctl boot "iPhone 16"   # or any installed iPhone simulator
xcrun simctl install booted build/ios-simulator/Warren.app
xcrun simctl launch booted com.warren.warren
```

Python logs from the Simulator:

```bash
xcrun simctl spawn booted log stream --style compact --predicate 'sender == "dart_bridge"'
```

**Health data in the Simulator:** open the Simulator's **Health** app and add data by hand (Browse → Activity → Steps → Add Data; Sleep; Workouts). Then open Warren → Health and allow access.

## Run on an iPhone

1. Find your Apple **Team ID** (Xcode → Settings → Accounts) and set it in `pyproject.toml` under `[tool.flet.ios]` as `team_id = "XXXXXXXXXX"`, or pass `--ios-team-id`.
2. Build with `uv run --with flet-cli==1.1.4 flet build ipa -v`, then install the result with Xcode (Window → Devices and Simulators), or open `build/flutter/ios/Runner.xcworkspace` and press Run with the phone selected.
3. On the iPhone, enable **Developer Mode** (Settings → Privacy & Security), and trust the developer profile on first launch.

### Apple Health on a real iPhone: signing

HealthKit needs the `com.apple.developer.healthkit` entitlement, which is set in `pyproject.toml` under `[tool.flet.ios.entitlement]`. The provisioning profile must allow it.

- **Paid Apple Developer Program:** enable HealthKit on the App ID `com.warren.warren`. Xcode's automatic signing does this for you.
- **Free Apple ID (Personal Team):** if Xcode refuses the HealthKit capability, the app still runs, but the Health screen can't read data. Use the fallback below.

## How the Apple Health connection works

`extensions/warren_health_connect/src/flutter/warren_health_connect/ios/` holds a read-only HealthKit bridge on the same `com.warren.healthconnect/steps` method channel as Android. It returns the same JSON contract, so the Python health screen, history store, sleep features and Warren Chat analytics work unchanged.

- **Steps:** daily cumulative sum from local midnight.
- **Sleep:** asleep samples (Core, Deep, REM, Unspecified), merged so overlapping sources aren't double counted. Sessions are contiguous asleep samples with gaps of 30 minutes or less.
- **Exercise:** `HKWorkout` time per local day. `exercise_type` is Apple's `HKWorkoutActivityType` raw value, not the Health Connect code.
- **Source:** every value is tagged `com.apple.health` (`SourceMode.HEALTHKIT`). History is cached in `healthkit-history-v1.sqlite3`.
- **Permissions:** HealthKit never tells an app whether read access was denied. After the prompt has been answered, Warren treats metrics as "ready". A type the user switched off just shows no data.

## Alternative if direct HealthKit access isn't possible

Use this if, for example, there is no paid developer account for a phone demo:

1. **Apple Health export (recommended fallback):** iPhone Health app → profile picture → *Export All Health Data* produces `export.zip` with `export.xml`. Warren could import it like a bank statement, using a streamed `iterparse` over `HKQuantityTypeIdentifierStepCount`, `HKCategoryTypeIdentifierSleepAnalysis` and `HKWorkout` into the same `healthkit-history-v1.sqlite3`. It's offline, needs no entitlement, and works with any signing. The drawbacks are that it's manual and the file is large. *Not built yet.*
2. **Health Auto Export (third-party iOS app):** pushes JSON over REST on a schedule. It needs a reachable endpoint and a premium subscription, so it's less suited to this app.
3. A Shortcuts automation (Find Health Samples → Get Contents of URL) is possible but fragile.

## Verified and still to verify

- Python test suite: `PYTHONPATH=extensions/warren_finance_notifications/src:extensions/warren_health_connect/src:extensions/warren_device_calendar/src python -m unittest discover -s tests`. It needs flet 1.1.4 and the app's other dependencies; see the change log.
- The HealthKit Swift was type-checked against the macOS HealthKit SDK. The full iOS build is verified with `flet build ios-simulator` once Xcode is installed.
