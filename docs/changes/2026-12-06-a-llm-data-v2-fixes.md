# Fix Full-History LLM Financial Access & Continuous Payment Notification Tracking (`LLM-data-final-a-int-v2`)

- **Team member:** A (`atibau2003-prog`)
- **Date:** 2026-12-06
- **Commit(s):** see `git log -- docs/changes/2026-12-06-a-llm-data-v2-fixes.md`
- **Orchestrator:** Gemini 4 Neon, effort medium

## What and why
Fixed three root causes preventing Warren Chat from seeing imported financial data on Android, and removed the 15-minute expiration cap on payment notification tracking in `Attila/final_app_llm_v2/`:
1. **Continuous Payment Notification Tracking (`CaptureRuntime.kt`, `finance_tracking.py`, `test_finance_tracking.py`):** Changed `PilotWindow.expiresElapsed` in `startPilot` to `Long.MAX_VALUE` so once turned on in the app, tracking stays active until explicitly turned off (or revoked in OS settings), and updated UI disclosure/status copy accordingly.
2. **All-Files Finance Reader & Safe SQLite Open (`llm_analytics/readers.py`):** Fixed read-only SQLite URI opening (`path.resolve().as_uri() + "?mode=ro"` with fallback to `sqlite3.connect(str(path))`), scanned all `finance-statements/*.sqlite3` files so an empty personal DB no longer shadows a populated synthetic/demo DB, and added legacy `statements/*.json` fallback.
3. **Full-History LLM Access & Smart Date Anchoring (`llm_analytics/analytics_engine.py`, `llm_analytics/llm_context.py`):** Removed the hard 30-day cutoff hiding older or future-dated statements — always includes all-time imported totals, full date range, monthly breakdown, and top all-time merchants, and automatically anchors the rolling 7d/30d/recent-days window to the latest imported transaction date when `[today - 30d, today]` has no transactions. Expanded targeted merchant/item lookup to search full history (up to 20 rows).

## Steps
| # | Step | Executed by | Model | Effort |
|---|------|-------------|-------|--------|
| 1 | Removed 15-minute notification timeout in `CaptureRuntime.kt` and updated `finance_tracking.py` + `test_finance_tracking.py` | Orchestrator | Gemini 4 Neon | medium |
| 2 | Fixed `readers.py` (multi-DB + legacy JSON + safe SQLite open), `analytics_engine.py`, and `llm_context.py` for full-history access & smart date anchoring | Orchestrator | Gemini 4 Neon | medium |
| 3 | Added regression tests in `test_llm_chat_integration.py`, verified `py_compile` + 18/18 tests (`1.17s`), and pushed to `LLM-data-final-a-int-v2` | Orchestrator | Gemini 4 Neon | medium |

## Notes for other agents
- `Attila/final_app_llm/` remains completely untouched; all fixes are in `Attila/final_app_llm_v2/` on `LLM-data-final-a-int-v2`.
