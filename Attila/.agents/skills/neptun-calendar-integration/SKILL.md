---
name: neptun-calendar-integration
description: >-
  Use this skill when implementing, parsing, or testing Hungarian Neptun
  Calendar (.ics / iCalendar) imports, recurring university classes/exams,
  and merging them with Google Calendar events in Attila/calendar_integration/.
---

# Neptun Calendar Integration Runbook

Follow this procedure when building or updating Neptun `.ics` support for Warren.

## Prerequisites
- Python 3.10+
- Preferred packages: `icalendar` + `recurring-ical-events` (or `dateutil.rrule`), plus Python stdlib `zoneinfo`.
- Default timezone: `Europe/Budapest`.

## Steps

1. **Support Both Input Modes**
   - Local `.ics` file path (exported from Neptun).
   - Optional read-only `.ics` subscription URL fetched with an explicit timeout (15s) and graceful offline error handling.

2. **Parse & Expand Events Safely**
   - Decode UTF-8 cleanly to preserve Hungarian accents (`á, é, í, ó, ö, ő, ú, ü, ű`).
   - Expand recurring `RRULE` lectures/seminars over the requested date window (default: past 7 days + next 7 days), respecting `EXDATE` exclusions and `Europe/Budapest` DST transitions.
   - Normalize all-day events vs. timed events consistently with Google Calendar.

3. **Normalize to Shared `CalendarEvent`**
   - Map `UID` → `id` (prefixed with `neptun:` to avoid collisions with Google Calendar IDs).
   - Set `source = "neptun"`.
   - Classify category (e.g. `class`, `exam`, `university`) using summary/description keywords (e.g. `vizsga`, `előadás`, `gyakorlat`, `ZH`).
   - Extract `LOCATION` (building/room) when present.

4. **Merge With Google Calendar**
   - Deduplicate identical events if a user already subscribed to Neptun inside Google Calendar (match on overlapping start/end + normalized title).
   - Feed the merged event list into the shared `FreeSlot` and `WorkDaySummary` calculator so university classes count as busy time just like work hours.

## Validation
- Add synthetic `.ics` test fixtures (including Hungarian characters, `RRULE`, `EXDATE`, and an exam) in `Attila/tests/`.
- Run `pytest` within the 300s runtime limit and verify zero personal `.ics` files are committed.
