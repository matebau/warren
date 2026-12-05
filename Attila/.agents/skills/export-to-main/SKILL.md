---
name: export-to-main
description: >-
  Use this skill ONLY when Attila explicitly approves exporting finalized,
  verified modules from Attila/ into the shared Warren repository layout.
---

# Export to Main Repository Runbook

Run this procedure only after explicit approval from Attila.

## Steps

1. **Pre-Export Verification**
   - Read `Attila/PROJECT_STATE.md` and confirm every module to be exported has a passing `cross-check-reviewer` verdict.
   - Pull latest `main` (`git pull --rebase`) to see teammates' current folder layout and check `docs/changes/` for any notes.

2. **Clean Export (Exclude Scratch & History)**
   - Copy only verified working code from `Attila/shared/`, `Attila/calendar_integration/`, `Attila/user_interface/`, and `Attila/tests/` into the agreed team layout.
   - **Never export** `checkpoint/`, `archive/`, `__pycache__/`, `*.db`, `credentials.json`, or `token.json`.

3. **Re-Verify Exported Paths**
   - Update import paths if needed and run `pytest` on the exported modules (respecting the 300s runtime limit).

4. **Document & Prepare Commit**
   - Create `docs/changes/YYYY-MM-DD-a-<slug>.md` per root `AGENTS.md` §2.
   - Prepare the commit message with `Team-Member: A` and all required trailers per root `AGENTS.md` §1.
   - Update `Attila/PROJECT_STATE.md` with the export record.
