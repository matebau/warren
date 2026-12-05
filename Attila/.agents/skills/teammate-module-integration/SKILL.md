---
name: teammate-module-integration
description: >-
  Use this skill when pulling teammates' code (receipts, Health Connect,
  Árfigyelő deals, or public events) into Warren's Flet application shell and
  wiring them through shared Python interfaces and SQLite.
---

# Teammate Module Integration Runbook

Use this procedure whenever integrating a teammate's branch or module into Warren's UI.

## Steps

1. **Sync Safely**
   - Run `git fetch` and inspect the teammate's branch or merged folder structure before editing.
   - Check `docs/changes/` for any "Notes for other agents" about schema, API, or folder changes.

2. **Wrap Behind an Adapter**
   - Do not import teammate internals directly inside Flet views.
   - Create a thin adapter in `adapters/` that translates the teammate's output into Warren's shared domain models (`SpendingEntry`, `DailyHealthMetrics`, `DealRecommendation`, `PublicEvent`).

3. **Handle Partial / Missing Data**
   - Wrap external or native calls (e.g. Health Connect bridge, OCR, Árfigyelő snapshot) in graceful fallbacks so one broken module never crashes the whole Flet app.
   - Show clear empty states in the UI when a data source has not synced yet.

4. **Verify End-to-End**
   - Run unit tests for the new adapter against sample output from the teammate's module.
   - Launch the Flet app and verify the integrated tab renders real data cleanly.
   - Record integration notes in `docs/changes/YYYY-MM-DD-a-<slug>.md` when pushing.
