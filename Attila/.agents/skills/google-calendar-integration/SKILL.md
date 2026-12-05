---
name: google-calendar-integration
description: >-
  Use this skill when implementing, configuring, or debugging Warren's Google
  Calendar integration in Python (OAuth setup, fetching events, detecting work
  schedules and free time slots, and caching them in SQLite).
---

# Google Calendar Integration Runbook

Follow this procedure when building or updating Warren's Google Calendar module.

## Prerequisites
- Python 3.10+
- Packages: `google-api-python-client`, `google-auth-httplib2`, `google-auth-oauthlib`, `pydantic` (optional for validation).
- Read-only scope: `https://www.googleapis.com/auth/calendar.readonly`.

## Steps

1. **Define Data Models**
   Create clean dataclasses / Pydantic models:
   - `CalendarEvent(id, title, start, end, is_all_day, location, category)`
   - `FreeSlot(start, end, duration_minutes)`
   - `WorkDaySummary(date, work_hours, is_long_workday, busy_minutes, free_slots)`

2. **Implement OAuth + Client Wrapper**
   - Load `credentials.json` from a configurable path (never committed to git).
   - Cache refreshed user tokens in a local gitignored `token.json`.
   - Use `InstalledAppFlow.from_client_secrets_file(...)` for desktop/local runs.
   - Fetch events using `events().list(calendarId="primary", timeMin=..., timeMax=..., singleEvents=True, orderBy="startTime")`.

3. **Compute Work Schedule & Free Slots**
   - Normalize all timestamps to local timezone (`zoneinfo.ZoneInfo("Europe/Budapest")` by default).
   - Merge overlapping busy intervals before inverting them into `FreeSlot` windows within waking hours (e.g. 08:00–22:00).
   - Flag `is_long_workday = True` when work-tagged or daytime busy hours exceed a configurable threshold (e.g. > 9 hours).

4. **Persist to SQLite**
   - Store synced events in a `calendar_events` table behind a small repository class (`CalendarRepository`).
   - Support idempotent upserts by Google event `id`.

5. **Provide Offline Mock Mode**
   - Implement `MockCalendarService` with the exact same interface returning 7 days of realistic work + free slots so UI development and demos never block on OAuth.

## Validation
- Run `pytest` on free-slot calculation (edge cases: overlapping events, all-day events, empty days, timezone offsets).
- Verify `.gitignore` excludes `credentials.json` and `token.json`.
