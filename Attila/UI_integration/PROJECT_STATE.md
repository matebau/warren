# Warren Android UI Integration — Project State (`Attila/UI_integration/`)

> **Mandatory rule for all agents:** Read `PROJECT_GOALS.md` and this file before starting any sprint, and update this file immediately after completing a sprint or verification run.

- **Owner:** A (`atibau2003-prog`)
- **Active Branch:** `attila-ui-integration` (branched from `main`, kept local until Attila requests a push)
- **Master Blueprint:** `Attila/UI_integration/PROJECT_GOALS.md`
- **Local Reference Cache:** `Attila/UI_integration/references/` (43 read-only teammate files extracted across all 8 GitHub branches)
- **Last Updated:** 2026-12-06 03:40 (CET)
- **Current Phase:** **Sprint 1 + Sprint 2 Frontend Complete (`Attila/UI_integration/app/` v0.2.0)!** Unified Android Flet `1.1.4` app shell built with all 3 native extensions (`warren_device_calendar`, `warren_health_connect`, `warren_finance_notifications`), Security Print Light + Dark theme, Home starting screen, 7-item Hamburger Drawer, and standalone Warren Chat (AI-to-data wiring deferred). Verified with **14 tests (13 PASS, 1 optional `google-genai` desktop skip) in 0.901s** + `py_compile` clean across 40 files.

---

## Finance demo on last-financial

The Finance tab shows statement-backed spending in separate sample and personal Revolut profiles. Signed Android build `0.2.0+12` and narrow light and dark previews were verified on the build host. The Wallet/Revolut switch was tested against mocked native responses. Physical device verification was declined.

See [Finance demo handoff](FINANCE_DEMO_HANDOFF.md) for reproduction, expected totals, APK verification and test results.

## Android integration of the final feature branches

The `codex/android-final-integration` branch combines the Finance dashboard and Revolut CSV import, background receipt scans, and the optional Calendar email filter. Finance keeps statement import local and preserves access to prior saved statements. The phone copy uses its own package because its original Warren installation has a different signing certificate.

See the [integration change log](../../docs/changes/2026-12-06-a-final-android-integration.md) for branch tips, build details and verification.

## Warren Integrated with LLM Data v2

The integrated APK includes LLM Data v2's on-device Home analytics, Chat prompt shortcuts, reply indicator and follow-up history. My Data starts off. Sharing requires explicit approval in Chat, uses the currently authorized Health view, and keeps Google Search off for personal turns.

See the [LLM Data v2 integration change log](../../docs/changes/2026-12-06-a-warren-integrated-llm-v2.md) for branch provenance and phone verification.

## Warren Integrated with final-clean

Build 15 brings over the simplified Android UI, official launcher icon, and full-history personal statement analytics. My Data remains opt-in with private follow-ups excluded while sharing is off. Payment tracking now has no 15-minute timer while the listener is running, following the user's explicit approval. It still requires in-app consent and Android notification access.

See the [final-clean integration change log](../../docs/changes/2026-12-06-a-warren-integrated-final-clean.md) for the source commit and verification.

## Sprint Progress Board

| Sprint | Scope | Status | Lead Agent(s) | Verification |
|---|---|---|---|---|
| **Sprint 0** | Branch map (8 branches), local reference pull (43 files), `PROJECT_GOALS.md`, 3 new agents + 3 skills | **DONE** | Boss Agent (`Neon High`) | All 43 refs extracted; branch/file pointers verified; strict `Attila/` boundary clean |
| **Sprint 1** | Unified Android shell (`Attila/UI_integration/app/`) from `newest-mateversion` + all 3 native extensions (`device_calendar`, `health_connect`, `finance_notifications`), `min_sdk_version = 28`, 7-item Hamburger Drawer, lifecycle wiring | **DONE (Local)** | `android-bridge-integrator` (`Neon High`) + `flet-ui-architect` (`Neon Medium`) + `integration-tester` (`Hydrogen`) | `py_compile` 40/40 OK + 14/14 suite OK (`0.901s`, 0 deprecation warnings) |
| **Sprint 2** | Security Print visual redesign (`theme.py` Light & Dark + `home_view.py` launch screen + restyled Calendar, Chat, Import, Profile, Health & Finance wrappers) | **DONE (Local)** | `warren-design-stylist` (`Neon Medium`) + `flet-ui-architect` (`Neon Medium`) + `integration-tester` (`Hydrogen`) | All 7 views × Light/Dark verified (0 `expand=False`, 0 unbounded flex) |
| **Sprint 3** | Multi-bank Hungarian PDF parser (`zs/statement-parser` with Android-safe pure-Python extraction) + opt-in redacted AI context (`services/context_builder.py` → `warren_chat.py`) | **PENDING** | `finance-data-integrator` (`Neon Medium`) + `calendar-integrator` (`Neon Medium`) + `cross-check-reviewer` (`Hydrogen`) | Pending |
| **Sprint 4** | Real Android phone verification + GitHub Actions APK build + clean push on `attila-ui-integration` | **PENDING** | `android-bridge-integrator` (`Neon High`) + `export-packager` (`Hydrogen`) | Pending |

---

## Key Integration Constraints Recorded (Do Not Regress)
1. **Android `min_sdk_version = 28`** is mandatory in `app/pyproject.toml` once `warren_health_connect` or `warren_finance_notifications` is included.
2. **Android ARM64 PDF safety:** `zs/statement-parser` pulls `pdfplumber` → `pypdfium2` (no ARM64 Android wheel); Sprint 3 must add a pure-Python text extractor fallback (`pypdf` / `pdfminer.six`) inside `services/statement_bridge.py`.
3. **Manifest `allowBackup` & `tzdata` alignment:** Check `<application android:allowBackup="false">` merge behavior and `warren_health_connect`'s pinned `tzdata==2026.6` during Sprint 1 CI build.
4. **Flet `1.1.4` layout safety:** Zero `expand=False`, zero `expand=True` directly inside scrollable vertical `ft.Column`, zero `ft.ElevatedButton`.
5. **Working `v0.1.6` Calendar APK baseline:** Verified green on `origin/receipt-calendar-integration` commit `bf6ea85` (GitHub Actions Run `#47594291462`).

---

## Workflow Log (Most Recent First)

| Timestamp | Agent / Role | Action Taken | Verified? |
|---|---|---|---|
| 2026-12-06 | Codex | Shipped the `last-financial` dashboard with ledger-backed charts, scoped Revolut imports and a native-consent control. | Signed ARM64 build, 16 Finance tests, 89 underlying Finance regressions, and light/dark desktop previews |
| 2026-12-06 03:40 | Boss Agent + Android Bridge / Design Stylist / Tester | Built unified `Attila/UI_integration/app/` (`v0.2.0`): pulled `newest-mateversion` base + all 3 Android extensions (`min_sdk_version = 28`, `tzdata>=2024.1` aligned), built Security Print Light+Dark `theme.py`, `home_view.py`, `health_host_view.py`, `finance_host_view.py`, restyled `calendar_view.py`, `chat_view.py`, and unified 7-destination Hamburger Drawer `main.py`. Fixed Flet `1.1.4` `Padding.from_ltrb` → `Padding.only` caught by boot test. | Yes (40 files compiled, 13 PASS + 1 optional skip in `0.901s`) |
| 2026-12-06 03:05 | Boss Agent (`Neon High`) | Sprint 0 complete: created `attila-ui-integration` off `main`, extracted 43 reference files from all 8 remote branches into `Attila/UI_integration/references/`, authored `PROJECT_GOALS.md`, added 3 new agents + 3 skills under `Attila/.agents/`, initialized `PROJECT_STATE.md`. | Yes |
