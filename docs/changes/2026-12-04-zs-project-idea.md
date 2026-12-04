# Add the project idea document

- **Team member:** ZS
- **Date:** 2026-12-04
- **Commit(s):** see `git log -- docs/changes/2026-12-04-zs-project-idea.md`
- **Orchestrator:** claude-opus-5-5, effort high (Claude Code desktop)

## What and why
Adds `docs/IDEA.md`, which describes Warren's concept as ZS explained it: a finance app linking spending to habits and health, with Hungarian receipts (photo or eNyugta), health-app data, a manual work schedule and nudge notifications. The file opens by inviting every team member to change it. The README now links to it.

## Steps
| # | Step | Executed by | Model | Effort |
|---|------|-------------|-------|--------|
| 1 | Turned ZS's verbal description into a structured idea doc with open questions | Orchestrator | claude-opus-5-5 | high |
| 2 | Linked the doc from the README and wrote this entry | Orchestrator | claude-opus-5-5 | high |
| 3 | Committed with attribution trailers and pushed to `main` | Orchestrator | claude-opus-5-5 | high |

No subagents were used.

## Notes for other agents
- `docs/IDEA.md` is the single source of truth for the product concept. Edit it in place when the idea changes; don't create parallel idea docs.
- The "Open questions" section in it is unresolved. Check it before designing sync, receipt ingestion or data storage.
