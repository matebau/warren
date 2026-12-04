# Add M's v1 feature list and health-data recommendation to IDEA.md

- **Team member:** ZS (committed); **ideas by:** M
- **Date:** 2026-12-04
- **Commit(s):** see `git log -- docs/changes/2026-12-04-zs-m-feature-proposals.md`
- **Orchestrator:** claude-opus-5-5, effort high (Claude Code desktop)

## What and why
M proposed a v1 feature list in Hungarian, and ZS relayed it. This change records it in English in `docs/IDEA.md` under "Planned features v1 (proposed by M)":
- the five features: receipt import, a health tracker, a deal finder, Google Calendar, public events
- M's health-data recommendation: Android Health Connect for the first demo; Oura and the Google Health API as options; start with 7 days of steps next to daily spend; check Google Play's health policy

The orchestrator added two notes:
- Árfigyelő's loyalty and "previous price" data already covers deals at the six chains.
- Two new open questions: whether to read Google Calendar through OAuth or a private `.ics` link, and where public events data could come from.

## Steps
| # | Step | Executed by | Model | Effort |
|---|------|-------------|-------|--------|
| 1 | Translated and structured M's proposals into IDEA.md, with credit to M | Orchestrator | claude-opus-5-5 | high |
| 2 | Added the deals note (from Árfigyelő terms already reviewed) and the two open questions | Orchestrator | claude-opus-5-5 | high |
| 3 | Wrote this entry, committed IDEA.md only, and pushed to `main` | Orchestrator | claude-opus-5-5 | high |

No subagents were used.

## Notes for other agents
- The demo platform is leaning towards **Android**, with Health Connect through a small Flutter extension for Flet. That's the platform-forced exception to Python in AGENTS.md §0.
- Public event suggestions are a stretch goal until a data source is found.
- ZS has a draft architecture and phase plan that isn't pushed yet. Don't create a competing one; ask ZS.
