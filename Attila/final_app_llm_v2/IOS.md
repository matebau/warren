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

## Try it in a browser (any OS, including Windows)

The same UI runs as a local web app. Phone-only features (camera, live Apple Health, device calendar) are off, but the bank statement import and the Apple Health export import work. From `Attila/final_app_llm_v2`:

```bash
uv run --no-project --python 3.12 --with-editable ./extensions/warren_health_connect --with-editable ./extensions/warren_finance_notifications --with-editable ./extensions/warren_device_calendar --with flet==1.1.4 --with flet-cli==1.1.4 --with flet-web==1.1.4 --with flet-secure-storage==1.1.4 --with flet-camera==1.1.4 --with flet-geolocator==1.1.4 --with flet-permission-handler==1.1.4 --with httpx --with tzdata --with pydantic --with "google-genai>=3.3,<4" flet run --web --port 8551 main.py
```

Install the extensions as packages, as above. `flet run` replaces `PYTHONPATH`, so pointing it at the extension `src` folders does not work here.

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

1. **Apple Health export (built in):** Warren can import the file the Health app exports. Because HealthKit never reveals whether read access was denied, the import is always available on iOS, even when live HealthKit works.
   - **Export on the iPhone:** Health app → profile picture → *Export All Health Data* → *Export*. Wait for it to finish (a few minutes for years of data), then *Save to Files*. The result is `export.zip` (inside: `apple_health_export/export.xml`; the XML name is localized on some phones, e.g. `exportálás.xml`).
   - **Import in Warren:** Health screen → *Import Health export* → pick `export.zip` (a bare `export.xml` works too). A progress line shows the records scanned. After the import Warren shows the export (caption *Showing Apple Health export · first day – last day*); *Use live Apple Health* switches back, *Use imported export* returns to it. The choice is saved in `health-source.json`. On desktop/web the same button sits on the "phone app" card, so the team can test without a phone. Android is unchanged.
   - **What's imported:** the last 90 days of steps (`HKQuantityTypeIdentifierStepCount`), asleep sleep stages (Core, Deep, REM, Unspecified, legacy Asleep; *In bed* and *Awake* are ignored) and `Workout`s (with Apple's `HKWorkoutActivityType` raw value, unknown types as 3000 = other). Local days use the device time zone.
   - **Dedupe:** iPhone and Apple Watch both record steps, so Warren totals each source per local day (records crossing midnight are split by time) and keeps the largest source, approximating HealthKit's own source priority. Sleep is the union of asleep intervals across sources; sleep sessions merge gaps of 30 minutes or less, like the HealthKit bridge. Workout time is the union per day.
   - **Storage:** parsed values go to `apple-health-export-v1.sqlite3` (replaced atomically on each import) and are served through `AppleHealthExportConnector` with the same contract as the bridge, as `SourceMode.HEALTH_EXPORT` (origin `com.apple.health.export`, cache `health-export-history-v1.sqlite3`). Live HealthKit data is never mixed with or overwritten by the import. Warren Chat reads it after `healthkit-history-v1.sqlite3`. The day the export was made is marked partial.
   - **Privacy:** the file is streamed and processed on the device (never extracted, never uploaded). Only daily totals and session times are kept; the export itself is not copied (on web, the browser upload is written to `tmp/` and deleted after the import).
   - **Performance:** streamed with an incremental XML parser that drops each record after reading it; a 200 MB synthetic export (650k records) parsed in about 3 s with under 20 MB extra memory on a Mac. The internal DTD is skipped, and no external entities are ever fetched.
2. **Health Auto Export (third-party iOS app):** pushes JSON over REST on a schedule. It needs a reachable endpoint and a premium subscription, so it's less suited to this app.
3. A Shortcuts automation (Find Health Samples → Get Contents of URL) is possible but fragile.

## Verified and still to verify

- Python test suite: `PYTHONPATH=extensions/warren_finance_notifications/src:extensions/warren_health_connect/src:extensions/warren_device_calendar/src python -m unittest discover -s tests`. It needs flet 1.1.4 and the app's other dependencies; see the change log.
- The HealthKit Swift was type-checked against the macOS HealthKit SDK. The full iOS build is verified with `flet build ios-simulator` once Xcode is installed.
