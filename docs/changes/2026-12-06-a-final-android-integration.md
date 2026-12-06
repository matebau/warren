# Integrate the final Finance, Receipt and Calendar branches

- **Team member** A
- **Date** 2026-12-06
- **Commits** See the Git history for this file.
- **Orchestrator** Codex GPT-6, session effort undisclosed

## What and why

Combine `last-financial` at `e443cf3`, `last-receipt` at `000f1f7` and `last-calendar` at `0aff0b4` with the unified app from `main` at `90ebff1`. The three branches modified the app shell. Keep Finance's local Revolut CSV import and saved statement views, Receipt's background scan queue and Chat changes, and Calendar's optional single-email filter. Earlier saved statements remain accessible.

## Steps

| Step | Executed by | Model | Effort |
|---|---|---|---|
| Merge the feature branches and resolve the shared Import navigation | Orchestrator | Codex GPT-6 | Session effort undisclosed |
| Run all 45 integrated desktop tests | Orchestrator | Codex GPT-6 | Session effort undisclosed |
| Build and verify the ARM64 Android package | Orchestrator | Codex GPT-6 | Session effort undisclosed |

## Android package

The phone's existing build 10 has a different signing certificate. At the user's request, build 13 uses Android application ID `com.warren.warren_android.integrated` and launcher label **Warren Integrated**. The production package configuration stays available in source. The local build used those values in the generated Android project and the matching Python bundle ID. Flet exposes the equivalents as `--bundle-id com.warren.warren_android.integrated --product "Warren Integrated" --build-number 13`.

The two packages have independent app storage and permissions. Existing statements, receipts, chat state, keys and Android grants remain with the original app. Receipt processing still requires its configured Gemini key. The Calendar filter uses the account details already exposed by Android's Calendar provider. Native compilation exposed an unsupported account-name constant on event instances. The integrated bridge retrieves accounts from the Calendars table and matches them to event instances by calendar ID.

## Verification

- All 45 integrated app tests and 89 underlying Finance regression tests passed.
- Signed application `com.warren.warren_android.integrated`, version `0.2.0+13`, ARM64 only, min SDK 28 and target SDK 36. APK Signature Scheme v2 verified with the local Android Debug key. Permissions match build 12 after re-scoping the package-specific permission. Verified the packaged application bytecode and the Python and Android Calendar bridge.
- APK SHA-256 `22e84c1df2f3faee794f9f6f81507b2224c36a99b1c6a1c8c1485bd206817440`.
- Android 15 reported successful installation and launch of the new package. The existing app still has version code 10 and the same installed APK path.
- On the phone, checked both Finance profiles and the exact 529,070 HUF bundled sample total. Verified the Receipt upload, Revolut CSV import and Calendar email-filter controls. No personal data was imported, no receipt scan or live Wallet capture was started, and no calendar or notification grant was changed.
