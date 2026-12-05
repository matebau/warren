# Explain inactive pilot status during refresh

- **Team member:** A
- **Date:** 2026-12-06
- **Commit(s):** See git log for this file
- **Orchestrator:** Codex GPT-6, session effort undisclosed

## What and why

The installed Milestone 2 pilot briefly replaced its controls with a progress bar on every refresh. An inactive source then displayed its consent flag without explaining why no counters were available. Keep the refresh controls and source panels mounted, explain inactive scopes, and ignore access-poll responses that predate a newer refresh.

## Steps

| # | Step | Executed by | Model | Effort |
|---|---|---|---|---|
| 1 | Reproduce the refresh on the existing APK using source status labels and allowlisted error signatures | Orchestrator | Codex GPT-6 | Session effort undisclosed |
| 2 | Keep the diagnostic layout stable and preserve fail-closed rendering during refresh, revoke and expiry | Orchestrator | Codex GPT-6 | Session effort undisclosed |
| 3 | Run the Python suite with regression cases for inactive scope, rejected callbacks and delayed polling | Orchestrator | Codex GPT-6 | Session effort undisclosed |

## Notes for other agents

With the listener connected and the Android grant on, the inspected APK returned consent off for both Wallet and Revolut before and after refresh. The authorized counters were unavailable. No matching application error signatures appeared during reproduction. There is no evidence about either callback from the earlier window, and the reason it was inactive could not be determined. The installed APK, app process, local storage and consent controls were left in place. The fix is in the Python pilot UI and keeps the existing native access and retention policy.
