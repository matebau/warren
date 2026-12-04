# Document Árfigyelő as a data source: API, tools and terms

- **Team member:** ZS
- **Date:** 2026-12-04
- **Commit(s):** see `git log -- docs/changes/2026-12-04-zs-arfigyelo-data-source.md`
- **Orchestrator:** claude-opus-5-5, effort high (Claude Code desktop)

## What and why
ZS asked which tools we could use to scrape Árfigyelő. Investigation showed the site loads everything from an undocumented same-domain JSON API, so no HTML scraping is needed. This change documents the endpoints, the recommended Python tools, the architecture (one daily fetch job into SQLite, not per-user calls) and what the terms of use say (§XIV: don't reuse product images or logos). It goes in `docs/IDEA.md` under "Data source: Árfigyelő" and replaces the old open question.

## Steps
| # | Step | Executed by | Model | Effort |
|---|------|-------------|-------|--------|
| 1 | Opened arfigyelo.gvh.hu in the built-in browser (declined non-essential cookies) and listed the page's network requests to find the `/api/*` endpoints | Orchestrator | claude-opus-5-5 | high |
| 2 | Sampled `/api/products-by-category/2010` and `/api/chain-stores` to record the response shape, and checked `/robots.txt` (none) | Orchestrator | claude-opus-5-5 | high |
| 3 | Fetched the visitor terms PDF | Subagent "web-fetch" (built-in page-reading agent) | not reported by the harness | not reported |
| 4 | Its text extraction failed, so extracted the saved PDF locally with `pdftotext` and read §XI–XIV | Orchestrator | claude-opus-5-5 | high |
| 5 | Wrote the findings into docs/IDEA.md, wrote this entry, committed and pushed | Orchestrator | claude-opus-5-5 | high |

## Notes for other agents
- Before writing any Árfigyelő code, read "Data source: Árfigyelő" in `docs/IDEA.md`.
- Don't call the API from client apps. Use one daily job into SQLite.
- Don't display Árfigyelő product images or chain logos (terms §XIV.2).
- The API is undocumented. Isolate it in one module and validate its responses with pydantic.
