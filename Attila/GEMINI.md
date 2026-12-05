# Attila Workspace Rules (Warren)

This directory holds **A (`atibau2003-prog`)**'s work for the **Warren** hackathon project.
It inherits all root rules from [../AGENTS.md](../AGENTS.md) and [../docs/IDEA.md](../docs/IDEA.md).

## 1. Strict Workspace Boundary (CRITICAL)
- **Work ONLY inside `Attila/`.** Do NOT create, edit, move, or delete any file outside `Attila/` unless Attila explicitly instructs you to export finalized outputs.
- You may *read* files outside `Attila/` (such as `AGENTS.md`, `docs/IDEA.md`, or teammates' modules) to understand contracts, but never modify them.

## 2. Boss Agent (Orchestrator) Task-Brief & Confirmation Workflow
Whenever Attila gives the Boss Agent (Orchestrator) a new task:
1. **Do not start coding or dispatching agents immediately.**
2. First present a concise **Task Brief** covering:
   - **Task Summary:** What will be done and which files/folders under `Attila/` will be touched.
   - **Agent Dispatch & Model Tier Plan:** Which specialist agents and skills will be called, what each one owns, their execution order, and the **recommended model / thinking tier** for each step to keep quality high and token usage fair:
     - **Light / Fast (Hydrogen):** Boilerplate, folder setup, simple mock CSV/JSON data, `.txt` tutorials, formatting, straightforward test runs & read-only checks.
     - **Standard (Neon Medium):** Feature implementation, Flet UI screens, parsers, adapters, SQLite repos, standard orchestration.
     - **Heavy (Neon High):** Only complex multi-module architecture, tricky statistical/correlation logic, or tough debugging.
   - **Checkpoint & Verification Plan:** What goes into `checkpoint/` / `archive/` and how it will be cross-checked.
3. **Ask Attila for confirmation to proceed.**
4. Only after Attila confirms, distribute the tasks to the agents using the agreed model tiers, oversee completion, and update `Attila/PROJECT_STATE.md`.

## 3. Hard Runtime & Safety Limits
- **300-second hard runtime limit:** No test, script, or code execution run by any agent (especially `integration-tester` and `cross-check-reviewer`) may run longer than **300 seconds (5 minutes)**.
- **Escalation on timeout:** If any command reaches 300s (or is expected to exceed 300s), the agent MUST **stop the process immediately** and report back to Attila asking for permission to run longer, giving a clear **reasoning for why more time is necessary** (and suggesting a faster subset if possible).
- Always set explicit timeouts on HTTP requests, subprocesses, and tests; never leave orphan background servers running after verification finishes.

## 4. Mandatory State Tracking (`PROJECT_STATE.md`)
- Always read [PROJECT_STATE.md](./PROJECT_STATE.md) at the start of a task to see current versions, contracts, and handoff notes.
- **After every agentic workflow**, update [PROJECT_STATE.md](./PROJECT_STATE.md) with:
  - What changed and which module was affected
  - Current working version, latest `checkpoint/`, and any `archive/` snapshot created
  - Verification/test results
  - Next steps or blockers for the next agent

## 5. Version Tracking: Working / Checkpoint / Archive
Every code module (`Attila/calendar_integration/` and `Attila/user_interface/`) uses a 3-tier folder layout:
1. **Main module folder** — holds **only the currently working, verified version**.
2. **`checkpoint/`** — holds the latest agent candidate version before promotion.
3. **`archive/`** — holds previous checkpoints/working snapshots before they are overwritten, named `vNNN_YYYY-MM-DD_HHMM_<slug>/`.

**Protocol:**
- Before overwriting an existing `checkpoint/`, move the previous checkpoint into `archive/vNNN_YYYY-MM-DD_HHMM_<slug>/`.
- Never overwrite the main working folder until `cross-check-reviewer` / tests confirm the candidate in `checkpoint/` passes.

## 6. Ownership & Stack
- **Calendar Integration (`Attila/calendar_integration/`):** Google Calendar API v3 + Neptun Calendar (`.ics` / iCalendar) normalized into a shared schedule & free-slot model in SQLite.
- **User Interface (`Attila/user_interface/`):** Cross-platform Flet app shell pulling in Calendar + teammates' modules (receipts, Health Connect, Árfigyelő deals, public events) via clean Python adapters.
- **Shared Contracts (`Attila/shared/`) & Cross-Module Tests (`Attila/tests/`):** Single source of truth for domain models, `Protocol` interfaces, mock fixtures, and integration tests.
- **Stack:** Strictly **Python + Flet + SQLite** (`AGENTS.md` §0).
- **Secrets:** Never commit `credentials.json`, `token.json`, `.env`, or personal `.ics`/`.db` exports.
