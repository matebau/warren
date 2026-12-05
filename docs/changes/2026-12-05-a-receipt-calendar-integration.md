# Receipt Reader + Minimalistic Google Calendar Integration

- **Team member:** A (`atibau2003-prog`)
- **Date:** 2026-12-05
- **Commit(s):** see `git log -- docs/changes/2026-12-05-a-receipt-calendar-integration.md`
- **Orchestrator:** Gemini 4 Neon, effort high

## What and why
Integrates a minimalistic, Android-friendly Google/iCal Calendar module into `receipt-reader` (branched from `mate-receipt-reader` onto `receipt-calendar-integration`):
- **Profile menu (`receipt-reader/main.py`):** Adds a **Google Calendar** setup dialog right under *Gemini API key* where users set their email address + Google Calendar Secret iCal URL (or Neptun `.ics` link), upload an `.ics` file directly, or provide an optional Google OAuth access token. Settings persist securely via `flet-secure-storage` and events cache locally in SQLite (`FLET_APP_STORAGE_DATA` on Android).
- **Calendar menu (`receipt-reader/calendar_view.py`):** Adds a dedicated **Calendar** destination in the `NavigationDrawer` with a clean, single-column phone-friendly schedule grouped by day, `7 days` / `30 days` / `All` filters, quick sync button, and best daily free window highlight.
- **APK-safe sync (`receipt-reader/calendar_sync.py`):** Pure Python stdlib + `httpx` (already bundled with `flet==1.1.4`) — zero heavy desktop Google SDK dependencies.
- **Packaging (`receipt-reader/pyproject.toml` + `.github/workflows/build-receipt-calendar-apk.yml`):** Bumps version to `0.1.5` (`build_number = 6`), adds `android.permission.INTERNET`, `httpx`, and `tzdata`, and adds a GitHub Actions workflow to build and upload the ARM64 Android `.apk` artifact automatically on push.

## Steps
| # | Step | Executed by | Model | Effort |
|---|---|---|---|---|
| 1 | Inspected `origin/mate-receipt-reader` (`v0.1.4`, `main.py`, `chat_view.py`, `pyproject.toml`, `build_apk.ps1`) and checked local Android build tools | Orchestrator | Gemini 4 Neon | high |
| 2 | Created branch `receipt-calendar-integration` from `origin/mate-receipt-reader`, wrote `calendar_sync.py`, `calendar_view.py`, `test_calendar.py`, updated `main.py` & `pyproject.toml`, added GitHub Actions APK workflow | Orchestrator | Gemini 4 Neon | high |
| 3 | Ran offline unit & Flet layout tests (`test_calendar.py`) and pushed `receipt-calendar-integration` to `origin` | Orchestrator | Gemini 4 Neon | high |

## Notes for other agents
- On this Windows machine, Java/JDK, Android SDK, and `flet-cli` are not installed locally, so the ARM64 APK is built via `.github/workflows/build-receipt-calendar-apk.yml` on GitHub Actions (downloadable from the Actions tab) or locally via `.\receipt-reader\build_apk.ps1` on any machine with Android SDK + `.venv`.
- `receipt-reader/calendar_sync.py` stores synced events in `calendar.sqlite3` (sibling to `receipts/`, `statements/`, `chats/` inside `FLET_APP_STORAGE_DATA` on Android), making it easy for `warren_chat.py` to read calendar context later.
