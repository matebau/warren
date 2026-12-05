---
description: Detailed engineering, Boss Agent dispatch, 300s runtime limit, checkpoint/archive, cross-check, and UI integration rules for Attila's Warren workspace.
---

# Warren — Attila's Engineering Rules

## 1. Strict Folder Isolation
- All code, tests, docs, checkpoints, and archives live inside `Attila/`.
- Never edit root project files or teammates' folders until Attila explicitly triggers an export phase via `export-packager`.
- Export readiness: keep imports clean within `Attila/shared/`, `Attila/calendar_integration/`, and `Attila/user_interface/` so moving finalized packages to the repo root later requires minimal path changes.

## 2. Boss Agent Dispatch Protocol & Token-Budget Model Tiers
1. Receive task from Attila → read `Attila/PROJECT_STATE.md`.
2. Produce a **Task Brief** (summary, files/folders in scope, which specialist agents & skills will run, **recommended model tier per agent** based on task difficulty, and verification plan):
   - **Light / Fast (Hydrogen):** Mechanical tasks, boilerplate, simple mock CSV/JSON sheets, tutorials, standard test execution & checklist audits.
   - **Standard (Neon Medium):** Normal feature coding, Flet UI components, parsers, adapters, Boss Agent planning.
   - **Heavy (Neon High):** Hard architecture, complex finance/correlation math, or tricky debugging only.
3. Wait for Attila's confirmation before spawning or executing specialist agents.
4. After agents complete and cross-checks pass, update `Attila/PROJECT_STATE.md` and report concise results.

## 3. Hard Runtime & Resource Limits
- **Max execution time:** **300 seconds (5 minutes)** per code/test run.
- If a run hits 300s, kill/abort it immediately and ask Attila for explicit permission to run longer, explaining:
  1. What was running and where it spent time.
  2. Why exceeding 300s is actually necessary.
  3. Whether a smaller/faster test slice can be run instead.
- All network/API calls must have explicit timeouts (e.g. 10–30s), bounded retries, and offline mock fallbacks.
- All temporary test servers or background processes must be terminated before the workflow ends.

## 4. Checkpoint, Archive & Promotion Lifecycle
For both `Attila/calendar_integration/` and `Attila/user_interface/`:
1. **Before editing:** Check `Attila/PROJECT_STATE.md` and current `checkpoint/`.
2. **Archive old checkpoint:** Move any existing `checkpoint/` contents (excluding `README.md`) into `archive/vNNN_YYYY-MM-DD_HHMM_<short-slug>/`.
3. **Stage in `checkpoint/`:** Write/update the new candidate version in `checkpoint/`.
4. **Cross-check & verify:** Run `integration-tester` / `cross-check-reviewer` (within the 300s limit) against `Attila/shared/` contracts and `Attila/tests/`.
5. **Promote to main folder:** Archive any superseded working version if needed, promote verified files to the main module folder, and update `Attila/PROJECT_STATE.md`.

## 5. Architecture & Shared Contracts
- Keep storage (`SQLite` repository), services (Google Calendar, Neptun `.ics` parser), and UI (`Flet` views) cleanly separated.
- Place shared dataclasses and `Protocol` interfaces in `Attila/shared/`:
  - `CalendarProvider` (Google Calendar + Neptun unified events, work/class hours, free slots)
  - `ReceiptProvider` (spending entries, merchant, items, totals)
  - `HealthProvider` (daily steps, workouts for the last 7+ days)
  - `DealsProvider` (Árfigyelő / store promos matched to shopping lists)
  - `EventsProvider` (public local events matched to free calendar slots)
- Always provide deterministic mock implementations + a `DEMO_MODE` toggle so live demos never fail offline.

## 6. Security & Privacy
- Never commit `credentials.json`, `token.json`, `.env`, real Neptun `.ics` exports, or personal SQLite databases.
- Use synthetic/anonymized fixtures for tests and demos.
