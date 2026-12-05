---
name: checkpoint-and-state
description: >-
  Use this skill at the start and end of every agentic workflow inside Attila/
  to manage checkpoint snapshots, archive older versions, promote verified code,
  and update Attila/PROJECT_STATE.md.
---

# Checkpoint, Archive & Project State Runbook

Use this procedure whenever modifying `Attila/calendar_integration/` or `Attila/user_interface/`.

## 1. Start of Workflow
1. Read [PROJECT_STATE.md](../../../PROJECT_STATE.md) to check the latest working version, active contracts, and open blockers.
2. Confirm all planned file writes are strictly inside `Attila/`.

## 2. Save Checkpoint & Archive Previous Version
Before overwriting an existing candidate in `<module>/checkpoint/`:
1. Determine the next version number `vNNN` by checking `<module>/archive/`.
2. Move (or copy) the existing contents of `<module>/checkpoint/` (excluding `README.md`) into:
   `<module>/archive/vNNN_YYYY-MM-DD_HHMM_<short-slug>/`
3. Write the new candidate code into `<module>/checkpoint/`.

## 3. Verify & Promote to Working Folder
1. Run tests and cross-checks against the code in `<module>/checkpoint/`.
2. Do **not** overwrite the main `<module>/` working folder if tests fail.
3. Once verified:
   - If the main `<module>/` folder already has a previous working version that is not yet archived, archive it as `vNNN_YYYY-MM-DD_HHMM_working-backup/`.
   - Copy the verified files from `<module>/checkpoint/` into `<module>/`.

## 4. Rollback (If Something Breaks)
1. Locate the last known-good folder in `<module>/archive/`.
2. Restore its files into `<module>/` (or `<module>/checkpoint/` to inspect first).
3. Log the rollback in `Attila/PROJECT_STATE.md`.

## 5. End of Workflow (Mandatory)
Update [PROJECT_STATE.md](../../../PROJECT_STATE.md):
- Update the **Module Status** table (working version, latest checkpoint, test status, next step).
- Update **Shared Contracts & Interfaces** if any function signature, dataclass, or SQLite table changed.
- Prepend a new row to the **Workflow Log**.
