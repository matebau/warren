# Health Connect handoff for the Flet host

The [Health Data view guide](HEALTH-DATA-VIEW.md) shows how to mount the reusable menu control, wire lifecycle, and supply the matching source cache. The isolated APK exposes it alongside the existing connector diagnostics. The host owner can mount the same control in their navigation.

This Android prototype uses synthetic records only. The existing [connector contract](CONNECTOR.md) documents the full return shape and the [Milestone 2 test report](MILESTONE-2-TEST.md) records the verified Android 15 phone run. The [standalone host example](examples/host_adapter.py) exercises the proposed async boundary and remains outside Attila's UI.

For the newer opt-in repository and foreground launch/resume example, see the [longitudinal handoff](LONGITUDINAL.md). The live-only example and its Milestone 3 evidence remain below.

## Package and call the connector

If the host build root is `Attila/user_interface/`, use these entries in its proposed `pyproject.toml` after both directories are available in the integration checkout. Flet resolves `dev_packages` relative to the build root, even if the packaged source directory is different. With Flet 1.1.4, `[project].dependencies` takes precedence over `requirements.txt` for this build, so carry the host's dependencies across. Attila's current requirements include Flet and `tzdata`.

```toml
[project]
name = "warren-host"
version = "0.1.0"
requires-python = ">=3.12,<3.13"
dependencies = ["flet==1.1.4", "tzdata>=2024.1", "warren-health-connect"]

[tool.flet.dev_packages]
warren-health-connect = "../../spikes/android_health_connect/extension"

[tool.flet.android]
min_sdk_version = 28
```

The host owner should configure its package entrypoint and include `Attila.shared` and the other host modules that its current imports require. For a known packaging baseline, use the existing `app/pyproject.toml` and build command in the [connector guide](CONNECTOR.md#build-and-regression-check). To package the separate example as its own synthetic app, place the snippet beside `examples/host_adapter.py`, use `../extension` as the development package path, choose a distinct Android application ID, and run `flet build apk --module-name host_adapter --arch arm64-v8a`. Apply the standalone app's no-internet setting to that demo and inspect its merged manifest before installing.

Inside `main(page)`, construct `HealthConnect()` once and keep it for that Flet page. The example uses these imports and async calls:

```python
from datetime import date

from warren_health_connect import HealthConnect, Metric
from warren_health_connect.contract import QueryResult

# Inside main(page)
provider = HealthConnect()
metrics = (Metric.STEPS, Metric.SLEEP, Metric.EXERCISE)

async def check_access(_event):
    states = await provider.metric_status(metrics)
    # Render each metric's access state in the page.

async def request_access(_event):
    # Bind this callback to an explicit user action.
    states = await provider.request_permissions(metrics)

async def read_fixture(_event):
    result: QueryResult = await provider.read(date(2026, 12, 2), date(2026, 12, 5), metrics)
    # Pass result to a renderer such as format_health() in the standalone example.
```

Use the connector's `QueryResult` through the proposed `AsyncHealthProvider` protocol. It already carries `[start, end)`, timezone, the query state, and each metric's status, daily values, source provenance and sessions. `None` renders as “No reading” and a measured zero renders as zero. Render overall query failures separately from per-metric states. A denied or failed Sleep result can coexist with usable Steps or Exercise. Status checks and reads do not request permissions. For display, the example converts sleep seconds to hours and native exercise seconds to minutes while retaining original seconds and source labels.

From `spikes/android_health_connect/` on PowerShell, with Python 3.12 and Flet 1.1.4 available:

```powershell
$env:PYTHONPATH = (Resolve-Path extension/src).Path
python -B -m unittest discover -s tests -v
```

These tests use contract fixtures and mocked calls. Actual provider access requires the packaged native Android app on a compatible device. A desktop session or mocked result cannot validate that access.

## Decisions for the host owner

At `main` commit [`d4e3679`](https://github.com/matebau/warren/commit/d4e3679a876a2d2b03005a086467101340a03a6e), Attila's synchronous `HealthProvider` returns `DailyHealthMetrics`, which defaults Steps and Sleep to zero and lacks exercise, provenance, and per-metric status. `CsvHealthAdapter` uses an inclusive end date. `AppState.reload_data()` also defaults missing day values to zero. A drop-in adapter through that path would lose meaning.

- Add an async health refresh on the page and let the view receive `QueryResult` or a lossless host projection. Keep the synchronous CSV demo as its own path until the host contract is updated. Await the read from an async event handler.
- If a shared daily model is needed, make readings nullable, carry the query window and timezone, add native exercise duration and per-metric status, and keep source provenance. Update the view and state fallbacks to preserve missingness. Exercise duration has a different meaning from active minutes or workout count.
- Adopt end-exclusive bounds in the async path. Convert a caller's inclusive legacy end by adding one day only when the resulting window still consists of complete device-local days. Omit both bounds for the connector's previous-seven-days default. Leave resting heart rate and physiological stress unset. Calendar stress measures schedule load and stays separate.

## Sleep and analytics

For elapsed Sleep features, use `HistoryView.sleep_features`. The primary date attribution is the session's local end date, including naps. Elapsed calendar overlap is a separate field. Both come from the same authorized source-scoped records and can include time awake. A downstream consumer should use an authorized fresh view and invalidate stored inferences after revocation, source changes or disconnect. [Feature API and coverage](SLEEP-FEATURES.md)

Use native daily Sleep duration as the daily total. It splits eligible sleep at local midnight and may exclude recorded awake stages. Raw elapsed time covers the session's full start-to-end interval. Sessions can overlap across providers, so summing their elapsed times can double count sleep. A previous night can span two dates. A future wake-day feature needs an explicit rule for attributing eligible sleep across midnight and should have its own label. For pre-purchase prediction, use only complete prior local days and data available at the time of the purchase. Retrospective backfills do not establish what was known then. The raw-session scan looks back seven additional days for overlapping starts. The provider's default history grant can restrict older data. [Measurement semantics and limits](CONNECTOR.md#measurement-semantics)

## Demo seeder source

For the synthetic demo, make source selection and storage consent explicit in the host. A source change must select its own coordinator and cache. Use this configuration inside the Android Flet page:

```python
from os import environ
from pathlib import Path

from warren_health_connect import HealthConnect, SourceMode
from warren_health_connect.longitudinal import HistoryRepository, LongitudinalHealth

connector = HealthConnect()
mode = SourceMode.DEMO_SEEDER
repository = HistoryRepository.for_source(Path(environ["FLET_APP_STORAGE_DATA"]), mode)
history = LongitudinalHealth(connector, repository, source_mode=mode)
```

Warren queries only `com.warren.demoseeder` in this mode and stores daily values in `demo-seeder-history-v1.sqlite3`. Use the usual user-triggered per-metric grants, separate extended-history grant and separate `history.initialize()` storage consent. For live sessions, pass `source_mode=mode` to `connector.read(...)`. To switch back, select `SourceMode.TOOLBOX`, whose origin is `androidx.health.connect.client.devtool` and cache is `toolbox-history-v1.sqlite3`. The legacy `toolbox_only=True` history path remains supported. Use the selected source both for cached and live demo reads. Keep the fixture's December 5 19:00 cutoff visible in the host, including on December 6. The tested provider omitted morning portions of some overnight sessions from daily Sleep totals. Preserve missingness and use the scoped live interface to display session timing. [Native comparison](MILESTONE-5-TEST.md#reference-and-provider-results)

Attila's host needs the Flet extension packaging and async integration described above to display this source. The isolated Warren harness demonstrates that configuration. The writer is a separate developer APK and the combined host should keep Warren's existing read-only permissions. [Seeder instructions](DEMO-SEEDER.md)

## Release boundary and verification

The live-only example uses the three metric read permissions and keeps results in memory. The verified standalone APK has no internet permission and disables backup. Before enabling the connector in a host, audit the merged manifest, backup, logs, telemetry, data flows, and whether Flet executes locally or across a network. The optional synthetic SQLite workflow has separate consent and retention rules. Production eligibility for Warren's financial-behavior use of Health Connect remains unconfirmed and is a release gate. [Connector release gate](CONNECTOR.md#production-release-gate)

Milestone 3 passed 34 Python tests, including five new example tests. The bridge is unchanged. The APK build and physical Android 15 checks belong to Milestone 2 and were not rerun. Android 13 remains untested. [Milestone 2 device evidence](MILESTONE-2-TEST.md)
