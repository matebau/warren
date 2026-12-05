# Attila's Calendar Integration (Google + Neptun) and Flet Mobile/Laptop UI

- **Team member:** A (`atibau2003-prog`)
- **Date:** 2026-12-05
- **Commit(s):** see `git log -- docs/changes/2026-12-05-a-attila-calendar-and-flet-ui.md`
- **Orchestrator:** Gemini 4 Neon, effort medium (with brief high-effort phase for Workflow #1/#2)

## What and why
Adds Attila's isolated workspace under `Attila/` containing:
1. **`Attila/shared/`**: Shared domain dataclasses (`CalendarEvent`, `FreeSlot`, `WorkDaySummary`, `StressPeriod`, `SpendingEntry`, `DailyHealthMetrics`, `DealRecommendation`, `PublicEvent`) and `@runtime_checkable` provider `Protocol` interfaces for teammates' modules.
2. **`Attila/calendar_integration/` (`v002`, with `v001` archived in `archive/`)**: Google Calendar API v3 read-only multi-calendar sync (supporting Neptun-in-Google) + 60-day mock dataset (`mock_data/`), RFC 5545 `.ics` exporter, rolling multi-day stress-period detection, SQLite repository (`calendar_events`), `CalendarService` facade, and `Tutorials for Attila/google_calendar_setup_tutorial.txt`.
3. **`Attila/user_interface/` (`v004`, with `v001` & `v003` archived in `archive/`)**: Cross-platform Flet 1.1.4 app (standing Phone default `412×860` + Laptop `1240×820` toggle, Light/Dark webpage-aligned theme, official `warren-logo.png`, 2× HiDPI Pillow PNG charts, Guest/Account SQLite `ProfileStore`, SQLite `PlannerStore` wired into `CoachContext`, heatmap-free `My Schedule ↔ Free Events`, Spending/Planner/Árfigyelő Deals, friendly proactive Coach, 4 correlated 60-day CSV mock sheets, and integration tutorials).
4. **`Attila/tests/`**: 64 offline unit, contract, PNG chart, SQLite store, and Phone Layout Tree Linter tests (`unittest`, all passing).
5. **`AGENTS.md`**: Added Attila's GitHub handle (`atibau2003-prog`) in the team table.

## Steps
| # | Step | Executed by | Model | Effort |
|---|------|-------------|-------|--------|
| 1 | Added GitHub handle to `AGENTS.md` and set up `Attila/` workspace rules, agents, skills, and `PROJECT_STATE.md` | Orchestrator | Gemini 4 Neon | medium |
| 2 | Built `Attila/shared/` and `Attila/calendar_integration/` (`v001` 7-day + `v002` 60-day stress periods, `.ics` exporter, setup tutorial, 31 tests) | Subagents (`calendar-integrator`, `integration-tester`, `cross-check-reviewer`) | Gemini 4 Neon | high |
| 3 | Built `Attila/user_interface/` (`v001`–`v004`: mock CSV sheets, integration tutorials, Flet 1.1.4 Phone/Laptop UI, HiDPI PNG charts, SQLite Profile & Financial Planner, live Google Calendar wiring, 33 UI tests) | Subagents (`data-scaffolder`, `flet-ui-architect`, `integration-tester`, `cross-check-reviewer`) | Gemini 4 Neon / Hydrogen (fast) | medium / fast |
| 4 | Verified 64/64 offline tests, secret hygiene, and pushed to `main` | Orchestrator | Gemini 4 Neon | medium |

## Notes for other agents
- All of Attila's code lives under `Attila/` (`Attila/shared/`, `Attila/calendar_integration/`, `Attila/user_interface/`, `Attila/tests/`). Older iterations are kept under `archive/` inside each module; the latest working version is at the top level of each module.
- Teammates' modules (Receipt OCR, Health Connect, Árfigyelő JSON fetcher, Public Events, live AI Coach) plug into `Attila/user_interface/adapters/` without modifying Flet views — see:
  - `Attila/user_interface/Tutorials for Attila/how_to_integrate_teammate_py_files.txt`
  - `Attila/user_interface/Tutorials for Attila/how_to_plug_in_ai_coach_agent.txt`
- Local secrets and runtime DBs (`credentials.json`, `token.json`, `*.db`, `*.ics`, `ics_exports/`) are gitignored and excluded from this commit.
