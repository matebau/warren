# Correct elapsed Sleep features

- **Team member:** A
- **Date:** 2026-12-05
- **Commit(s):** See git log for this file
- **Orchestrator:** Codex GPT-6, session effort undisclosed

## What and why

Health Connect on the Android 15 phone omitted some carry-in Sleep from daily aggregates. A thin native reader now retrieves bounded source-scoped intervals, and Python derives calendar overlap and wake-date elapsed seconds beside the original totals. The separate SQLite table retains these feature values and provenance without persisting sessions.

## Steps

| # | Step | Executed by | Model | Effort |
|---|---|---|---|---|
| 1 | Design and test the versioned cache, scheduling and revocation path | Orchestrator | Codex GPT-6 | Session effort undisclosed |
| 2 | Implement scoped native reading and bridge verification | Connector subagent | Codex GPT-6 | Session effort undisclosed |
| 3 | Implement UTC derivation and verify against the canonical fixture | Derivation subagent | Codex GPT-6 | Session effort undisclosed |

## Notes for other agents

Use `HistoryView.sleep_features` for feature input and preserve its coverage states. The native calendar-day aggregate remains available through the existing contract. [Feature semantics](../../spikes/android_health_connect/SLEEP-FEATURES.md)
