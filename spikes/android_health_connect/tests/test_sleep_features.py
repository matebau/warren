import json
import unittest
from dataclasses import replace
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from warren_health_connect.contract import Session
from warren_health_connect.sleep_features import RawSleepResult, derive_sleep_features


SOURCE = "com.warren.demoseeder"
ZONE = "Europe/Budapest"
LOCAL = ZoneInfo(ZONE)
DAY = timedelta(days=1)
FIXTURE = Path(__file__).resolve().parents[1] / "demo_seeder/src/main/assets/warren_demo_health.json"


def session(start, end, source=SOURCE):
    start = datetime.fromisoformat(start)
    end = datetime.fromisoformat(end)
    duration = int((end.astimezone(UTC) - start.astimezone(UTC)).total_seconds())
    return Session(start, end, duration, source, None)


def raw_result(start, end, sessions=(), *, covered_from=None, as_of=None):
    covered_from = start if covered_from is None else covered_from
    status = "limited" if covered_from == end else "ok" if sessions else "empty"
    return RawSleepResult(
        status=status,
        timezone=ZONE,
        start_date=start,
        end_date=end,
        covered_from=covered_from,
        sessions=tuple(sessions),
        as_of=as_of or datetime.combine(end + DAY, time.min, tzinfo=LOCAL),
    )


def reference_elapsed(intervals):
    """Measure a union by sweeping timestamp events independently of the connector."""
    events = sorted((point, change) for start, end in intervals for point, change in ((start, 1), (end, -1)))
    if not events:
        return None
    elapsed = active = 0
    previous = events[0][0]
    for instant, change in events:
        if active:
            elapsed += instant - previous
        active += change
        previous = instant
    return int(elapsed)


class FixtureSleepFeatureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fixture = json.loads(FIXTURE.read_bytes())
        assert fixture["synthetic"] and fixture["timezone"] == ZONE
        cls.cutoff = datetime.fromisoformat(fixture["observation_cutoff"])
        cls.sessions = tuple(
            session(row["start"], row["end"])
            for row in fixture["records"] if row["kind"] == "sleep"
        )

    def window(self, start, end):
        first = datetime.combine(start, time.min, tzinfo=LOCAL).timestamp()
        limit = datetime.combine(end, time.min, tzinfo=LOCAL).timestamp()
        records = tuple(
            record for record in self.sessions
            if first - 7 * 86400 <= record.start.timestamp() < limit and record.end.timestamp() >= first
        )
        return derive_sleep_features(raw_result(start, end, records, as_of=self.cutoff), source=SOURCE)

    def test_corrects_all_three_native_carry_in_regressions_from_original_intervals(self):
        regressions = (
            (date(2026, 10, 19), 24360, 26520),
            (date(2026, 11, 16), 27660, 28680),
            (date(2026, 11, 20), 27000, 27540),
        )
        for day, expected_calendar, expected_wake in regressions:
            with self.subTest(day=day):
                feature, = self.window(day, day + DAY)
                self.assertEqual(feature.status, "ok")
                self.assertEqual(feature.sources, (SOURCE,))
                self.assertEqual(feature.calendar_overlap_seconds, expected_calendar)
                self.assertEqual(feature.wake_duration_seconds, expected_wake)

    def test_autumn_dst_counts_elapsed_synthetic_session_and_same_day_evening_separately(self):
        day = date(2026, 10, 25)
        feature, = self.window(day, day + DAY)
        self.assertEqual(feature.wake_duration_seconds, 27240)
        self.assertEqual(feature.calendar_overlap_seconds, 32400)

    def test_adjacent_thirty_day_chunks_match_independent_ninety_day_reference(self):
        end = self.cutoff.date()
        start = end - 90 * DAY
        days = tuple(
            feature
            for offset in range(0, 90, 30)
            for feature in self.window(start + offset * DAY, start + (offset + 30) * DAY)
        )
        self.assertEqual([feature.date for feature in days], [start + offset * DAY for offset in range(90)])
        self.assertEqual(days[-1].date, end - DAY)
        for feature in days:
            lower = datetime.combine(feature.date, time.min, tzinfo=LOCAL).timestamp()
            upper = datetime.combine(feature.date + DAY, time.min, tzinfo=LOCAL).timestamp()
            spans = [(record.start.timestamp(), record.end.timestamp()) for record in self.sessions]
            overlap = [(max(a, lower), min(b, upper)) for a, b in spans if a < upper and b > lower]
            wakes = [(a, b) for a, b in spans if lower <= b < upper]
            with self.subTest(day=feature.date):
                self.assertEqual(feature.calendar_overlap_seconds, reference_elapsed(overlap))
                self.assertEqual(feature.wake_duration_seconds, reference_elapsed(wakes))


class SleepFeatureBoundaryTests(unittest.TestCase):
    def test_midnight_end_counts_only_on_new_wake_date(self):
        first = date(2026, 5, 1)
        sleep = session("2026-05-01T22:00:00+02:00", "2026-05-02T00:00:00+02:00")
        previous, wake = derive_sleep_features(raw_result(first, first + 2 * DAY, (sleep,)), source=SOURCE)
        self.assertEqual((previous.calendar_overlap_seconds, previous.wake_duration_seconds), (7200, None))
        self.assertEqual((wake.calendar_overlap_seconds, wake.wake_duration_seconds), (None, 7200))
        only_wake, = derive_sleep_features(raw_result(first + DAY, first + 2 * DAY, (sleep,)), source=SOURCE)
        self.assertEqual(only_wake, wake)

    def test_unions_overlapping_and_duplicate_intervals_with_nap_and_mixed_offsets(self):
        day = date(2026, 4, 5)
        overnight = session("2026-04-04T22:00:00+02:00", "2026-04-05T05:00:00+02:00")
        overlap = session("2026-04-05T02:30:00Z", "2026-04-05T06:00:00+02:00")
        nap = session("2026-04-05T12:00:00+02:00", "2026-04-05T12:30:00+02:00")
        feature, = derive_sleep_features(raw_result(day, day + DAY, (nap, overnight, overlap, overnight)), source=SOURCE)
        self.assertEqual(feature.calendar_overlap_seconds, 23400)
        self.assertEqual(feature.wake_duration_seconds, 30600)

    def test_later_wake_cannot_be_attributed_to_previous_completed_day(self):
        day = date(2026, 5, 1)
        sleep = session("2026-05-01T22:00:00+02:00", "2026-05-02T07:00:00+02:00")
        feature, = derive_sleep_features(raw_result(day, day + DAY, (sleep,)), source=SOURCE)
        self.assertEqual(feature.calendar_overlap_seconds, 7200)
        self.assertIsNone(feature.wake_duration_seconds)

    def test_basic_access_floor_keeps_limited_distinct_from_confirmed_empty(self):
        day = date(2026, 3, 29)
        row, empty = derive_sleep_features(raw_result(day, day + 2 * DAY, covered_from=day + DAY), source=SOURCE)
        self.assertEqual((row.status, row.calendar_overlap_seconds, row.wake_duration_seconds), ("limited", None, None))
        self.assertEqual((empty.status, empty.calendar_overlap_seconds, empty.wake_duration_seconds), ("empty", None, None))
        self.assertEqual(derive_sleep_features(raw_result(day, day + DAY, covered_from=day + DAY), source=SOURCE), (row,))

    def test_exact_supported_elapsed_span_can_cross_spring_dst(self):
        first = date(2026, 3, 30)
        sleep = session("2026-03-22T23:00:00+01:00", "2026-03-30T00:00:00+02:00")
        self.assertEqual(sleep.duration_seconds, 7 * 86400)
        feature, = derive_sleep_features(raw_result(first, first + DAY, (sleep,)), source=SOURCE)
        self.assertEqual((feature.calendar_overlap_seconds, feature.wake_duration_seconds), (None, 7 * 86400))

    def test_subsecond_interval_is_measured_zero_while_no_interval_is_missing(self):
        day = date(2026, 5, 1)
        tiny = session("2026-05-01T12:00:00+02:00", "2026-05-01T12:00:00.500+02:00")
        zero, missing = derive_sleep_features(raw_result(day, day + 2 * DAY, (tiny,)), source=SOURCE)
        self.assertEqual((zero.status, zero.calendar_overlap_seconds, zero.wake_duration_seconds), ("ok", 0, 0))
        self.assertEqual((missing.status, missing.calendar_overlap_seconds, missing.wake_duration_seconds), ("empty", None, None))

    def test_sleep_feature_rejects_malformed_foreign_future_and_out_of_scope_intervals(self):
        day = date(2026, 5, 1)
        valid = session("2026-05-01T12:00:00+02:00", "2026-05-01T12:20:00+02:00")
        future = session("2026-05-01T22:00:00+02:00", "2026-05-03T08:00:00+02:00")
        old = session("2026-04-23T00:00:00+02:00", "2026-05-01T00:00:00+02:00")
        out_of_scope = session("2026-05-02T00:00:00+02:00", "2026-05-02T00:10:00+02:00")
        variants = (
            replace(valid, source="com.foreign.example"),
            replace(valid, start=valid.start.replace(tzinfo=None)),
            replace(valid, exercise_type=6),
            replace(valid, duration_seconds=42),
            replace(valid, end=valid.start),
            future, old, out_of_scope,
        )
        for idx, record in enumerate(variants):
            with self.subTest(case=idx), self.assertRaisesRegex(ValueError, "^Invalid sleep-session response$"):
                derive_sleep_features(raw_result(day, day + DAY, (valid, record)), source=SOURCE)

    def test_bad_windows_and_statuses_cannot_be_mistaken_for_empty(self):
        day = date(2026, 5, 1)
        valid = raw_result(day, day + DAY)
        variants = (
            replace(valid, end_date=day + 31 * DAY),
            replace(valid, end_date=day),
            replace(valid, covered_from=day - DAY),
            replace(valid, covered_from=day + 2 * DAY),
            replace(valid, covered_from=day + DAY),
            replace(valid, timezone="Invalid/Zone"),
            replace(valid, as_of=None),
            replace(valid, as_of=datetime.combine(day, time.min, tzinfo=LOCAL)),
            replace(valid, status="ok"),
            replace(valid, status="denied"),
            replace(valid, status="error"),
        )
        for idx, raw in enumerate(variants):
            with self.subTest(case=idx), self.assertRaisesRegex(ValueError, "^Invalid sleep-session response$"):
                derive_sleep_features(raw, source=SOURCE)


if __name__ == "__main__":
    unittest.main()
