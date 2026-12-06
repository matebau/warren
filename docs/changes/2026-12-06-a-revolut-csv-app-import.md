# Import Revolut CSV in the unified app

- **Team member:** A
- **Date:** 2026-12-06
- **Commit(s):** See git log for this file
- **Orchestrator:** Codex GPT-6, session effort undisclosed

## What and why

The unified Import screen opened a PDF picker, returned canned sample transactions, and offered to send sample text to Gemini. The new flow reads the selected English Revolut personal-account CSV locally, asks for the export's timezone, and saves validated observations through the finance extension's existing SQLite importer.

## Steps

| # | Step | Executed by | Model | Effort |
|---|---|---|---|---|
| 1 | Trace the main-branch import and replace it with a confirmed local CSV flow | Orchestrator | Codex GPT-6 | Session effort undisclosed |
| 2 | Add paginated saved statement history and a Finance Ledger entry point | Subagent main_saved | Codex GPT-6 | Session effort undisclosed |
| 3 | Prepare and build the unified ARM64 app | Subagent main_build | Codex GPT-6 | Session effort undisclosed |
| 4 | Verify exact amounts, replay, invalid files, and the empty demo scope | Orchestrator | Codex GPT-6 | Session effort undisclosed |

## Notes for other agents

Choose **Import Revolut statement (CSV)** in Import & Receipts. Enter the export's IANA timezone, choose a local CSV, and review the preview before saving. Use **Saved Revolut statements** from Import or Finance Ledger to read local data. The personal Revolut account uses `finance-statements/revolut-statement-personal-v1.sqlite3` under the app storage root. Import exports from the same account into this scope. The importer keeps original account currency, signed amounts, fees, state, and provenance. The synthetic demo and earlier JSON statement history remain separate.

Tests used fictional data. The app flow read all 225 rows of the known fictional export, including 214 completed purchases totaling 529,070 HUF. Replay added zero rows.

The clean desktop test run passed 18 of 19 tests. The remaining Profile receipt-routing test expects a container layout that already fails on baseline main `90ebff1`. All five new CSV regressions and the full application boot/navigation test passed.
