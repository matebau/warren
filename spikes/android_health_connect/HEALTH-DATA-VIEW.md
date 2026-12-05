# Mount the Health Data screen

Health Data is an importable Flet 1.1.4 screen for the approved synthetic Android profile. The host owns the page, theme, menu, navigation and foreground lifecycle. The screen uses the host's read-only connector and local history coordinator.

## Host setup

Package the local `warren-health-connect` extension with Flet 1.1.4. Keep the extension's pinned `tzdata` dependency so Python can resolve the device's time zone. See [Flet packaging configuration](HANDOFF.md#package-and-call-the-connector).

Inside the host's `main(page)`, construct one `HealthConnect` service. Flet registers the service when it is constructed in the active page context. Use the same connector on subsequent visits.

```python
from datetime import datetime
from os import environ
from pathlib import Path
from zoneinfo import ZoneInfo

import flet as ft
from warren_health_connect import HealthConnect, SourceMode
from warren_health_connect.health_view import FixtureCoverage, create_health_view
from warren_health_connect.longitudinal import HistoryRepository, LongitudinalHealth

def create_health_menu(page: ft.Page):
    # Call once from the host's main(page), in the active page context.
    connector = HealthConnect()
    mode = SourceMode.DEMO_SEEDER
    storage = Path(environ["FLET_APP_STORAGE_DATA"])
    repository = HistoryRepository.for_source(storage, mode)
    history = LongitudinalHealth(connector, repository, source_mode=mode)
    fixture = FixtureCoverage(datetime(2026, 12, 5, 19, tzinfo=ZoneInfo("Europe/Budapest")))
    slot = ft.Column(expand=True)
    health_view = None

    async def close_health():
        nonlocal health_view
        if health_view is not None:
            health_view.dispose()
            health_view = None
        slot.controls[:] = [menu_item]
        slot.update()

    async def open_health(_event):
        nonlocal health_view
        if health_view is not None:
            return
        health_view = create_health_view(
            page, connector, history, source_mode=mode, fixture=fixture, on_back=close_health,
        )
        slot.controls[:] = [health_view.control]
        slot.update()
        await health_view.mount()

    async def resume_health():
        opened = health_view
        if opened is None:
            await history.on_resume()
            return
        await opened.resume()
        if health_view is opened and not opened.operation_pending:
            await history.on_resume()
            if health_view is opened:
                await opened.resume()

    def pause_health():
        if health_view is not None:
            health_view.pause()
        history.on_pause()

    menu_item = ft.TextButton("Health Data", on_click=open_health)
    slot.controls.append(menu_item)
    return slot, resume_health, pause_health, close_health
```

Mount the returned `slot` in the host's layout. Wire the callbacks into the host's existing app lifecycle for the active source.

- On application start or foreground resume, let the host schedule `history.on_resume()` once. If Health Data is open, recheck its local view on resume and again after that import. When `operation_pending` is true, the screen already owns a user action and will recheck when it completes. The host can run the same history refresh while its menu is visible.
- On pause, call `health_view.pause()` synchronously if the screen is mounted, then call `history.on_pause()` once from the host. The view clears readings while paused.
- Before removing the screen, call `health_view.dispose()`. This suppresses late screen updates while leaving the shared coordinator available to the rest of the app. Reopening creates a view handle and reuses the service and coordinator.
- Treat the source as immutable for each view handle. For an explicitly configured synthetic source change, dispose the old handle and mount a fresh one with the matching coordinator and cache.

Use the isolated Warren spike's **Health Data** menu item to exercise the same reusable screen. The host owner can mount the menu item in their own layout.

## First use and coverage

Health Data reports provider status, per-metric grants, older-history access and cache consent. **Request basic access** asks for the selected Steps, Sleep and Exercise read grants. **Enable older history** requests the separate grant for older provider records. **Enable local synthetic cache** records local storage consent. Mounting, resuming and selecting dates leave Android permission prompts to these explicit actions.

Basic access starts up to 30 days before the first Health Connect grant. Warren uses a conservative complete-day boundary, so an initial basic read can show 29 or fewer completed dates. Derived Sleep also needs preceding session starts, which can leave more dates limited. Older history permits earlier provider reads. Warren retains at most 90 completed local dates.

The dashboard opens at **Last 7 days**. **Last 30 days**, **Last 90 days**, and an inclusive **Custom** date range project the authorized cache. The internal end date is exclusive. Earlier inaccessible dates remain visible as coverage gaps. A missing reading and a measured zero display differently. The current local date lies outside the range. The demo's December 5, 2026 readings remain marked partial after midnight because the fixture ends at 19:00 Budapest time.

Use **Refresh** to acquire fresh local readings. **Disconnect local cache** asks for confirmation, then clears and disables the selected app-private cache. Android grants and the Health Connect records remain on the device.

## Source and Sleep fields

`SourceMode.DEMO_SEEDER` reads only `com.warren.demoseeder` and uses `demo-seeder-history-v1.sqlite3`. `SourceMode.TOOLBOX` reads only `androidx.health.connect.client.devtool` and uses `toolbox-history-v1.sqlite3`. Each database carries its own local consent. For Toolbox, omit the demo `fixture` metadata.

The Sleep screen defaults to **Sleep sessions ending that day**. It shows elapsed duration for completed sessions attributed to the device-local end date, including naps. Recorded intervals can include time awake. The corrected calendar-day overlap and the original native daily aggregate are separate measures. For analytics, use `(await history.get_history()).sleep_features`. Preserve null and coverage states, and invalidate dependent results after revocation, source changes, timezone changes or disconnect. [Sleep feature contract](SLEEP-FEATURES.md)

## Android release checks

Use the approved synthetic profile and a packaged local Android app. Inspect the host APK's merged manifest for the three per-metric read permissions and the separate Health Connect history read permission. Verify backup is disabled and the synthetic host declares no Internet, write, or background-health permission. The existing app-private SQLite cache is unencrypted. Keep the packaged Flet runtime, native reads, cache and derived data local. The host must review data flows, logs, telemetry and production policy before wider use. [Connector release gate](CONNECTOR.md#production-release-gate)
