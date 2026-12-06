# One-Tap Native Android Phone Calendar (`v0.1.6`)

- **Team member:** A (`atibau2003-prog`)
- **Date:** 2026-12-06
- **Commit(s):** see `git log -- docs/changes/2026-12-06-a-one-tap-android-calendar.md`
- **Orchestrator:** Gemini 4 Neon, effort high

## What and why
Replaces the technical iCal URL / OAuth token dialog in `receipt-reader` with a smooth **1-tap "Connect Phone Calendar"** flow on Android (`v0.1.6`, `build_number = 7`):
- **Thin native Android Flet extension (`receipt-reader/extensions/warren_device_calendar/`):** Justified under `AGENTS.md` §0 (platform-required native bridge). Uses Android's built-in `CalendarContract.Instances` + `READ_CALENDAR` runtime permission with zero external Gradle dependencies, matching the Flet `1.1.4` `FletExtension`/`FletService` pattern used in `feature/android-health-connect`.
- **Clean 1-tap UX (`receipt-reader/main.py`, `calendar_view.py`, `calendar_sync.py`):** Tapping **Connect Phone Calendar** (in Profile or Calendar) opens Android's native *"Allow Warren to access your calendar?"* dialog and immediately syncs all calendars on the phone (Google Calendar, Neptun, etc.) into local SQLite. Keeps *"Import .ics file or link"* tucked cleanly as a secondary option for desktop or standalone `.ics` files, with zero OAuth token clutter.
- **CI APK Build:** Updated `pyproject.toml` (`warren-device-calendar`, `android.permission.READ_CALENDAR = true`) and `.github/workflows/build-receipt-calendar-apk.yml` so GitHub Actions builds and uploads the `v0.1.6` ARM64 `.apk` automatically.

## Steps
| # | Step | Executed by | Model | Effort |
|---|------|-------------|-------|--------|
| 1 | Inspected verified Flet `1.1.4` extension boilerplate in `origin/feature/android-health-connect` | Orchestrator | Gemini 4 Neon | high |
| 2 | Implemented `warren-device-calendar` Kotlin/Dart/Python Flet extension (`CalendarContract.Instances` + `READ_CALENDAR`) | Orchestrator | Gemini 4 Neon | high |
| 3 | Simplified `main.py`, `calendar_view.py`, and `calendar_sync.py` to 1-tap Phone Calendar connect + secondary `.ics` import | Orchestrator | Gemini 4 Neon | high |
| 4 | Added offline unit & layout tests (`test_calendar.py`), updated `pyproject.toml` + GitHub Actions workflow, and pushed to `receipt-calendar-integration` | Orchestrator | Gemini 4 Neon | high |

## Notes for other agents
- Native Android bridge is isolated under `receipt-reader/extensions/warren_device_calendar/` and registered via `[tool.flet.dev_packages]` in `receipt-reader/pyproject.toml`.
- `parse_device_calendar_payload()` in `receipt-reader/calendar_sync.py` converts native `CalendarContract.Instances` millisecond timestamps (handling UTC all-day boundaries properly) into the same `CalendarEvent` SQLite store (`calendar.sqlite3`).
- `DeviceCalendar` imports lazily in `main.py` so desktop development never breaks even when the Android extension isn't installed.
