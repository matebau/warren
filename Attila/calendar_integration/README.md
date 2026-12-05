# Calendar Integration (Google Calendar + Neptun)

This folder holds the **current working, verified** Python code for Warren's calendar integration:
- **Google Calendar** (API v3 OAuth + read-only event sync)
- **Neptun Calendar** (`.ics` / iCalendar file or subscription URL parser for university classes & exams)
- Unified schedule normalization (`CalendarEvent`, `FreeSlot`, `WorkDaySummary`) and SQLite persistence.

## Subfolders
- `checkpoint/` — Latest candidate/in-progress version saved by agents before promotion.
- `archive/` — Previous checkpoints/versions (`vNNN_YYYY-MM-DD_HHMM_<slug>/`) kept for full history and easy rollback.

See [../PROJECT_STATE.md](../PROJECT_STATE.md) for current status and active contracts.
