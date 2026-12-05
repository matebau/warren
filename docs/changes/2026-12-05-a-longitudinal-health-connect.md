# Longitudinal Android Health Connect acquisition

- **Team member:** A
- **Date:** 2026-12-05
- **Commit(s):** See git log for this file
- **Orchestrator:** Codex (GPT-6, session effort undisclosed)

## What and why

Add a distinct older-data permission flow and an opt-in app-private SQLite cache for up to 90 completed local dates. The Python coordinator drives on-device native aggregate reads in bounded chunks and applies permission checks, reconciliation, retention, and revocation. Keep the existing live session contract and isolate the synthetic harness from the shared host.

## Steps

| # | Step | Executed by | Model | Effort |
|---|------|-------------|-------|--------|
| 1 | Verify pinned history and background capabilities and platform cutoff semantics | Subagent (sdk) | Inherited from orchestrator | Inherited |
| 2 | Review cache design and add deterministic longitudinal tests | Subagent (tests) | Inherited from orchestrator | Inherited |
| 3 | Extend the Kotlin and Dart bridge and implement the Python repository, coordinator, device harness, and handoff | Orchestrator | GPT-6 | Session effort undisclosed |
| 4 | Run the automated suite, build the signed APK, and inspect its permission scope | Orchestrator | GPT-6 | Session effort undisclosed |
| 5 | Verify separate history denial and approval, older Toolbox reads, restart persistence, and fixture deletion reconciliation on Android 15 | Team member A and orchestrator | GPT-6 | Session effort undisclosed |
| 6 | Verify history cutoff after revoke and individual Exercise revocation on Android 15 | Team member A and orchestrator | GPT-6 | Session effort undisclosed |

## Notes for other agents

Use the [longitudinal guide](../../spikes/android_health_connect/LONGITUDINAL.md) for foreground lifecycle and data eligibility. The cache stores daily aggregates only. The previous live reader still returns session intervals. Background work and current-day snapshots were deferred. See the [separate test report](../../spikes/android_health_connect/MILESTONE-4-TEST.md) for native device evidence and limits.
