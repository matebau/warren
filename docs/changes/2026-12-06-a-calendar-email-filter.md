# Single-Email Phone Calendar Filter Option (`last-calendar`)

- **Team member:** A (`atibau2003-prog`)
- **Date:** 2026-12-06
- **Commit(s):** see `git log -- docs/changes/2026-12-06-a-calendar-email-filter.md`
- **Orchestrator:** Gemini 4 Neon, effort medium

## What and why
Added an optional single-email filter to Warren's 1-tap Android phone calendar sync while keeping the existing all-calendars button intact:
- **Android Native Bridge (`WarrenDeviceCalendarPlugin.kt`, `warren_device_calendar/__init__.py`):** `readEvents` now accepts an optional `account_email` parameter and includes `CalendarContract.Instances.ACCOUNT_NAME` (`account_name`) on events. When `account_email` is provided, both the calendar list and event instances are filtered case-insensitively to match `ACCOUNT_NAME` or `CALENDAR_DISPLAY_NAME`. When omitted, all visible phone calendars are pulled as before.
- **Python Sync & View (`calendar_sync.py`, `calendar_view.py`):** `parse_device_calendar_payload()` also enforces optional `account_email` filtering; `CalendarConfig.mode_label` and the Calendar screen subtitle display `Phone calendar (<email>)` when scoped to a single account.
- **Profile UI (`main.py`):** Kept the existing **Connect Phone Calendar / Sync All Phone Calendars** primary button and added an **Email address (optional)** field + **Sync Only This Email** button directly underneath in Profile → Calendar. Persists the selected email in storage so subsequent Calendar refreshes stay scoped to that account until switched back to all calendars or disconnected.

## Steps
| # | Step | Executed by | Model | Effort |
|---|------|-------------|-------|--------|
| 1 | Branched `last-calendar` from `origin/main` (`90ebff1`) | Orchestrator | Gemini 4 Neon | medium |
| 2 | Added `account_email` filtering to Kotlin `WarrenDeviceCalendarPlugin.kt`, Python `DeviceCalendar`, `calendar_sync.py`, and `calendar_view.py` | Orchestrator | Gemini 4 Neon | medium |
| 3 | Added email input + "Sync Only This Email" button in Profile → Calendar (`main.py`) alongside the existing all-calendars button | Orchestrator | Gemini 4 Neon | medium |
| 4 | Added unit tests in `test_calendar.py`, verified `py_compile` + 15-test offline suite (`1.07s`), and pushed `last-calendar` | Orchestrator | Gemini 4 Neon | medium |

## Notes for other agents
- Passing `account_email=None` or `""` to `DeviceCalendar.read_events()` preserves the exact previous aggregated all-calendars behavior.
- The active email filter is persisted under existing storage key `calendar_email` alongside `calendar_use_device="1"`.
