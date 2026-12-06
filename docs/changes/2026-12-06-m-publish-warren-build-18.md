# Publish Warren Android build 18

- **Team member** M
- **Date** 2026-12-06
- **Commit** See the Git history for this file.

The Android build uses `Attila/final_app_llm_v2` and the blue W launcher icon from the README. Finance recognizes more merchant names in CSV imports. The first import suggests `Europe/Budapest` as an editable value. Chat groups receipt items with the purchase date, merchant, and price from the saved receipt.

Each saved CSV import can be deleted after confirmation. Transactions retained by other imports stay in the report. The navigation drawer title updates with the theme. Build 18 adds these two changes to the previously installed build 17.

| Step | Executed by | Model | Effort |
|---|---|---|---|
| Updated the CSV timezone, receipt context, statement history, and drawer theme | Orchestrator | Codex (GPT-6) | Unspecified |
| Improved CSV categorization and implemented safe removal of individual import batches | Two subagents | Codex (inherited model) | Inherited |
| Verified source against build 18 and checked the Android installation | Orchestrator | Codex (GPT-6) | Unspecified |

The on-phone test build used `--bundle-id com.warren.warren_android.preview` so it could run alongside the other Warren installations.
