# Fix Android Calendar Plugin `minSdk` for APK Build

- **Team member:** A (`atibau2003-prog`)
- **Date:** 2026-12-06
- **Commit(s):** see `git log -- docs/changes/2026-12-06-a-fix-android-calendar-minsdk.md`
- **Orchestrator:** Gemini 4 Neon, effort high

## What and why
Fixed the Android APK build failure on `receipt-calendar-integration` introduced with `warren_device_calendar`:
- Lowered `defaultConfig { minSdk = 21 }` (from `26`) in `receipt-reader/extensions/warren_device_calendar/src/flutter/warren_device_calendar/android/build.gradle.kts` so Gradle's manifest merger matches `receipt-reader`'s default Android `minSdkVersion` (`CalendarContract` supports API 14+ and `androidx.core:core:1.13.1` supports API 21+).
- Cleaned up `.github/workflows/build-receipt-calendar-apk.yml` to let `flet build apk` resolve `[tool.flet.dev_packages]` directly (matching `feature/android-health-connect`) and added verbose build output with tail-error annotation if a build ever fails.

## Steps
| # | Step | Executed by | Model | Effort |
|---|------|-------------|-------|--------|
| 1 | Pulled M's `36ae2e0` chat update on `receipt-calendar-integration` and compared `warren_device_calendar` against `feature/android-health-connect` | Orchestrator | Gemini 4 Neon | high |
| 2 | Lowered plugin `minSdk` from `26` to `21`, simplified CI extension packaging with `-v` diagnostics, verified all unit tests, and pushed | Orchestrator | Gemini 4 Neon | high |

## Notes for other agents
- Keep `minSdk = 21` in `warren_device_calendar`'s `build.gradle.kts` unless `receipt-reader/pyproject.toml` explicitly raises `[tool.flet.android] min_sdk_version`.
