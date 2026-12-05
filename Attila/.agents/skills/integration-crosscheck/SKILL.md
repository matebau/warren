---
name: integration-crosscheck
description: >-
  Use this skill before promoting any checkpoint/ to a main working folder in
  Attila/ to verify tests, cross-module contracts, workspace isolation, secret
  hygiene, and compliance with the 300-second runtime limit.
---

# Integration Cross-Check Runbook

Run this checklist before promoting `checkpoint/` code to `Attila/calendar_integration/` or `Attila/user_interface/`.

## Hard Runtime Limit
- **300 seconds (5 minutes) maximum** for any command or test run.
- If any check hits 300s, terminate it immediately and escalate to Attila asking for permission to run longer with a clear reason.

## Checklist

1. **Workspace Isolation Check**
   - Confirm no files outside `Attila/` were created or modified (`git status`).

2. **Secret & Privacy Check**
   - Confirm no `credentials.json`, `token.json`, `.env`, personal `.ics` files, or personal `.db` files exist inside `Attila/`.

3. **Contract Compatibility Check**
   - Verify imports and data structures match `Attila/shared/` and the **Shared Contracts & Interfaces** section of `Attila/PROJECT_STATE.md`.
   - Confirm `user_interface` can consume outputs from `calendar_integration` without adapter errors.

4. **Automated Tests & Smoke Check**
   - Run `pytest Attila/tests` offline (timeout <= 300s).
   - Run a quick Python import / headless smoke check on the Flet app module to catch syntax, missing-import, or circular-import errors.

5. **Verdict & State Update**
   - Report **PASS** or **FAIL** with exact details.
   - Only on **PASS**, allow promotion from `checkpoint/` to the main working folder and update `Attila/PROJECT_STATE.md`.
