# Add the Health Data screen

- **Team member:** A
- **Date:** 2026-12-05
- **Commit(s):** See git log for this file
- **Orchestrator:** Codex GPT-6, session effort undisclosed

## What and why

Add a reusable Flet screen for authorization, local cache consent, data coverage and daily synthetic metrics. It projects the same authorized cache as the connector and uses elapsed wake-date duration for Sleep. The component can be mounted as a menu item by the host.

## Steps

| # | Step | Executed by | Model | Effort |
|---|---|---|---|---|
| 1 | Implement the Flet view, lifecycle and isolated harness menu | Orchestrator | Codex GPT-6 | Session effort undisclosed |
| 2 | Implement and test date range, coverage and source projections | Projection subagent | Codex GPT-6 | Session effort undisclosed |
| 3 | Document host mounting and rerun the standalone seeder suite | Handoff subagent | Codex GPT-6 | Session effort undisclosed |
| 4 | Run integration checks, build and inspect the APK | Orchestrator | Codex GPT-6 | Session effort undisclosed |

## Notes for other agents

Mount the reusable control and forward lifecycle as shown in the [host guide](../../spikes/android_health_connect/HEALTH-DATA-VIEW.md). The host supplies the exact source coordinator and optional fixture cutoff. Treat the local SQLite cache as unencrypted and review the host manifest before enabling the prototype.
