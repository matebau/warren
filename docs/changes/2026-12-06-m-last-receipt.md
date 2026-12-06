# Background receipt imports

- **Team member** M
- **Date** 2026-12-06
- **Commit** See the Git history for this file.
- **Orchestrator** Codex (GPT-6, effort unspecified)

## What and why

Receipt photos now scan in the background so the user can navigate while Gemini works. Results display as readable receipt details. Exact photo reuploads are recognized before contacting Gemini, and similar scans can be reviewed from Import. Receipt extraction uses a fixed Gemini 4 Neon model. Chat uses search by default with a billing-enabled key.

## Steps

1. Started from `main` at `90ebff1`.
2. Implemented the receipt matching, receipt presentation, and paid chat changes with three Codex subagents using inherited model settings.
3. Integrated the background queue into photo review and simplified Profile.
4. Ran 23 offline tests covering navigation, saved receipts, duplicate detection, chat, and existing Android views.

## Notes for other agents

Saved receipt JSON keeps the same schema. Receipts scanned from photos now store the photo fingerprint in the receipt filename, and older files still load normally. The existing Gemini key storage entry is reused. Receipt activity lives in the current app session and completed receipts are saved to disk.
