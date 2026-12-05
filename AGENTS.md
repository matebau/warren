 # AGENTS.md: read this first
 # AGENTS.md: read this first

These are the instructions for any AI agent (Claude Code, Codex, Cursor and others) working in this repo. Humans are welcome to read them too.

**Project:** Warren, an AI hackathon project with a finance theme.
**Team:** four members, each working with their own AI agents:

| Initials | Member |
|---|---|
| M  | M (repo owner, GitHub `matebau`) |
| A  | A (GitHub `atibau2003-prog`) |
| L  | L |
| ZS | ZS (GitHub `hasi716`) |

## 0. Standard stack: Python + Flet + SQLite

**Python is the main language of this project** (decided by ZS on 2026-12-04). Write app code, logic, data processing, ML and decision code, scripts and tooling in Python.

| Layer | Use now (initial development) | Add only when the project actually needs it |
|---|---|---|
| Language | **Python** | none |
| UI / apps (iOS, Android, macOS, Windows, Linux) | **Flet** | none |
| Storage | **SQLite** (local, on-device) | **PostgreSQL** (shared, server-side) |
| Backend / API | none: keep logic in the app | **FastAPI** |

- **Don't add FastAPI or PostgreSQL early.** Introduce them only when there's a concrete need, for example syncing health data from phone to desktop, shared or multi-user data, or server-side jobs such as price fetching. Record the reason in the change-log entry.
- Keep data-access code behind a small module or interface so that moving from SQLite to PostgreSQL later is easy.
- Use another language only where a platform forces it (for example a thin native bridge to Apple HealthKit or Android Health Connect, or website markup). Keep that code minimal and explain why in the change-log entry.
- Agents: don't introduce a new non-Python stack without the team agreeing first.

The product concept lives in [docs/IDEA.md](docs/IDEA.md).

## 1. Attribution: who made a change

Every commit must say which team member it was made for. Agents often commit on a human's behalf, so the git author alone isn't enough. Each commit needs **all** of the following trailers at the end of its message:

```
<type>: <short summary>

<what changed and why, a few lines>

Team-Member: ZS
Orchestrator: claude-opus-5-5 (effort: high)
Subagents: claude-sonnet-5-5 (effort: medium) x2, claude-haiku-5-5 (effort: low) x1
Change-Log: docs/changes/2026-12-04-zs-short-slug.md
Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
```

- `Team-Member` is the initials from the table above: the human who asked for the change.
- `Orchestrator` is the model ID and effort level of the main agent session.
- `Subagents` lists each model and effort used, with a count. Write `none` if no subagents ran.
- `Change-Log` is the path to the change-log entry for this change (see §2).
- If a human wrote the change without an agent, use `Orchestrator: none (human)`.

To find out who did what, run:

```bash
git log --format='%h %ad %(trailers:key=Team-Member,valueonly,separator=) %s' --date=short
```

## 2. Change log: how each step was executed

Every pushed change gets **one new file** in `docs/changes/`, named `YYYY-MM-DD-<initials>-<slug>.md` with lowercase initials. Using one file per change means teammates never get merge conflicts on a shared log. The template:

```markdown
# <Title>

- **Team member:** ZS
- **Date:** YYYY-MM-DD
- **Commit(s):** <short hash(es), filled in after pushing, or "see git log for this file">
- **Orchestrator:** claude-opus-5-5, effort high

## What and why
<2–5 lines>

## Steps
| # | Step | Executed by | Model | Effort |
|---|------|-------------|-------|--------|
| 1 | ... | Orchestrator | claude-opus-5-5 | high |
| 2 | ... | Subagent "<name/purpose>" | claude-sonnet-5-5 | medium |

## Notes for other agents
<anything a teammate's agent needs to know: new conventions, files to avoid, follow-ups>
```

Record only the models and effort levels that actually ran. Never guess.

## 3. Choosing models and effort (ZS's convention; teammates may adopt it)

- **Orchestration** (brainstorming, planning, splitting work, reviewing results): `claude-opus-5-5`, effort **high**.
- **Subagents** get the cheapest model that will do the job well:

| Kind of work | Model | Effort |
|---|---|---|
| Mechanical: boilerplate, renames, formatting, file sweeps, simple tests | `claude-haiku-5-5` | low–medium |
| Standard implementation: features, endpoints, UI components, test suites | `claude-sonnet-5-5` | medium |
| Hard work: architecture, tricky finance/maths logic, security, debugging | `claude-opus-5-5` | high |

- Split each task into a **realistic number of portions**, usually 2–5 subagents and never around 20. Each portion should be self-contained, touch its own files and be small enough that the subagent's context doesn't fill up.

## 4. Working in the repo

- Pull before you start (`git pull --rebase`) and push when you finish. Don't leave work unpushed.
- Never rewrite or force-push someone else's commits.
- Prefer a branch plus pull request for larger changes. Small doc or config changes can go straight to `main`.
- When you change something a teammate's agent relies on (an API, a data format, folder layout), say so in the change-log entry's "Notes for other agents" section.

