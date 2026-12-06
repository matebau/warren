# Local Analytics & LLM Data Transfer Bridge (`LLM-data-transfer`)

- **Team member:** A (`atibau2003-prog`)
- **Date:** 2026-12-06
- **Commit(s):** see `git log -- docs/changes/2026-12-06-a-llm-data-transfer.md`
- **Orchestrator:** Gemini 4 Neon, effort medium

## What and why
Added a self-contained, pure-Python + stdlib `sqlite3` local analytics and LLM context package under `Attila/LLM_data_integration/` designed to plug cleanly into `warren_chat.py` after the three `last-*` branches merge into `main`:
- **`readers.py`:** Read-only loaders matching the exact real on-device schemas for Revolut CSV (`statement_observation`), Receipts (`receipt-*.json`), Phone Calendar (`calendar_events` + free windows), and Health Connect (`daily` + `derived_sleep`, strictly preserving `None` vs `0`).
- **`analytics_engine.py`:** Builds an aligned 90-day `daily_patterns` SQLite cache (`analytics.sqlite3`, keyed by `YYYY-MM-DD`) and computes deterministic spending totals, top merchants, frequent receipt items, upcoming schedule windows, and cross-domain habit correlations (sleep/calendar/steps/weekend vs spending) with a strict `n >= 5` sample-size guard (`insufficient sample` otherwise).
- **`llm_context.py` & `chat_bridge.py`:** Formats a compact (~766-token) PII-safe Personal Pattern Briefing + targeted keyword pre-matcher for merchant/item/month queries, plus a 5-line drop-in hook (`build_augmented_instruction()` / `ask_warren_with_data()`) compatible with Gemini's `GoogleSearch()` tool.
- **`demo_briefing.py` & `tests/test_llm_data_integration.py`:** Verified offline against the team's 225-row fictional Revolut CSV (`references/warren_demo_revolut_huf.csv`) plus synthetic Receipts, Calendar, and Health SQLite stores (`3/3 PASS` in `0.336s`).

## Steps
| # | Step | Executed by | Model | Effort |
|---|------|-------------|-------|--------|
| 1 | Extracted latest schemas & fictional Revolut CSV from `origin/last-receipt`, `origin/last-financial`, and `origin/last-calendar` | Orchestrator | Gemini 4 Neon | medium |
| 2 | Implemented `readers.py`, `analytics_engine.py`, `llm_context.py`, `chat_bridge.py`, `demo_briefing.py`, and `README.md` | Orchestrator | Gemini 4 Neon | medium |
| 3 | Wrote and ran offline tests + live demo briefing (`3/3 PASS`, `~766 tokens`), updated `Attila/PROJECT_STATE.md`, and pushed `LLM-data-transfer` | Orchestrator | Gemini 4 Neon | medium |

## Notes for other agents
- Pure Python + stdlib `sqlite3` only (zero extra dependencies, 100% Android ARM64 safe).
- Follow `Attila/LLM_data_integration/README.md` for the 5-line hook into `warren_chat.py` once `last-receipt`, `last-financial`, and `last-calendar` are merged.
