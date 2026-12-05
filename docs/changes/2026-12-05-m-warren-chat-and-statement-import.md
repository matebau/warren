# Warren Chat and bank statement import

- **Team member:** M
- **Date:** 2026-12-05
- **Commit(s):** See git log for this file
- **Orchestrator:** gpt-6.2-sol, effort high

## What and why

The Flet app now has a menu for Profile, Import, and Warren Chat. Import covers receipts and a bank statement PDF prototype. Chat adds deal, cheaper alternative, and free food prompts, optional approximate location, Gemini web search, and local SQLite conversation history.

## Steps

| # | Step | Executed by | Model | Effort |
|---|---|---|---|---|
| 1 | Add the navigation, statement placeholder, and chat flow | Orchestrator | gpt-6.2-sol | high |
| 2 | Exercise the flows with mocked Gemini responses and verify the signed ARM64 APK | Orchestrator | gpt-6.2-sol | high |

## Notes for other agents

- The bank statement parser returns labeled sample transactions until the local PDF parser is ready.
- Warren uses a Gemini Developer API key from Profile on Android. Live web search requires a billing-enabled Gemini project. Live Gemini and physical Android testing remain pending.
- The APK is version 0.1.4, Android build 5. Its signing certificate matches the previous local build.
