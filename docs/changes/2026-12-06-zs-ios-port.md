# iOS port of the Warren app (branch `iOS`)

- **Team member:** ZS
- **Date:** 2026-12-06
- **Commit(s):** see git log for this file
- **Orchestrator:** claude-opus-5-5, effort high

## What and why
ZS asked to port the latest app (`final-clean-v2`, `Attila/final_app_llm_v2`) to iOS on a new branch `iOS`, keeping every UI element the same, connecting Apple Health and keeping the bank statement connector. We kept Flet (ZS's choice), so the Python UI is shared with Android. Swift is used only where iOS forces a native bridge, per AGENTS.md §0:
- a HealthKit bridge (steps, sleep, exercise)
- an EventKit bridge (device calendar)

Both run behind the existing method channels and JSON contracts. Automatic payment capture from notifications is impossible on iOS. Per ZS's decision, the same section is shown disabled with a pointer to the statement import. The Revolut CSV statement import works on iOS unchanged, with a bytes-to-temp-file fallback for the iOS file picker. See `Attila/final_app_llm_v2/IOS.md` for the build guide and the Apple Health fallback (Health export.zip import).

## Steps
| # | Step | Executed by | Model | Effort |
|---|------|-------------|-------|--------|
| 1 | Find latest branch, plan, ask ZS (approach, notification capture, demo target) | Orchestrator | claude-opus-5-5 | high |
| 2 | Map app screens, Android-only code, extension contracts | Subagent "Explore: map app" | claude-sonnet-5-5 | default (not set) |
| 3 | Research Flet iOS builds, HealthKit, alternatives | Subagent "research" | claude-sonnet-5-5 | default (not set) |
| 4 | `platform_support.py` helpers (shared contract for subagents) | Orchestrator | claude-opus-5-5 | high |
| 5 | App shell: platform gates, iOS storage root, camera/photo/geolocator, finance iOS notice, file picker fallback, `[tool.flet.ios]` Info.plist + HealthKit entitlement, `test_ios_packaging.py` | Subagent "iOS app shell" | claude-sonnet-5-5 | default (not set) |
| 6 | HealthKit Swift bridge, `SourceMode.HEALTHKIT`, iOS health host/view wording, `test_healthkit_contract.py` | Subagent "HealthKit bridge" | claude-opus-5-5 | default (not set) |
| 7 | EventKit Swift bridge, neutral calendar wording, iOS calendar tests | Subagent "EventKit calendar" | claude-sonnet-5-5 | default (not set) |
| 8 | Review; analytics reads `healthkit-history-v1.sqlite3`; explicit iOS bundle id; IOS.md; change log | Orchestrator | claude-opus-5-5 | high |

## Notes for other agents
- Use `platform_support.is_native_mobile(page)` for "phone" features and `is_android`/`is_ios` only for truly platform-specific ones. Don't compare `page.platform` inline.
- New `SourceMode.HEALTHKIT` (origin `com.apple.health`) with its own cache `healthkit-history-v1.sqlite3`. `llm_analytics/readers.load_health_days` now checks it first. Android behavior is unchanged.
- Calendar event ids from iOS are `ios:<eventIdentifier>:<startMs>`. The fallback id prefix in `calendar_sync.py` changed from `android:` to `device:`.
- iOS bundle id is `com.warren.warren` (set explicitly in `[tool.flet.ios]`). `team_id` is still to be filled in for on-device builds.
- Swift was type-checked against the macOS SDK only. Simulator build and on-device verification follow when Xcode is installed.
- Run tests from `Attila/final_app_llm_v2` with the extension `src` dirs on `PYTHONPATH` (see IOS.md). 76 tests pass.
