# Attila — Warren Project State

> **Mandatory rule for all agents:** Read this file at the start of every task, and **update it at the end of every agentic workflow** before finishing. Keep entries concise, factual, and timestamped.

- **Owner:** A (`atibau2003-prog`)
- **Workspace Boundary:** `Attila/` ONLY (do not modify files outside `Attila/` until explicit export)
- **Boss Agent Gate:** Always present a **Task Brief** (scope, folders touched, agents/skills to call, **recommended model/thinking tier per agent — Hydrogen / Neon Medium / Neon High**, checkpoint/verification plan) and wait for Attila's confirmation before dispatching agents.
- **Hard Runtime Limit:** **300 seconds (5 minutes)** max per code/test run; abort immediately on timeout and ask Attila for permission with reasoning before running longer.
- **Python Runtime:** `C:\Users\atiba\AppData\Local\Python\bin\python.exe` (Python 3.14.7; `flet 1.1.4` + `flet-desktop 1.1.4` + Pillow installed).
- **Last Updated:** 2026-12-06 07:48 (CET)
- **Overall Status:** **Tier 1 Polish + Multi-Turn Memory Fix (`Attila/final_app_llm_v2/`) built & verified locally!** Copied `Attila/final_app_llm/` untouched into `Attila/final_app_llm_v2/`, fixed the `warren_chat.py` grounded-turn history bug so follow-ups after `"Analyze me"` remember prior insights, wired real `llm_analytics` stats onto `Home` (7-Day Spend, Top Merchant, latest Sleep/Steps, Revolut tx count, live pattern highlight, zero stale PDF wording), added an animated `"Thinking…"` bubble in Chat, and trimmed Profile helper text. **16/16 offline tests PASS in `1.341s`**; `Attila/final_app_llm/` is 100% untouched.

---

## Module Status

| Module | Path | Working Version | Latest Checkpoint | Archive | Tests / Verification | Next Step |
|---|---|---|---|---|---|---|
| Shared Contracts & Fixtures | `Attila/shared/` | `v002` (Active) | N/A | N/A | 54/54 offline tests PASS (`4.515s`) | Keep synced with teammates as they merge |
| Calendar Integration (Google + Neptun) | `Attila/calendar_integration/` | `v002` (Promoted & Feature-Complete) | `checkpoint/` (`v002`, synced) | `archive/v001_2026-12-05_0013_7day-calendar-v1/` | 31/31 PASS + wired live into `user_interface/` | Optional: test live Google OAuth via `Tutorials for Attila/google_calendar_setup_tutorial.txt` |
| User Interface (Flet Mobile + Laptop) | `Attila/user_interface/` | **`v004`** (Promoted & Post-Verified) | `checkpoint/` (`v004`, 24/24 SHA-256 parity) | `archive/v001_2026-12-05_0235_desktop-flet-v1/`, `archive/v003_2026-12-05_1450_phone-v3/` | 33/33 PASS + PNG charts + Profile/Planner SQLite + Phone Layout Linter PASS | Launch `Launch_Warren.bat` to inspect working PNG charts, Profile, Schedule & Planner |
| Final Merged App + LLM v2 (Tier 1) | `Attila/final_app_llm_v2/` | **v2 Local Verified (Tier 1 + History Fix)** | N/A | N/A | 16/16 PASS (`1.341s`, 0 warnings) | Preview locally or push when ready |
| Final Merged App + LLM Chat | `Attila/final_app_llm/` | **Built on `44a1ed1` + `llm_analytics` (Pushed `LLM-data-final-a-int`)** | N/A | N/A | 14/14 PASS (`1.235s`, 0 warnings) | Preserved untouched |
| Unified Android UI Integration | `Attila/UI_integration/` | **`v0.2.0` (Sprints 1+2 Local Ready)** | N/A | N/A | 40/40 compiled + 13 PASS (1 optional skip) in `0.901s` | Preview locally, then add CI APK workflow & push `attila-ui-integration` |
| Cross-Module Tests | `Attila/tests/` | `v006` (64 tests) | N/A | N/A | 64/64 PASS (`14.348s`, <= 300s cap) | Expand as teammates' real adapters plug in |

---

## Shared Contracts & Interfaces

### Domain Models (`Attila/shared/models.py`)
- `CalendarEvent`, `FreeSlot`, `WorkDaySummary` (with rolling `stress_score`, `stress_level`, `consecutive_heavy_days`, `upcoming_exams_3d`, `phase_hint`), `StressPeriod`
- Teammate models: `SpendingEntry`, `DailyHealthMetrics`, `DealRecommendation`, `PublicEvent`

### UI Features & Plug-in Adapters (`Attila/user_interface/`)
- **Layouts:** `layout_mode="phone"` default (`412×860`, bottom `NavigationBar`, 1-col airy cards) ↔ `"laptop"` (`1240×820`, left `NavigationRail`, multi-col).
- **Logo Hook:** `get_brand_logo_path()` prefers `materials/warren-logo.png` (drop-in ready) and falls back to `materials/warren_logo_extracted.png` (`256×256` RGBA).
- **Charts (`charts.py`):** 5 pure-Python SVG builders (`build_overlay_chart_svg`, `build_stacked_subplots_svg`, `build_brand_wave_svg`, `build_spending_trend_svg`, `build_savings_trend_svg`), Light/Dark + Phone/Laptop aware.
- **Adapters (`adapters/`):** `calendar_adapter.py` (live `CalendarService`), `health_adapter.py`, `receipts_adapter.py`, `deals_adapter.py` (text/indicative price only), `events_adapter.py` (all 10 verified against real `FreeSlot`s), `coach_adapter.py` (`CoachProvider`, friendly proactive check-in + monitoring chat).
- **One-click launcher:** `Attila/user_interface/Launch_Warren.bat`

### Tutorials for Attila & Future Merge Agents
- `Attila/calendar_integration/Tutorials for Attila/google_calendar_setup_tutorial.txt`
- `Attila/user_interface/Tutorials for Attila/how_to_plug_in_ai_coach_agent.txt`
- `Attila/user_interface/Tutorials for Attila/how_to_integrate_teammate_py_files.txt`

---

## Active Blockers & Decisions
- **Workspace isolation:** All agent edits remain strictly inside `Attila/`. Finalized modules will be exported via `export-packager` only when Attila approves.
- **Git commits:** Held until Attila requests a commit/push (remember `Team-Member: A` + `docs/changes/` when pushing).

---

## Workflow Log (Most Recent First)

| Timestamp | Agent / Role | Module | Action Taken | Checkpoint / Archive | Verified? |
|---|---|---|---|---|---|
| 2026-12-06 07:48 | Orchestrator (Neon Medium) | `final_app_llm_v2` | Copied `final_app_llm/` untouched into `Attila/final_app_llm_v2/`, fixed `warren_chat.py` grounded-turn history drop bug, wired live `llm_analytics` stats onto `home_view.py` + `main.py` (removed stale PDF wording), added animated in-thread thinking bubble in `chat_view.py`, trimmed Profile copy. | Local only (`Attila/final_app_llm/` untouched) | Yes (16/16 PASS in `1.341s`) |
| 2026-12-06 07:20 | Orchestrator (Neon Medium) | `final_app_llm` | Pulled `origin/codex/android-final-integration` (`44a1ed1`) into `Attila/final_app_llm/`, added `llm_analytics/` + `warren_chat.py` `personal_context` hook + 1-line `main.py` pass-through + 3 Warren Chat UI upgrades (`Set` location picker, Security Print quick-prompt tray above composer, `Analyze me` + period chips, `My Data: ON` toggle). | Branch `attila-llm-chat-integration` (local, unpushed) | Yes (14/14 PASS in `1.235s`) |
| 2026-12-06 03:40 | Boss Agent + Android Bridge / Design Stylist / Tester | `UI_integration/app/` | Assembled unified Android Flet `1.1.4` app (`v0.2.0`) on `attila-ui-integration`: pulled `newest-mateversion` base + all 3 Android extensions (`min_sdk_version = 28`, aligned `tzdata`), built Security Print Light & Dark `theme.py`, `home_view.py`, `health_host_view.py`, `finance_host_view.py`, restyled `calendar_view.py`, `chat_view.py`, and 7-item Hamburger Drawer `main.py`. Verified `py_compile` (40 files) + 14-test suite (`0.901s`, 0 layout violations). | Branch `attila-ui-integration` (local) | Yes (`0.901s`) |
| 2026-12-06 03:05 | Boss Agent (Neon High) | `UI_integration`, `.agents/` | Sprint 0 complete on branch `attila-ui-integration`: mapped all 8 GitHub branches, pulled 43 teammate specs/contracts/design files into `Attila/UI_integration/references/`, authored master blueprint `Attila/UI_integration/PROJECT_GOALS.md` + `Attila/UI_integration/PROJECT_STATE.md`, and added 3 specialist agents (`android-bridge-integrator`, `finance-data-integrator`, `warren-design-stylist`) + 3 paired skills (`android-flet-extensions`, `finance-ledger-and-statements`, `warren-security-print-theme`) under `Attila/.agents/`. | Branch `attila-ui-integration` (local) | Yes (43/43 refs + boundary clean) |
| 2026-12-05 15:48 | Boss Agent (Neon Medium) | `user_interface` (`theme.py`) | Found & fixed the exact Flet `1.1.4` Flutter `ErrorWidget` (solid gray box) bug: `build_pill_button` passed `expand=False` instead of `expand=None`, crashing every `ft.Row(wrap=True)` in Schedule (`W1..W9`), Spending (`Spending/Planner/Deals`), and Graphs (`Overlay/Stacked/7d/30d/60d`). Normalized `expand=expand if expand else None` in `build_pill_button` & `build_card` -> `expand=False` violations dropped **16 → 0** across all 22 views! | Synced via `promote_checkpoint.py` (24 files) | Yes (0 violations) |
| 2026-12-05 15:33 | Boss Agent (Neon Medium) | `user_interface` (`charts.py`, `dashboard_view.py`, `spending_deals_view.py`, `profile_view.py`) | Fixed two Flet 1.1.4 Flutter rendering bugs: (1) wrapped `expand=True` buttons inside `ft.Row` in Planner & Profile so scrollable vertical `ft.Column`s never hit Flutter unbounded-flex blank crashes (`0` unbounded flex issues across all 22 view modes); (2) switched all PNG charts to local cached `.png` files (`write_chart_png_file`) with explicit `width`/`height` so charts render identically to `warren-logo.png`. | Synced via `promote_checkpoint.py` (24 files) | Yes |
| 2026-12-05 15:13 | Boss Agent (Neon Medium) | `user_interface` (`calendar_adapter.py`, `app.py`) | Wired live Google Calendar OAuth (`Attila/calendar_integration/credentials.json` + `token.json`) as default path in `CalendarAdapter` and auto-connect on `app.py` launch; verified live sync (`warrendemomate@gmail.com` + `Ünnepnapok – Magyarország`: 163 events, 60 days, 2 stress periods, `Fallback: False`) and **64/64** offline tests PASS (`9.222s`). | Synced in-place across `checkpoint/` & `user_interface/` | Yes (Live + 64/64 PASS) |
| 2026-12-05 15:08 | Boss Agent (Neon Medium) + `flet-ui-architect` (Neon Medium) + `integration-tester` (Hydrogen/Fast) + `cross-check-reviewer` (Hydrogen/Fast) | `user_interface`, `tests` | Workflow #6 (`v004`) complete: archived `v003`, switched Flet charts to crisp 2× HiDPI Pillow PNG bytes (Overlay, Stacked Subplots, Spending Trends, Money Saved, Brand Wave), aligned theme to webpage (`#FFFFFF` + Deep Navy pill buttons + Neon-Lime highlights), added SQLite `ProfileStore` (Guest Mode default + Sign In / Create Account + top-bar Profile icon), removed Schedule heatmap (`My Schedule ↔ Free Events`), added SQLite `PlannerStore` (Income, Fixed Bills, Savings Target, Safe-to-Spend) wired into `CoachContext`, **64/64 tests PASS (`14.348s`)**, 24/24 SHA-256 parity. | `v003` archived in `archive/v003_2026-12-05_1450_phone-v3/`; `checkpoint/` `v004` promoted via `promote_checkpoint.py` | Yes (64/64 PASS) |
| 2026-12-05 03:09 | Boss Agent (Neon Medium) + `flet-ui-architect` (Neon Medium) + `integration-tester` (Hydrogen/Fast) + `cross-check-reviewer` (Hydrogen/Fast) | `user_interface`, `tests`, `.agents/` | Workflow #5 (`v003`) complete: added `mobile-layout-audit` skill & deterministic `promote_checkpoint.py`, removed nested `views/views/` & `adapters/adapters/` bug, audited/polished all 5 Phone views (`412×860`) for crisp 1-col layout (zero vertical wrapping, zero clipped badges, compact `IconButton` send in Coach), added automated Phone Layout Tree Linter + post-promotion SHA-256 parity audit, **56/56 tests PASS (`3.861s`)**. | `checkpoint/` `v003` cleanly promoted via `promote_checkpoint.py` (100% SHA-256 parity) | Yes (56/56 PASS) |
| 2026-12-05 02:55 | Boss Agent (Neon Medium) + `data-scaffolder` (Hydrogen/Fast) + `flet-ui-architect` (Neon Medium) + `integration-tester` (Hydrogen/Fast) + `cross-check-reviewer` (Hydrogen/Fast) | `user_interface`, `tests`, `materials` | Workflow #4 (`v002`) complete: archived `v001`, generalized mock sheets (zero ELTE branding), extracted `256×256` `W` logo from `materials/warren_logo_readme.jpg`, built standing Phone-first (`412×860`) + Laptop (`1240×820`) layout toggle, Dashboard↔Graphs switch, Spending Trends & Money Saved SVG graphs, "Ask your Coach" bubble, redesigned friendly proactive Coach check-in (removed "Should I Buy This?"), 54/54 tests PASS (`4.515s`), passed 6/6 cross-check, promoted `v002` to working. | `v001` archived in `archive/v001_2026-12-05_0235_desktop-flet-v1/`; `checkpoint/` `v002` promoted to working | Yes (54/54 PASS) |
| 2026-12-05 01:55 | Boss Agent + `data-scaffolder` + `flet-ui-architect` + `integration-tester` + `cross-check-reviewer` | `user_interface`, `tests`, `GEMINI.md` | Workflow #3 (`v001`) complete: installed `flet 1.1.4`, updated Hydrogen/Neon model-tier rules, generated 4 correlated CSV sheets, wrote 2 tutorials, built 5-view Flet desktop app, 46/46 tests PASS, promoted `v001`. | `checkpoint/` `v001` promoted | Yes (46/46 PASS) |
| 2026-12-05 01:22 | Boss Agent | Workspace & `user_interface/materials/` | Upgraded Boss Agent rules with model/token-tier recommendations in Task Briefs; saved Warren brand/logo images & `BRAND_GUIDE.md`. | N/A (materials & rules) | Yes |
| 2026-12-05 00:35 | Boss Agent + `calendar-integrator` + `integration-tester` + `cross-check-reviewer` | `shared`, `calendar_integration`, `tests` | Workflow #2 (`v002`) complete: 60-day multi-phase mock dataset, RFC 5545 `.ics` exporter, `CalendarService`, rolling stress metrics, 60-day HTML preview, setup tutorial, 31 tests, promoted `v002`. | `v001` archived; `v002` promoted | Yes (31/31 PASS) |
| 2026-12-04 22:13 | Boss Agent + `calendar-integrator` + `integration-tester` + `cross-check-reviewer` | `shared`, `calendar_integration`, `tests` | Workflow #1 complete: shared contracts, 7-day mock calendar, Google/Mock providers, SQLite repo, visual preview, 19 tests, promoted `v001`. | `checkpoint/` `v001` promoted | Yes (19/19 PASS) |
