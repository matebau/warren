# Bring LLM Data v2 to Warren Integrated

- **Team member** A
- **Date** 2026-12-06
- **Commits** See the Git history for this file.
- **Orchestrator** Codex GPT-6, session effort undisclosed

## What and why

Ported the app differences from `origin/LLM-data-final-a-int-v2` at `ec1b284` into the canonical `Attila/UI_integration/app/` used by the installed app. This includes local Home analytics, personal Chat context, analysis shortcuts, reply progress, and follow-up memory. The original source-branch snapshots stay available for comparison.

Chat starts with **My Data** off and requires an explicit Gemini sharing confirmation. Analysis shortcuts prepare a prompt. Personal turns skip Google Search, remain in local chat history, and are excluded from later requests while sharing is off. Ordinary search turns retain their follow-up history. Home calculations are local and the personal finance data path excludes the demo database and transfers. Health analytics consumes Warren's existing permission-checked projection.

## Steps

| Step | Executed by | Model | Effort |
|---|---|---|---|
| Compare v2 with the installed branch and port only its changed app files | Orchestrator | Codex GPT-6 | Session effort undisclosed |
| Implement consent and scope boundaries and run 52 offline tests | Orchestrator | Codex GPT-6 | Session effort undisclosed |
| Build and verify an in-place ARM64 Android update | Orchestrator | Codex GPT-6 | Session effort undisclosed |

## Verification

- 52 integrated tests and 116 Health regressions passed offline. Chat requests used a stubbed Gemini client.
- Verified ARM64 APK Signature Scheme v2 with the same signing certificate, package ID and Android permissions as build 13. Build 14 APK SHA-256 is `84900fec326919f16d27d8ad318c4097a98aa3123f9c77ccfa2893f396cf0753`.
- Android installed build 14 as an in-place update and launched its main activity. Warren Integrated's first-install timestamp and the original Warren APK path matched the pre-update values.
- On Android, verified My Data defaults off, the Gemini sharing dialog opens and can be cancelled, and Analyze Me shows period choices. Left sharing off and sent no Gemini requests from the device.
