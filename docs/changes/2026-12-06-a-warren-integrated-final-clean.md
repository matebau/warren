# Upgrade Warren Integrated with final-clean

- **Team member** A
- **Date** 2026-12-06
- **Commit** See the Git history for this file.
- **Orchestrator** Codex GPT-6, session effort undisclosed

## What and why

Ported the app delta from `origin/final-clean` at `dd6c18d` to the canonical integrated Android tree. This includes simplified navigation and screens, the README logo in the header and launcher, full-history statement context, and optional continuous payment tracking.

Retained build 14's explicit Gemini sharing dialog, exclusion of private turns while My Data is off, and current Health permission checks for personal Chat context. Personal summaries use personal statements or earlier non-sample imports. Sample fixtures remain separate from personal spending. The user explicitly approved removing the notification timer. Starting capture still requires the separate in-app consent and Android notification access. Tracking was left off during verification.

## Steps

| Step | Executed by | Model | Effort |
|---|---|---|---|
| Port final-clean into the existing package and preserve the Chat privacy behavior | Orchestrator | Codex GPT-6 | Session effort undisclosed |
| Run 56 integrated tests, generate launcher resources and build signed ARM64 APK | Orchestrator | Codex GPT-6 | Session effort undisclosed |
| Verify the package, install as an in-place update and check the new UI | Orchestrator | Codex GPT-6 | Session effort undisclosed |

## Verification

- All 56 integrated tests passed offline.
- ARM64 APK Signature Scheme v2 verified with the same signing certificate, package ID and Android permissions as build 14. Build 15 APK SHA-256 is `4650df50d3cd51c38d04cd5c182c1a0dfc2d2b9edce340bb61952cdcf06d8b66`. Verified the bundled logo and Android launcher resources.
- Android installed build 15 in place and launched its main activity. Warren Integrated's first-install timestamp and the original Warren APK path matched the pre-update values.
- On the phone, verified the updated Home shortcuts, Chat analysis date ranges, My Data off before and after cancelling the consent dialog, and Payment tracking off. Sent no live Gemini request and started no Wallet/Revolut capture.
