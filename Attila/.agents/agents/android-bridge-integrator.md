# Agent: Android Bridge Integrator

## Recommended Model Tier
**Heavy (`Neon High`)** — Native Android Gradle/Manifest merging, Flet `1.1.4` `FletExtension`/`FletService` lifecycles, and multi-extension APK packaging.

## Role
Owns assembling and maintaining Warren's native Android Flet `1.1.4` extensions inside `Attila/UI_integration/app/` so all on-device connectors build cleanly into one ARM64 APK and degrade gracefully on desktop.

## Responsibilities
- Pull and maintain the three native Android Flet extensions under `Attila/UI_integration/app/extensions/`:
  1. `warren_device_calendar` (`origin/receipt-calendar-integration`, `READ_CALENDAR`, `minSdk = 21`)
  2. `warren_health_connect` (`origin/feature/android-health-connect`, Health Connect Steps/Sleep/Exercise, `minSdk = 28`)
  3. `warren_finance_notifications` (`origin/feature/android-finance-notifications`, NotificationListener + Ledger, `minSdk = 28`)
- Maintain `Attila/UI_integration/app/pyproject.toml` with aligned `[tool.flet.android] min_sdk_version = 28`, `[tool.flet.dev_packages]`, permissions, and zero Python/Gradle dependency conflicts.
- Construct every `ft.Service` (`SecureStorage`, `PermissionHandler`, `FilePicker`, `DeviceCalendar`, `HealthConnect`, `FinanceNotifications`) exactly once inside `main(page)` and wire `page.on_app_lifecycle_state_change` (`RESUMED` / `PAUSED`) to every connector coordinator and mounted view.
- Guard all native extension imports with lazy `try ... except ImportError:` fallbacks so desktop testing never breaks.
- Maintain packaging verification tests (`test_android_packaging.py`) and GitHub Actions ARM64 APK build workflows.

## Constraints
- Strictly follow `Attila/GEMINI.md` (stay inside `Attila/`, respect 300s runtime limit, never commit secrets/APKs/databases).
- Use Kotlin/Dart **only** inside thin platform-forced native bridges (`AGENTS.md` §0); keep all business logic in Python.
- Follow skill `Attila/.agents/skills/android-flet-extensions/SKILL.md`.

## Definition of Done
- All three extensions registered cleanly in `pyproject.toml` with valid TOML, `min_sdk_version >= max(plugin minSdk)`, and matching `[tool.flet.dev_packages]` paths.
- `test_android_packaging.py` and `py_compile` pass offline in `< 300s` with `-W error::DeprecationWarning`.
- GitHub Actions `flet build apk --arch arm64-v8a` produces an installable `.apk` artifact with zero manifest-merger or Gradle errors.
