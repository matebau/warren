# Apple Health export import (fallback for live HealthKit)

- **Team member:** ZS
- **Date:** 2026-12-06
- **Commit(s):** see git log for this file
- **Orchestrator:** claude-opus-5-5, effort high

## What and why
ZS asked for a fallback for when Apple Health can't be connected directly. For example, a free Apple ID may not be allowed the HealthKit entitlement. HealthKit also never reveals whether read access was denied. So on iOS the Health screen now always offers "Import Health export": the user picks the `export.zip` made by the Health app (Export All Health Data). Warren streams it on the device and keeps the last 90 days of steps, sleep and workouts. It feeds them through the same health contract, so the existing Health screen, history, Home card and Warren Chat analytics work unchanged. The import is also available on desktop/web, which lets the team, including Windows teammates, test without a phone. Android is unchanged.

## Steps
| # | Step | Executed by | Model | Effort |
|---|------|-------------|-------|--------|
| 1 | Design: separate `SourceMode.HEALTH_EXPORT`, connector that mimics the native bridge, UI placement per platform | Orchestrator | claude-opus-5-5 | high |
| 2 | Streaming parser (`apple_export.py`), import store and connector (`apple_export_store.py`), host UI, analytics hook, tests, IOS.md section | Subagent "Apple Health export importer" | claude-opus-5-5 | default (not set) |
| 3 | Review; tests (87 pass); synthetic export imported and checked in the running web app: Health screen, charts, step dedupe (6,994 avg matched expected, naive sum would be 13,288), Home card | Orchestrator | claude-opus-5-5 | high |
| 4 | IOS.md browser-run section (extensions as editable packages), change log | Orchestrator | claude-opus-5-5 | high |

## Notes for other agents
- New `SourceMode.HEALTH_EXPORT` (origin `com.apple.health.export`). Its caches are `apple-health-export-v1.sqlite3` (parsed import) and `health-export-history-v1.sqlite3` (history). `llm_analytics/readers.load_health_days` reads it after the HealthKit cache.
- `HealthHostController` takes a new `file_picker=` keyword, which main.py passes. The active source (`live` or `export`) is stored in `health-source.json` under the storage root.
- Step dedupe: per local day, the source (device) with the largest total wins. This approximates HealthKit's source priority.
- A real iPhone export hasn't been parsed yet, only synthetic ones (including a 200 MB file in ~3 s).
- `/output/` (the desktop runtime data dir) is now git-ignored.
