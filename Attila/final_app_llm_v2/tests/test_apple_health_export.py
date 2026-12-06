"""Apple Health export import: streaming parser, local store, connector and host controls."""

import asyncio
import json
import sys
import tempfile
import unittest
import zipfile
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import flet as ft


APP_ROOT = Path(__file__).resolve().parents[1]
HEALTH_SRC = APP_ROOT / "extensions" / "warren_health_connect" / "src"
for _path in (str(APP_ROOT), str(HEALTH_SRC)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from warren_health_connect.apple_export import (  # noqa: E402
    WORKOUT_ACTIVITY_TYPES, AppleHealthExportError, parse_apple_health_export,
)
from warren_health_connect.apple_export_store import (  # noqa: E402
    EXPORT_STORE_FILE, AppleHealthExportConnector, AppleHealthExportStore, import_apple_health_export,
)
from warren_health_connect.contract import Metric, SourceMode  # noqa: E402
from warren_health_connect.health_view_model import preset_range, project_history  # noqa: E402
from warren_health_connect.history_store import HistoryRepository  # noqa: E402
from warren_health_connect.longitudinal import LongitudinalHealth  # noqa: E402
from llm_analytics.readers import load_health_days  # noqa: E402


TZ = "Europe/Budapest"
ZONE = ZoneInfo(TZ)
TODAY = date(2026, 12, 6)
NOW = datetime(2026, 12, 6, 8, 0, tzinfo=UTC)
HOUR = 3600
ORIGIN = "com.apple.health.export"

# Like real exports: an internal DTD subset. The last ATTLIST is invalid on purpose
# (some iOS versions shipped a DTD that expat rejects); the parser must skip it.
HEADER = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE HealthData [
<!-- HealthKit Export Version: 14 -->
<!ELEMENT HealthData (ExportDate,Me,(Record|Correlation|Workout|ActivitySummary)*)>
<!ATTLIST HealthData
  locale CDATA #REQUIRED
>
<!ELEMENT ExportDate EMPTY>
<!ATTLIST ExportDate
  value CDATA #REQUIRED
>
<!ELEMENT Record ((MetadataEntry|HeartRateVariabilityMetadataList)*)>
<!ATTLIST Record
  type          CDATA #REQUIRED
  unit          CDATA #IMPLIED
  value         CDATA #IMPLIED
>
<!ATTLIST Workout
  1broken CDATA [x] #WRONG
>
]>
<HealthData locale="en_US">
 <ExportDate value="2026-12-05 10:00:00 +0100"/>
 <Me HKCharacteristicTypeIdentifierBiologicalSex="HKBiologicalSexNotSet"/>
"""

PHONE, WATCH = "Zsolt’s iPhone", "Zsolt’s Apple Watch"


def _steps(source, start, end, value):
    return (f' <Record type="HKQuantityTypeIdentifierStepCount" sourceName="{source}" unit="count" '
            f'creationDate="{end}" startDate="{start}" endDate="{end}" value="{value}"/>\n')


def _sleep(source, start, end, kind):
    return (f' <Record type="HKCategoryTypeIdentifierSleepAnalysis" sourceName="{source}" '
            f'startDate="{start}" endDate="{end}" value="HKCategoryValueSleepAnalysis{kind}"/>\n')


def _workout(kind, start, end, source=WATCH):
    return (f' <Workout workoutActivityType="HKWorkoutActivityType{kind}" duration="1" durationUnit="min" '
            f'sourceName="{source}" startDate="{start}" endDate="{end}">\n'
            f'  <MetadataEntry key="HKIndoorWorkout" value="0"/>\n'
            f'  <WorkoutStatistics type="HKQuantityTypeIdentifierActiveEnergyBurned" sum="1"/>\n'
            f' </Workout>\n')


BODY = "".join([
    # Dec 1: iPhone and Watch both count the same walks -> keep the larger source total.
    _steps(PHONE, "2026-12-01 08:00:00 +0100", "2026-12-01 09:00:00 +0100", 3000),
    _steps(PHONE, "2026-12-01 18:00:00 +0100", "2026-12-01 18:30:00 +0100", 1000),
    _steps(WATCH, "2026-12-01 08:00:00 +0100", "2026-12-01 09:00:00 +0100", 3200),
    _steps(WATCH, "2026-12-01 18:00:00 +0100", "2026-12-01 18:30:00 +0100", 1200),
    # Crosses local midnight: split 50/50 by time.
    _steps(PHONE, "2026-12-02 23:30:00 +0100", "2026-12-03 00:30:00 +0100", 600),
    _steps(PHONE, "2026-12-03 10:00:00 +0100", "2026-12-03 11:00:00 +0100", 1000),
    # DST end day (25 hours) and older than 90 days.
    _steps(PHONE, "2026-10-25 12:00:00 +0100", "2026-10-25 13:00:00 +0100", 2500),
    _steps(PHONE, "2026-08-01 12:00:00 +0200", "2026-08-01 13:00:00 +0200", 5000),
    # Other record types with nested children are scanned and ignored.
    ' <Record type="HKQuantityTypeIdentifierHeartRate" sourceName="W" unit="count/min" '
    'startDate="2026-12-01 08:00:00 +0100" endDate="2026-12-01 08:00:00 +0100" value="70">\n'
    '  <MetadataEntry key="HKMetadataKeyHeartRateMotionContext" value="0"/>\n </Record>\n',
    # A nested Record (correlations repeat top-level records) is not counted.
    ' <Correlation type="HKCorrelationTypeIdentifierFood" startDate="2026-12-01 08:00:00 +0100" '
    'endDate="2026-12-01 09:00:00 +0100">\n'
    + "  " + _steps(PHONE, "2026-12-01 08:00:00 +0100", "2026-12-01 09:00:00 +0100", 99999).lstrip()
    + ' </Correlation>\n',
    # Night ending Dec 1: Watch stages + overlapping iPhone sleep; InBed and Awake ignored.
    _sleep(PHONE, "2026-11-30 22:30:00 +0100", "2026-12-01 07:00:00 +0100", "InBed"),
    _sleep(WATCH, "2026-11-30 23:00:00 +0100", "2026-12-01 03:00:00 +0100", "AsleepCore"),
    _sleep(WATCH, "2026-12-01 03:00:00 +0100", "2026-12-01 03:10:00 +0100", "Awake"),
    _sleep(WATCH, "2026-12-01 03:10:00 +0100", "2026-12-01 06:30:00 +0100", "AsleepDeep"),
    _sleep(PHONE, "2026-11-30 23:30:00 +0100", "2026-12-01 06:00:00 +0100", "AsleepUnspecified"),
    # Night ending Dec 3 with a 60-minute gap: two sessions.
    _sleep(WATCH, "2026-12-02 22:00:00 +0100", "2026-12-03 01:00:00 +0100", "AsleepREM"),
    _sleep(WATCH, "2026-12-03 02:00:00 +0100", "2026-12-03 06:00:00 +0100", "Asleep"),
    # DST night: 23:00 CEST -> 07:00 CET is nine real hours.
    _sleep(WATCH, "2026-10-24 23:00:00 +0200", "2026-10-25 07:00:00 +0100", "AsleepCore"),
    _sleep(WATCH, "2026-08-01 23:00:00 +0200", "2026-08-02 07:00:00 +0200", "AsleepCore"),
    # Workouts: one crosses midnight, one overlaps it, one has an unknown type, one is old.
    _workout("Running", "2026-12-02 23:30:00 +0100", "2026-12-03 00:30:00 +0100"),
    _workout("FunctionalStrengthTraining", "2026-12-03 00:00:00 +0100", "2026-12-03 00:15:00 +0100", PHONE),
    _workout("FutureSport", "2026-11-20 10:00:00 +0100", "2026-11-20 10:45:00 +0100"),
    _workout("Yoga", "2026-06-01 10:00:00 +0200", "2026-06-01 11:00:00 +0200"),
])
EXPORT_XML = HEADER + BODY + "</HealthData>\n"
# ExportDate and Me, plus every top-level element of the body.
TOP_LEVEL = 2 + sum(1 for line in BODY.splitlines() if line.startswith(" <") and not line.startswith(" </"))


def _write_zip(folder: Path, member="apple_health_export/exportálás.xml", xml=EXPORT_XML) -> Path:
    path = folder / "export.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("apple_health_export/export_cda.xml", "<ClinicalDocument>" + "x" * 50 + "</ClinicalDocument>")
        archive.writestr("apple_health_export/workout-routes/route_1.gpx", "<gpx/>")
        archive.writestr(member, xml)
    return path


def _midnight(day: date) -> datetime:
    return datetime(day.year, day.month, day.day, tzinfo=ZONE).astimezone(UTC)


def _run(coro):
    return asyncio.run(coro)


class TestParser(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.folder = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def _parse(self, path, **kwargs):
        return parse_apple_health_export(path, timezone=TZ, today=TODAY, **kwargs)

    def test_xml_parse_dedupe_sleep_union_and_workouts(self):
        xml = self.folder / "export.xml"
        xml.write_text(EXPORT_XML, encoding="utf-8")
        progress = []
        parsed = self._parse(xml, on_progress=progress.append)

        self.assertEqual(parsed.steps[date(2026, 12, 1)], 4400)  # max source, not 8400
        self.assertEqual(parsed.steps[date(2026, 12, 2)], 300)
        self.assertEqual(parsed.steps[date(2026, 12, 3)], 1300)
        self.assertEqual(parsed.steps[date(2026, 10, 25)], 2500)
        self.assertNotIn(date(2026, 8, 1), parsed.steps)

        self.assertEqual(parsed.sleep[date(2026, 11, 30)], 1 * HOUR)
        self.assertEqual(parsed.sleep[date(2026, 12, 1)], int(6.5 * HOUR))  # union 23:00-06:30
        self.assertEqual(parsed.sleep[date(2026, 12, 2)], 2 * HOUR)
        self.assertEqual(parsed.sleep[date(2026, 12, 3)], 5 * HOUR)
        self.assertEqual(parsed.sleep[date(2026, 10, 24)], 1 * HOUR)
        self.assertEqual(parsed.sleep[date(2026, 10, 25)], 8 * HOUR)  # DST: 00:00 CEST -> 07:00 CET
        self.assertNotIn(date(2026, 8, 2), parsed.sleep)

        sessions = [(s.start, s.end) for s in parsed.sleep_sessions]
        self.assertIn((_midnight(date(2026, 12, 1)) - timedelta(hours=1),
                       _midnight(date(2026, 12, 1)) + timedelta(hours=6.5)), sessions)
        dec3 = [s for s in parsed.sleep_sessions if s.end.astimezone(ZONE).date() == date(2026, 12, 3)]
        self.assertEqual([(s.end - s.start).total_seconds() for s in dec3], [3 * HOUR, 4 * HOUR])
        dst = [s for s in parsed.sleep_sessions if s.end.astimezone(ZONE).date() == date(2026, 10, 25)]
        self.assertEqual([(s.end - s.start).total_seconds() for s in dst], [9 * HOUR])

        self.assertEqual(parsed.exercise[date(2026, 12, 2)], 1800)
        self.assertEqual(parsed.exercise[date(2026, 12, 3)], 1800)  # overlapping workout not double counted
        self.assertEqual(parsed.exercise[date(2026, 11, 20)], 2700)
        self.assertEqual([w.exercise_type for w in parsed.workouts], [3000, 37, 20])
        self.assertEqual(WORKOUT_ACTIVITY_TYPES["Running"], 37)
        self.assertEqual(WORKOUT_ACTIVITY_TYPES["HighIntensityIntervalTraining"], 63)

        self.assertEqual(parsed.exported_at, datetime(2026, 12, 5, 9, 0, tzinfo=UTC))
        self.assertEqual(parsed.records_scanned, TOP_LEVEL)
        self.assertEqual(progress[-1], TOP_LEVEL)
        summary = parsed.summary
        self.assertEqual((summary.first_day, summary.last_day), (date(2026, 10, 24), date(2026, 12, 3)))
        self.assertEqual(summary.workouts, 3)

    def test_zip_with_localized_name_matches_xml(self):
        xml = self.folder / "export.xml"
        xml.write_text(EXPORT_XML, encoding="utf-8")
        from_zip = self._parse(_write_zip(self.folder))
        from_xml = self._parse(xml)
        self.assertEqual(from_zip.xml_name, "apple_health_export/exportálás.xml")
        self.assertEqual((from_zip.steps, from_zip.sleep, from_zip.exercise),
                         (from_xml.steps, from_xml.sleep, from_xml.exercise))
        self.assertEqual(from_zip.sleep_sessions, from_xml.sleep_sessions)

    def test_retention_follows_injected_today(self):
        parsed = parse_apple_health_export(_write_zip(self.folder), timezone=TZ, today=date(2026, 8, 5))
        self.assertEqual(parsed.steps, {date(2026, 8, 1): 5000})
        self.assertIn(date(2026, 8, 2), parsed.sleep)
        self.assertEqual([w.exercise_type for w in parsed.workouts], [57])

    def test_errors(self):
        junk = self.folder / "notes.zip"
        junk.write_bytes(b"\x00\x01binary")
        cases = {"not_export": junk}
        empty_zip = self.folder / "empty.zip"
        with zipfile.ZipFile(empty_zip, "w") as archive:
            archive.writestr("apple_health_export/export_cda.xml", "<x/>")
        cases["no_health_xml"] = empty_zip
        old = self.folder / "old.xml"
        old.write_text(HEADER + _steps(PHONE, "2025-01-01 10:00:00 +0100", "2025-01-01 11:00:00 +0100", 5)
                       + "</HealthData>", encoding="utf-8")
        cases["no_recent_data"] = old
        broken = self.folder / "broken.xml"
        broken.write_text(HEADER + BODY[:300], encoding="utf-8")
        cases["malformed"] = broken
        other = self.folder / "other.xml"
        other.write_text("<?xml version='1.0'?><rss><item/></rss>", encoding="utf-8")
        cases["no_health_xml"] = other
        for code, path in cases.items():
            with self.subTest(code=code), self.assertRaises(AppleHealthExportError) as raised:
                self._parse(path)
            self.assertEqual(raised.exception.code, code)


class TestPipeline(unittest.TestCase):
    def test_import_connector_history_projection_and_chat_reader(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = AppleHealthExportStore.in_storage(root)
            summary = import_apple_health_export(_write_zip(root), store, timezone=TZ, today=TODAY)
            self.assertEqual(store.path.name, EXPORT_STORE_FILE)
            self.assertEqual(summary.days_covered, len({
                date(2026, 10, 24), date(2026, 10, 25), date(2026, 11, 20), date(2026, 11, 30),
                date(2026, 12, 1), date(2026, 12, 2), date(2026, 12, 3),
            }))
            self.assertFalse(list(root.glob("*.tmp")))

            connector = AppleHealthExportConnector(store, clock=lambda: NOW)
            access = _run(connector.access_snapshot())
            self.assertEqual((access.status, access.history, access.timezone, access.today),
                             ("ok", "ready", TZ, TODAY))
            read = _run(connector.read(date(2026, 11, 28), date(2026, 12, 5), source_mode=SourceMode.HEALTH_EXPORT))
            self.assertEqual(read.status, "ok")
            exercise = read.metrics[Metric.EXERCISE]
            self.assertEqual(sorted(s.exercise_type for s in exercise.sessions), [20, 37])
            self.assertTrue(all(s.source == ORIGIN for s in exercise.sessions))

            repo = HistoryRepository.for_source(root, SourceMode.HEALTH_EXPORT)
            self.assertEqual(repo.path.name, "health-export-history-v1.sqlite3")
            self.assertIs(repo.source_mode, SourceMode.HEALTH_EXPORT)
            history = LongitudinalHealth(connector, repo, source_mode=SourceMode.HEALTH_EXPORT, clock=lambda: NOW)
            view = _run(history.initialize())
            self.assertEqual(view.status, "ok")
            rows = {(row.metric, row.date): row for row in view.days}
            self.assertEqual(rows[Metric.STEPS, date(2026, 12, 1)].value, 4400)
            self.assertEqual(rows[Metric.STEPS, date(2026, 12, 1)].sources, (ORIGIN,))
            self.assertEqual(rows[Metric.STEPS, date(2026, 12, 4)].status, "empty")  # not in the export
            self.assertEqual(rows[Metric.EXERCISE, date(2026, 12, 3)].value, 1800)
            sleep = {row.date: row for row in view.sleep_features}
            self.assertEqual(sleep[date(2026, 12, 1)].wake_duration_seconds, int(7.5 * HOUR))
            self.assertEqual(sleep[date(2026, 12, 3)].wake_duration_seconds, 7 * HOUR)
            self.assertEqual(sleep[date(2026, 10, 25)].wake_duration_seconds, 9 * HOUR)
            self.assertTrue(all(row.status in ("ok", "empty") for row in view.sleep_features))

            cutoff = store.load().coverage_cutoff
            projection = project_history(view, preset_range(view, 7), source_mode=SourceMode.HEALTH_EXPORT,
                                         observation_cutoff=cutoff)
            self.assertEqual(projection.status, "ok")
            self.assertEqual(projection.series[Metric.STEPS].total, 4400 + 300 + 1300)
            self.assertTrue(next(p for p in projection.series[Metric.STEPS].points
                                 if p.date == date(2026, 12, 5)).is_partial)

            days = load_health_days(root, include_sample=False)
            self.assertEqual(days[date(2026, 12, 1)].steps, 4400)
            self.assertEqual(days[date(2026, 12, 3)].exercise_minutes, 30)

    def test_healthkit_cache_is_untouched_and_preferred(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = AppleHealthExportStore.in_storage(root)
            import_apple_health_export(_write_zip(root), store, timezone=TZ, today=TODAY)
            self.assertFalse((root / "healthkit-history-v1.sqlite3").exists())
            connector = AppleHealthExportConnector(store, clock=lambda: NOW)
            repo = HistoryRepository.for_source(root, SourceMode.HEALTHKIT)
            with self.assertRaises(ValueError):
                LongitudinalHealth(connector, repo, source_mode=SourceMode.HEALTH_EXPORT)
            self.assertEqual(_run(connector.read_aggregates(
                date(2026, 11, 1), date(2026, 11, 8), (Metric.STEPS,), source_mode=SourceMode.HEALTHKIT,
            )).status, "invalid_input")  # a foreign source scope is rejected

    def test_missing_import_is_unavailable(self):
        with tempfile.TemporaryDirectory() as tmp:
            connector = AppleHealthExportConnector(AppleHealthExportStore.in_storage(tmp), clock=lambda: NOW)
            self.assertEqual(_run(connector.access_snapshot()).status, "unavailable")


def _labels(control) -> list[str]:
    found = []
    if isinstance(control, ft.Text):
        found.append(control.value or "")
    content = getattr(control, "content", None)
    if isinstance(content, str):
        found.append(content)
    children = list(getattr(control, "controls", None) or [])
    if isinstance(content, ft.Control):
        children.append(content)
    return found + [label for child in children for label in _labels(child)]


class TestHostControls(unittest.TestCase):
    def setUp(self):
        import health_host_view
        from theme import LIGHT_PALETTE

        if health_host_view.AppleHealthExportStore is None:
            self.skipTest("health extension not importable")
        self.module = health_host_view
        self.palette = LIGHT_PALETTE

    def _host(self, root, **platform):
        async def _noop():
            return None

        return self.module.HealthHostController(
            object(), root, lambda: self.palette, on_back_home=_noop, **platform,
        )

    def test_ios_shows_import_and_switches_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            host = self._host(root, is_android=False, is_ios=True)

            async def unavailable(*_args, **_kwargs):
                return {"schema_version": 1, "status": "unavailable"}

            host._live[0]._invoke_method = unavailable
            self.assertIn("Import Health export", _labels(host.control))
            self.assertNotIn("Use live Apple Health", _labels(host.control))
            self.assertIs(host._mode, SourceMode.HEALTHKIT)

            self.assertTrue(_run(host.import_export(_write_zip(root), timezone=TZ, today=TODAY)))
            self.assertEqual(host.active_source, "export")
            self.assertIs(host._mode, SourceMode.HEALTH_EXPORT)
            self.assertEqual(host.summary_text(), ("Ready", "Apple Health export"))
            labels = _labels(host.control)
            self.assertIn("Use live Apple Health", labels)
            self.assertTrue(any(label.startswith("Showing Apple Health export · 24 Oct 2026 – 3 Dec 2026")
                                for label in labels))
            self.assertEqual(json.loads((root / "health-source.json").read_text())["source"], "export")
            self.assertTrue((root / "health-export-history-v1.sqlite3").is_file())

            # The choice survives a restart.
            again = self._host(root, is_android=False, is_ios=True)
            self.assertEqual(again.active_source, "export")

            _run(host._on_use_live())
            self.assertEqual(host.active_source, "live")
            self.assertIs(host._mode, SourceMode.HEALTHKIT)
            self.assertIn("Use imported export", _labels(host.control))
            self.assertEqual(json.loads((root / "health-source.json").read_text())["source"], "live")
            host.close_view()

    def test_ios_import_error_is_friendly(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            host = self._host(root, is_android=False, is_ios=True)
            bogus = root / "photo.zip"
            bogus.write_bytes(b"not a zip")
            self.assertFalse(_run(host.import_export(bogus, timezone=TZ, today=TODAY, remove_after=True)))
            self.assertFalse(bogus.exists())  # temp copies are deleted
            self.assertEqual(host.active_source, "live")
            self.assertIn(self.module.IMPORT_ERRORS["not_export"], _labels(host.control))

    def test_android_has_no_import(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            host = self._host(root, is_android=True)
            self.assertNotIn("Import Health export", _labels(host.control))
            self.assertEqual(host.control.controls, [host._body_slot])
            self.assertIs(host._mode, SourceMode.DEMO_SEEDER)
            self.assertFalse((root / "health-source.json").exists())
            self.assertFalse((root / EXPORT_STORE_FILE).exists())

    def test_desktop_fallback_import_renders_health_view(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            host = self._host(root, is_android=False)
            labels = _labels(host.control)
            self.assertIn("Health data is available in the phone app", labels)
            self.assertIn("Import Health export", labels)
            self.assertEqual(host.summary_text(), ("Phone only", "Open on phone"))

            self.assertTrue(_run(host.import_export(_write_zip(root), timezone=TZ, today=TODAY)))
            self.assertTrue(host.is_native_ready)
            self.assertIsNotNone(host._mounted_view)
            self.assertEqual(host.summary_text(), ("Ready", "Apple Health export"))
            labels = _labels(host.control)
            self.assertNotIn("Health data is available in the phone app", labels)
            self.assertNotIn("Use live Apple Health", labels)
            self.assertIn("Import Health export", labels)
            host.close_view()

            reopened = self._host(root, is_android=False)
            self.assertEqual(reopened.active_source, "export")


if __name__ == "__main__":
    unittest.main()
