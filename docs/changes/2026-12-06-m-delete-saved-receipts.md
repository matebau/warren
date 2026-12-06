# Delete saved receipts

- **Team member** M
- **Date** 2026-12-06
- **Commit** See the Git history for this file.

Open a receipt under **Import → Saved receipts** or from recent scan activity to delete it. The confirmation shows the merchant, date, and total. After deletion, Warren refreshes the saved list and scan activity.

| Step | Executed by | Model | Effort |
|---|---|---|---|
| Connected receipt details to deletion of the selected local record | Orchestrator | Codex (GPT-6) | Unspecified |
| Verified cancellation, deletion of one matching receipt, and rescanning a deleted receipt | Orchestrator | Codex (GPT-6) | Unspecified |

Receipt records keep their existing format. Matching an identical photo returns the path of its saved record so deletion can clear every scan activity entry that points to it.
