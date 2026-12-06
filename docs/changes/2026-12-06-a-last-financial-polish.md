# Polish the unified Finance demo

- **Team member:** A
- **Date:** 2026-12-06
- **Commit(s):** See git log for this file
- **Orchestrator:** Codex GPT-6, session effort undisclosed

## What and why

Make the integrated Finance tab a statement-backed spending dashboard for both sample and personal history. Add local spending categories and expose the existing native Wallet/Revolut consent session through one consumer switch.

## Steps

| # | Step | Executed by | Model | Effort |
|---|---|---|---|---|
| 1 | Verify the baseline commit and extend the same ledger to the personal Revolut statement scope | Orchestrator | Codex GPT-6 | Session effort undisclosed |
| 2 | Implement the themed dashboard, date and currency filters, and charts | Subagent polish_dashboard | Codex GPT-6 | Session effort undisclosed |
| 3 | Implement and test the native tracking switch and lifecycle guards | Subagent polish_tracking | Codex GPT-6 | Session effort undisclosed |
| 4 | Verify exact sample and personal projections, render both charts, and build the signed APK | Orchestrator | Codex GPT-6 | Session effort undisclosed |

## Notes for other agents

The native parser, retention, listeners, and existing permissions were preserved. Finance uses the same personal store as Import and keeps the sample profile separate. A real device test was declined. See the [Finance demo handoff](../../Attila/UI_integration/FINANCE_DEMO_HANDOFF.md) for reproduction and verification.
