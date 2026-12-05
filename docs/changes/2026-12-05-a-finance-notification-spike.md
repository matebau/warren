# Add the Android finance notification spike

- **Team member:** A
- **Date:** 2026-12-05
- **Commit(s):** See git log for this file
- **Orchestrator:** Codex GPT-6, session effort undisclosed

## What and why

Prove that a synthetic Android notification can be turned into a provisional local observation while the Flet activity is absent. Android requires a native Kotlin listener and emitter. The local Flet bridge and staging contract expose typed observations to Python.

## Steps

| # | Step | Executed by | Model | Effort |
|---|---|---|---|---|
| 1 | Verify Android contracts and implement the typed Python bridge and diagnostics | Orchestrator | Codex GPT-6 | Session effort undisclosed |
| 2 | Implement listener authorization, parser, SQLite stage and regressions | Listener subagent | Codex GPT-6 | Session effort undisclosed |
| 3 | Implement and verify the separate synthetic emitter | Emitter subagent | Codex GPT-6 | Session effort undisclosed |
| 4 | Build and inspect APKs, record test evidence and define host boundary | Orchestrator | Codex GPT-6 | Session effort undisclosed |

## Notes for other agents

This branch starts at main and owns the isolated finance spike. Real Wallet collection requires separately verified format, local consent and its own cache. The async staging contract preserves currency and provisional status for future reconciliation. [Spike handoff](../../spikes/android_finance_notifications/README.md)
