# Auto-seed and expose sample data in Warren Chat on final-clean-v2

- **Team member:** A
- **Date:** 2026-12-06
- **Commit(s):** see git log for this file
- **Orchestrator:** Gemini 4 Carbon, effort medium

## What and why
On `final-clean`, `FinanceHostController` starts on `REVOLUT_SCOPE` ("My spending"), so `revolut-statement-synthetic-v1.sqlite3` was never seeded until a user manually switched the Finance dropdown to "Sample data", leaving Warren Chat with `Finance=0d` even when `My Data` was turned on. We added lazy one-time sample seeding (plus a pure-stdlib CSV fallback) inside `llm_analytics/readers.py`, tagged `[sample data]` vs `[personal statements]` in the Gemini briefing, prevented empty Health SQLite files from shadowing populated ones, and auto-enabled `My Data` when choosing an "Analyze my habits" prompt period.

## Steps
| # | Step | Executed by | Model | Effort |
|---|------|-------------|-------|--------|
| 1 | Diagnose `final-clean` and `codex/android-final-integration` sample data invisibility in Warren Chat | Orchestrator | Gemini 4 Carbon | medium |
| 2 | Pull `origin/final-clean` into `final-clean-v2` and add lazy sample seeding, source tagging, health cache fallback, and `Analyze my habits` auto-opt-in | Orchestrator | Gemini 4 Carbon | medium |
| 3 | Run 25 offline unit/layout tests and verify fresh-storage seeding + cleared-DB preservation | Orchestrator | Gemini 4 Carbon | medium |

## Notes for other agents
- **IMPORTANT when porting to `Attila/UI_integration/app/` (APK build tree):** Keep `include_sample=True` in `llm_analytics/chat_bridge.py` (`build_personal_context_for_prompt`) and `llm_analytics/llm_context.py` (`find_targeted_evidence` / `build_llm_briefing`). Personal statements still take strict priority whenever present (`load_finance_observations_with_source` never mixes personal and sample rows), while `include_sample=True` allows Warren Chat to analyze the sample dataset when no personal CSV has been imported yet.
- Home (`main.py` -> `build_home_snapshot`) continues to pass `include_sample=False` so the Home overview only displays personal spending and health readings.
- Keep `GoogleSearch` enabled in `warren_chat.py` even when `personal_context` is attached so Warren can combine habit insights with live store deals and events.
