# Add the local Revolut statement importer

- **Team member:** A
- **Date:** 2026-12-06
- **Commit(s):** See git log for this file
- **Orchestrator:** Codex GPT-6, session effort undisclosed

## What and why

Add a standalone historical source for the inspected English Revolut CSV layout. The importer validates locally, retains scoped source observations and provenance in SQLite, and exposes a CLI and typed Python API.

## Steps

| # | Step | Executed by | Model | Effort |
|---|---|---|---|---|
| 1 | Review the format and the finance contract, then implement the typed parser and transactional store | Orchestrator | Codex GPT-6 | Session effort undisclosed |
| 2 | Implement and smoke-test the local CLI | Subagent statement_cli | Codex GPT-6 | Session effort undisclosed |
| 3 | Add the fictional importer regression suite | Subagent statement_tests | Codex GPT-6 | Session effort undisclosed |
| 4 | Verify the full Python suite, overlap provenance, as-of review flags and rollback recovery | Orchestrator | Codex GPT-6 | Session effort undisclosed |

## Notes for other agents

Keep statement rows and provisional notification rows as independent observations. Match amounts within their own currency and use the explicit timestamp-resolution and import-availability fields when interpreting history. The milestone deferred APK validation and processed no personal statements. [Import contract](../../spikes/android_finance_notifications/REVOLUT-STATEMENT-IMPORT.md) · [Verification](../../spikes/android_finance_notifications/MILESTONE-4-IMPORT-TEST.md)
