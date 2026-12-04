# Add the price-comparison/route feature and standardise the stack

- **Team member:** ZS
- **Date:** 2026-12-04
- **Commit(s):** see `git log -- docs/changes/2026-12-04-zs-price-compare-and-stack.md`
- **Orchestrator:** claude-opus-5-5, effort high (Claude Code desktop)

## What and why
- **Feature (docs/IDEA.md):** compare receipt prices with Árfigyelő (GVH, arfigyelo.gvh.hu), suggest cheaper stores, support manual and saved shopping lists, and plan shopping routes with a decision layer that weighs savings against distance. Several route options are offered: fastest, optimal and cheapest.
- **Stack (AGENTS.md §0):** ZS standardised **Python + Flet + SQLite** for initial development. **FastAPI and PostgreSQL** are added only when the project actually needs them. The README mentions the stack.
- Added open questions about Árfigyelő data access and Flet health-app bridges.

## Steps
| # | Step | Executed by | Model | Effort |
|---|------|-------------|-------|--------|
| 1 | Web search to confirm Árfigyelő's official address and API availability | Orchestrator | claude-opus-5-5 | high |
| 2 | Added the feature and open questions to docs/IDEA.md | Orchestrator | claude-opus-5-5 | high |
| 3 | Added the stack rules (§0) to AGENTS.md and the stack line to the README | Orchestrator | claude-opus-5-5 | high |
| 4 | Wrote this entry, committed with attribution trailers and pushed to `main` | Orchestrator | claude-opus-5-5 | high |

No subagents were used.

## Notes for other agents
- **Read AGENTS.md §0 before writing code.** Use Python + Flet + SQLite, and don't add FastAPI or PostgreSQL until there's a concrete need (record the reason when you do).
- No documented public Árfigyelő API was found. Don't build on scraping without checking the terms of use first.
