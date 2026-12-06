---
name: android-flet-extensions
description: >-
  Use this skill whenever integrating, packaging, or debugging multiple native
  Android Flet 1.1.4 extensions (warren_device_calendar, warren_health_connect,
  warren_finance_notifications) in one Android APK build.
---

# Android Flet `1.1.4` Multi-Extension Packaging Runbook

Follow these verified rules (learned directly from Warren's live CI APK builds):

## 1. `minSdk` Alignment (CRITICAL)
- Gradle's manifest merger **fails immediately** if any plugin `build.gradle.kts` sets a higher `minSdk` than the host app's `minSdkVersion`.
- `warren_health_connect` and `warren_finance_notifications` require `minSdk = 28` (Android 9.0, AndroidX Health Connect 1.1.0).
- `warren_device_calendar` uses `minSdk = 21`.
- Therefore, any combined host `pyproject.toml` that includes Health Connect or Finance Notifications **MUST** declare:
  ```toml
  [tool.flet.android]
  min_sdk_version = 28
  ```

## 2. `[tool.flet.dev_packages]` & Exclusion Hygiene
- Register every local extension using hyphenated package names under both `[project].dependencies` and `[tool.flet.dev_packages]` relative to the directory containing `pyproject.toml`:
  ```toml
  [tool.flet.dev_packages]
  warren-device-calendar = "extensions/warren_device_calendar"
  warren-health-connect = "extensions/warren_health_connect"
  warren-finance-notifications = "extensions/warren_finance_notifications"
  ```
- Exclude `"extensions"` in `[tool.flet.app] exclude` so Kotlin/Dart source trees are not duplicated inside the Python asset bundle.
- Do **not** pre-run `pip install ./extensions/...` in CI before `flet build apk`; let `flet build apk` resolve `[tool.flet.dev_packages]` cleanly without leaving `.egg-info/` artifacts in the extension tree.
- Watch out for pinned transitive versions across extensions (e.g., `warren_health_connect` pinning `tzdata==2026.6` vs host `tzdata>=2024.1`) and align them before CI builds.

## 3. Android Manifest & Backup Flags
- Both `warren_health_connect` and `warren_finance_notifications` declare `<application android:allowBackup="false">`. Verify the merged manifest builds cleanly without `allowBackup` attribute conflicts.
- Declare runtime permissions (`CAMERA`, `ACCESS_COARSE_LOCATION`, `INTERNET`, `READ_CALENDAR`) cleanly under `[tool.flet.android.permission]`; plugin-specific Health Connect and `BIND_NOTIFICATION_LISTENER_SERVICE` declarations come from each plugin's `AndroidManifest.xml`.

## 4. Service Construction & App Lifecycle in `main(page)`
- Construct every `ft.Service` subclass **once inside `main(page)`** in the active page context (Flet `1.1.4` auto-registers services on construction).
- Import native extensions lazily (`try: from ... except ImportError: ... = None`) so desktop `flet run` and offline `unittest` never fail when native extensions aren't installed.
- Wire `page.on_app_lifecycle_state_change`:
  - `RESUMED` → `await health_history.on_resume()`, `await mounted_health_view.resume()`, `await mounted_finance_view.resume()`.
  - `PAUSED` / `INACTIVE` → call `.pause()` synchronously on mounted views and `health_history.on_pause()`.
- Call `.dispose()` before permanently unmounting a reusable extension view handle.

## 5. ARM64 Wheel Safety & CI Diagnostics
- Never add Python dependencies that require compiled native C libraries lacking ARM64 Android wheels (e.g., `pypdfium2` inside `pdfplumber`). Use pure-Python wheels (`pypdf`, `httpx`, `tzdata`, `google-genai`) on Android.
- Always run CI builds with `flet build apk --arch arm64-v8a --python-version 3.12 --yes --no-rich-output -v` and capture a tail `::error::` annotation on failure so build failures can be diagnosed immediately.
