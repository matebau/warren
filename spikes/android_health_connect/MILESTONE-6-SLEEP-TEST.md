# Milestone 6 Sleep verification

The canonical demo asset is unchanged. The Python suite derives values from its offset-aware records and compares all 90 dates in three windows to a separate event-sweep implementation. The coordinator tests use a temporary SQLite database and synthetic provider responses. They cover boundary-limited basic coverage, native aggregate compatibility, v1 migration and restart, chunk joins, source isolation, read failure, deletion through reconciliation, Sleep revocation during a read, history revocation, retention pruning and timezone changes.

From `spikes/android_health_connect/`, set `PYTHONPATH` to the absolute `extension/src` path and run `python -B -m unittest discover -s tests -v` in the Flet 1.1.4 Python 3.12 environment. The phase A suite passed 90 tests. The connector passed 12 JVM tests using `gradlew.bat :warren_health_connect:testReleaseUnitTest --offline --console=plain` with the [existing Kotlin runner setup](MILESTONE-2-TEST.md#commands).

| Date | Previous native aggregate (s) | Corrected calendar overlap (s) | Wake-date elapsed duration (s) |
|---|---:|---:|---:|
| Oct 19 | empty | 24,360 | 26,520 |
| Oct 25 | 32,400 | 32,400 | 27,240 |
| Nov 16 | 3,960 | 27,660 | 28,680 |
| Nov 20 | empty | 27,000 | 27,540 |

The native column is the [Milestone 5 physical baseline](MILESTONE-5-TEST.md#reference-and-provider-results). Corrected columns are canonical elapsed references. The October 25 session ran from 02:50 +02:00 to 09:24 +01:00 across the DST transition. The calendar-overlap total includes a second session that began after 22:00 that evening. [Feature API and limitations](SLEEP-FEATURES.md)

The [Milestone 6 physical retest](MILESTONE-6-UI-TEST.md#physical-sleep-correction) records the observed values from the standalone Phase A build.
