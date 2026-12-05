# Android Health Connect connector

Warren's Python/Flet prototype imports Steps, Sleep sessions, and Exercise sessions on demand from the device's Health Connect provider. The extension stays at `extension/` beside the standalone test harness. It uses Flet 1.1.4 and AndroidX Health Connect 1.1.0.

For optional older-data access and SQLite acquisition, see the [longitudinal API and test procedure](LONGITUDINAL.md). The live contract below still describes `read()` and the legacy Steps methods.

## Use in a Flet host

Add `warren-health-connect` and `flet==1.1.4` to the host app's project dependencies and map `warren-health-connect` to the extension directory relative to the app's `pyproject.toml`. Use the example in `app/pyproject.toml`. This extension's Android manifest supplies `android.permission.health.READ_STEPS`, `android.permission.health.READ_SLEEP`, and `android.permission.health.READ_EXERCISE`, the provider query and both rationale entry points. Build an Android APK so Flet packages the Dart and Kotlin bridge. The standalone host removes internet access and disables app backup. A future host must audit its own merged manifest and privacy behavior before integrating the connector.

Create the service in a Flet page callback and retain it for the page lifetime. Wire each permission request to an explicit user action. A read can succeed for some metrics while others are denied.

```python
from datetime import date

from warren_health_connect import HealthConnect, Metric

connector = HealthConnect()

async def grant_sleep(_event):
    return await connector.request_permissions((Metric.SLEEP,))

async def read_selected(_event):
    return await connector.read(
        date(2026, 12, 2), date(2026, 12, 5), (Metric.STEPS, Metric.SLEEP)
    )
```

`metric_status(metrics)` and `request_permissions(metrics)` return a mapping from metric to `ready`, `denied`, `unavailable`, `update_required`, or `error`. The request asks the OS for grants missing from the selected set. `read()` performs no permission request. `status()`, `request_steps()`, and `read_daily_steps()` retain the original Steps-only return shape, including `days[].steps` on successful or empty reads.

## Return contract

Dates are start-inclusive and end-exclusive. Provide both dates or omit both to use the previous seven complete device-local days. The connector accepts one to 30 days ending at or before today's local midnight. Python rejects malformed arguments with `ValueError`. Native validation rejects an otherwise well-formed range that includes an incomplete day. The provider separately limits how far back a grant can read, generally to 30 days before the first approval by default. A valid connector query can still hit that limit, and the prototype requests no additional history permission. [Health Connect history and pagination](https://developer.android.com/health-and-fitness/health-connect/read-data)

`QueryResult` contains `schema_version`, `status`, `timezone`, the query dates, and a mapping of the requested metrics. Query status `ok` means the metric-level results are available. Query-level failures `invalid_input`, `unavailable`, `update_required`, and `error` have no bounds or readings. Metric status `ok` means a daily value or session is present. `empty` returns a complete series of nulls. `denied`, `unavailable`, `update_required`, and `error` carry no daily values or sessions. The service rechecks grants when reading and drops results for a metric revoked during a multi-metric query.

Daily values are chronological with one entry per local calendar day. `null` means a missing aggregate. `0` is a numeric result. A day's `sources` lists source package names returned by AndroidX for that metric and window. An empty source list means the provider supplied no provenance for that value. Session types include `start` and `end` as aware datetimes decoded from ISO 8601 UTC strings, whole elapsed `duration_seconds`, `source` as a package name, and the Android exercise type integer or `null` for Sleep.

Example wire response for an illustrative synthetic query:

```json
{
  "schema_version": 1,
  "status": "ok",
  "timezone": "Europe/Budapest",
  "start_date": "2025-03-30",
  "end_date": "2025-03-31",
  "metrics": {
    "steps": {"status": "empty", "unit": "steps", "days": [{"date": "2025-03-30", "value": null, "sources": []}], "sessions": []},
    "sleep": {"status": "denied", "unit": "seconds", "days": [], "sessions": []},
    "exercise": {
      "status": "ok", "unit": "seconds",
      "days": [{"date": "2025-03-30", "value": 900, "sources": ["example.synthetic"]}],
      "sessions": [{"start": "2025-03-30T10:00:00Z", "end": "2025-03-30T10:15:00Z", "duration_seconds": 900, "source": "example.synthetic", "exercise_type": 56}]
    }
  }
}
```

## Measurement semantics

The Kotlin bridge converts each midnight independently in a single snapshot of the device timezone. It asks AndroidX for `StepsRecord.COUNT_TOTAL`, `SleepSessionRecord.SLEEP_DURATION_TOTAL`, or `ExerciseSessionRecord.EXERCISE_DURATION_TOTAL` over each day. Thus calendar days can have 23 or 25 elapsed hours. The provider clips and aggregates eligible intervals with its own source-priority rules. On Android 15, sleep duration excludes explicitly recorded awake stages and exercise duration excludes recorded pause/rest intervals. A stage-free synthetic sleep result reflects eligible session time. The raw session's elapsed duration can differ from its contribution to the daily native total. [Native aggregation](https://developer.android.com/health-and-fitness/health-connect/aggregate-data) · [Android 15 Health Connect source](https://android.googlesource.com/platform/packages/modules/HealthFitness/+/refs/tags/android-15.0.0_r36/)

Android 15's raw read selects interval records by start time. The bridge looks back seven additional local days for session starts, then keeps only sessions whose start is before the query end and whose end is after the query start. Earlier-starting long sessions may appear in the provider's daily totals without appearing in the session list. Pagination follows the provider token and deduplicates by provider record ID in memory. The public session list contains original, unclipped intervals once per provider ID. Distinct overlapping records can both appear, including entries from different sources or entries with identical public fields. Daily totals come from the provider. The bridge omits titles, notes, stages, routes and IDs from the Python result. [Android 15 raw query source](https://android.googlesource.com/platform/packages/modules/HealthFitness/+/refs/tags/android-15.0.0_r36/service/java/com/android/server/healthconnect/storage/datatypehelpers/RecordHelper.java)

## Build and regression check

On the Windows build host, use Python 3.12, JDK 17, Flutter 3.47.9 and Android SDK 36. From `app/`, run `flet build apk --arch arm64-v8a --no-android-splash --yes -v`. If the generated Windows runner causes a plugin symlink error, rename `build/flutter/windows` and retry the same Flet command. Verify `build/apk/warren-health-connect-spike.apk` with `apksigner verify`, `aapt dump badging` and `aapt dump permissions`, then install via `adb -s <device> install -r <apk>` when upgrading a verified copy with the same signer. One physical phone should be selected explicitly.

From the spike directory, set `PYTHONPATH` to `extension/src` and run `python -B -m unittest discover -s tests -v` in an environment with Flet installed. In the generated `app/build/flutter/android` project, run `gradlew.bat :warren_health_connect:testReleaseUnitTest` for the Kotlin pagination and device-local date tests. The standalone app's **Check synthetic fixtures** action reads twice, compares only the prescribed synthetic results, and checks Sleep clipped to the second day of the overnight fixture. **Read legacy Steps** uses the original relative seven-day method on the date of the original run. See the [separate Milestone 2 test report](MILESTONE-2-TEST.md) for the actual verification.

On Android 13 the Health Connect provider must be installed separately, and the extension declares the legacy rationale intent and queries the provider package. On Android 14 and later the provider is part of the system, with a separate rationale alias protected by Android's permission. Android 13 was reviewed against the documentation and did not have a physical test device in this run. [Provider setup and rationale declaration](https://developer.android.com/health-and-fitness/health-connect/get-started#show-your-apps-privacy-policy-dialog)

## Production release gate

This feature remains an optional prototype for synthetic local data. Warren's proposed use of health data to understand financial behavior has not been confirmed eligible. Before enabling real-user collection, confirm that the intended feature is an approved use and document why each metric and the history permission are necessary. Review consent, disclosure, retention, privacy protections, and the Play Console health app and permission declarations. Local processing and an Android grant do not establish Play eligibility. [Google Play approved uses and sensitive-data requirements](https://support.google.com/googleplay/android-developer/answer/16558241) · [Android health permission guidance](https://support.google.com/googleplay/android-developer/answer/12991134)
