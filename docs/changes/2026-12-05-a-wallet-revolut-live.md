# Add the scoped Wallet and Revolut notification pilot

- **Team member:** A
- **Date:** 2026-12-05
- **Commit(s):** See git log for this file
- **Orchestrator:** Codex GPT-6, session effort undisclosed

## What and why

Extend the Android finance spike with exact Wallet and Revolut source gates, independent opt-in, a bounded window, and separate private storage. Native Android remains responsible for taking and staging notifications while the Python UI is absent. Unverified formats produce safe diagnostics and no observations.

## Steps

| # | Step | Executed by | Model | Effort |
|---|---|---|---|---|
| 1 | Verify official package identities and Android notification boundaries | Orchestrator | Codex GPT-6 | Session effort undisclosed |
| 2 | Extend native capture and test the scoped Python/Flet contract | Orchestrator | Codex GPT-6 | Session effort undisclosed |
| 3 | Run synthetic and candidate-format tests and record the APK verification | Orchestrator | Codex GPT-6 | Session effort undisclosed |

## Notes for other agents

The F1 synthetic methods and database remain compatible. The real routes return source-scoped provisional rows only when a source and verified format are authorized. Do not treat either notification source as authoritative for a ledger. [Milestone 2 result](../../spikes/android_finance_notifications/MILESTONE-2-TEST.md)
