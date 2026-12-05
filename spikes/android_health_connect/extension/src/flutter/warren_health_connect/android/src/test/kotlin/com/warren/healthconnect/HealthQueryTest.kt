package com.warren.healthconnect

import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.PermissionController
import androidx.health.connect.client.aggregate.AggregationResult
import androidx.health.connect.client.records.ExerciseSessionRecord
import androidx.health.connect.client.records.Record
import androidx.health.connect.client.records.SleepSessionRecord
import androidx.health.connect.client.records.metadata.DataOrigin
import androidx.health.connect.client.records.metadata.Metadata
import androidx.health.connect.client.request.AggregateRequest
import androidx.health.connect.client.request.ReadRecordsRequest
import androidx.health.connect.client.response.ReadRecordsResponse
import androidx.health.connect.client.time.TimeRangeFilter
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Test
import java.lang.reflect.Proxy
import java.time.Duration
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.time.ZonedDateTime

class HealthQueryTest {
    @Test
    fun sourceModesAllowOnlyNamedScopesAndKeepLegacyToolboxBehavior() {
        assertEquals(HealthSource.DEMO_SEEDER, HealthSource.scope(mapOf("source_mode" to "demo_seeder"), true))
        assertEquals(HealthSource.TOOLBOX, HealthSource.scope(mapOf("source_mode" to "toolbox"), false))
        assertEquals(HealthSource.TOOLBOX, HealthSource.scope(mapOf("toolbox_only" to true), true))
        assertNull(HealthSource.scope(mapOf("toolbox_only" to false), true))
        assertNull(HealthSource.scope(emptyMap<String, Any>(), false))
        for (invalid in listOf(
            mapOf("source_mode" to "com.warren.demoseeder"),
            mapOf("source_mode" to "all"),
            mapOf("source_mode" to null),
            mapOf("source_mode" to "demo_seeder", "toolbox_only" to false),
        )) {
            assertThrows(IllegalArgumentException::class.java) { HealthSource.scope(invalid, true) }
        }
    }

    @Test
    fun seederFiltersEveryNativeAggregateAndSessionPage() = runBlocking {
        val source = HealthSource.DEMO_SEEDER
        val expectedOrigins = setOf(DataOrigin("com.warren.demoseeder"))
        val zone = ZoneId.of("Europe/Budapest")
        val start = LocalDate.of(2026, 12, 4)
        val end = start.plusDays(1)
        val window = HealthWindow(mapOf("start_date" to start.toString(), "end_date" to end.toString()), zone, end)
        val range = TimeRangeFilter.between(window.midnight(start), window.midnight(end))
        val aggregates = mutableListOf<AggregateRequest>()
        val sessions = mutableListOf<ReadRecordsRequest<*>>()
        val client = fakeClient(HealthMetric.entries.toSet()) { method, request ->
            when (method) {
                "aggregate" -> {
                    aggregates += request as AggregateRequest
                    AggregationResult(emptyMap(), emptyMap(), emptySet())
                }
                "readRecords" -> {
                    val page = request as ReadRecordsRequest<*>
                    sessions += page
                    ReadRecordsResponse<Record>(emptyList(), if (page.pageToken == null) "page-2" else null)
                }
                else -> throw AssertionError(method)
            }
        }
        val result = readHealth(client, HealthMetric.entries, window, source = source)
        assertEquals("ok", result["status"])
        assertEquals(HealthMetric.entries.map { AggregateRequest(setOf(it.aggregate), range, expectedOrigins) }, aggregates)
        assertEquals(
            listOf(SleepSessionRecord::class, SleepSessionRecord::class, ExerciseSessionRecord::class, ExerciseSessionRecord::class),
            sessions.map { it.recordType },
        )
        assertEquals(listOf(null, "page-2", null, "page-2"), sessions.map { it.pageToken })
        assertEquals(List(4) { expectedOrigins }, sessions.map { it.dataOriginFilter })
    }

    @Test
    fun foreignProvenanceFailsClosedAndDeniedMetricDoesNotQuery() = runBlocking {
        val source = HealthSource.DEMO_SEEDER
        val requests = mutableListOf<Any?>()
        val client = fakeClient(setOf(HealthMetric.STEPS)) { method, request ->
            assertEquals("aggregate", method)
            requests += request
            AggregationResult(emptyMap(), emptyMap(), HealthSource.TOOLBOX.origins)
        }
        val zone = ZoneId.of("Europe/Budapest")
        val today = LocalDate.of(2026, 12, 5)
        val window = HealthWindow(emptyMap<String, Any>(), zone, today)
        val result = readHealth(client, listOf(HealthMetric.STEPS, HealthMetric.SLEEP), window, source = source)
        val metrics = result["metrics"] as Map<*, *>
        assertEquals("error", (metrics["steps"] as Map<*, *>)["status"])
        assertEquals("denied", (metrics["sleep"] as Map<*, *>)["status"])
        assertEquals(1, requests.size)
        assertThrows(IllegalStateException::class.java) { source.checkAggregateOrigins(emptySet(), hasValue = true) }
        HealthSource.TOOLBOX.checkAggregateOrigins(emptySet(), hasValue = true)
    }

    private fun fakeClient(
        granted: Set<HealthMetric>, history: Boolean = false, respond: (String, Any?) -> Any,
    ): HealthConnectClient {
        val permissions = object : PermissionController {
            override suspend fun getGrantedPermissions() = granted.map { it.permission }.toSet() +
                if (history) setOf(HISTORY_PERMISSION) else emptySet()
            override suspend fun revokeAllPermissions() = throw AssertionError("A read must not revoke permissions")
        }
        val type = HealthConnectClient::class.java
        return Proxy.newProxyInstance(type.classLoader, arrayOf(type)) { _, method, args ->
            if (method.name == "getPermissionController") permissions else respond(method.name, args?.firstOrNull())
        } as HealthConnectClient
    }

    @Test
    fun sleepReadsExactMidnightWakeAndCrossChunkSessionWithoutExportingIds() = runBlocking {
        val source = HealthSource.DEMO_SEEDER
        val now = ZonedDateTime.parse("2026-10-27T12:00:00+01:00[Europe/Budapest]")
        val start = LocalDate.of(2026, 10, 25)
        val end = start.plusDays(1)
        val window = HealthWindow(mapOf("start_date" to start.toString(), "end_date" to end.toString()), now.zone, now.toLocalDate())
        val firstMidnight = window.midnight(start)
        val nextMidnight = window.midnight(end)
        val midnightWake = providerSleep(source, "wake", firstMidnight.minusSeconds(10_800), firstMidnight)
        val continuing = providerSleep(source, "cross", nextMidnight.minusSeconds(3600), nextMidnight.plusSeconds(3600))
        val requests = mutableListOf<ReadRecordsRequest<*>>()
        val client = fakeClient(setOf(HealthMetric.SLEEP), history = true) { method, request ->
            assertEquals("readRecords", method)
            val page = request as ReadRecordsRequest<*>
            requests += page
            if (page.pageToken == null) ReadRecordsResponse(listOf(midnightWake), "next")
            else ReadRecordsResponse(listOf(midnightWake, continuing), null)
        }
        val result = readSleepSessions(client, window, source, authorizedStart = null) { now }
        assertEquals("ok", result["status"])
        assertEquals(start.toString(), result["covered_from"])
        assertEquals(now.toInstant().toString(), result["as_of"])
        assertEquals(listOf(null, "next"), requests.map { it.pageToken })
        assertEquals(List(2) { source.origins }, requests.map { it.dataOriginFilter })
        val expected = TimeRangeFilter.between(firstMidnight.minus(Duration.ofDays(7)), nextMidnight)
        assertEquals(List(2) { expected }, requests.map { it.timeRangeFilter })
        val sessions = (result["sessions"] as List<*>).map { it as Map<*, *> }
        assertEquals(listOf(firstMidnight.toString(), nextMidnight.plusSeconds(3600).toString()), sessions.map { it["end"] })
        assertEquals(setOf("start", "end", "duration_seconds", "source", "exercise_type"), sessions.first().keys)
    }

    @Test
    fun basicSleepClampUsesActualElapsedCoverageAcrossSpringDst() = runBlocking {
        val source = HealthSource.TOOLBOX
        val now = ZonedDateTime.parse("2026-04-25T12:00:00+02:00[Europe/Budapest]")
        val actualFloor = LocalDate.of(2026, 3, 27)
        val end = LocalDate.of(2026, 4, 5)
        val window = HealthWindow(mapOf("start_date" to actualFloor.toString(), "end_date" to end.toString()), now.zone, now.toLocalDate())
        val requests = mutableListOf<ReadRecordsRequest<*>>()
        val client = fakeClient(setOf(HealthMetric.SLEEP)) { method, request ->
            assertEquals("readRecords", method)
            requests += request as ReadRecordsRequest<*>
            ReadRecordsResponse<SleepSessionRecord>(emptyList(), null)
        }
        val result = readSleepSessions(client, window, source, authorizedStart = actualFloor.minusDays(5)) { now }
        assertEquals("empty", result["status"])
        assertEquals("2026-04-04", result["covered_from"])
        assertEquals(
            TimeRangeFilter.between(window.midnight(actualFloor), window.midnight(end)), requests.single().timeRangeFilter,
        )
        val limited = readSleepSessions(client, window, source, authorizedStart = end) { now }
        assertEquals("limited", limited["status"])
        assertEquals(end.toString(), limited["covered_from"])
        assertEquals(1, requests.size)
    }

    @Test
    fun revokedSleepOrChangedDateDiscardsRawResults() = runBlocking {
        val source = HealthSource.DEMO_SEEDER
        val now = ZonedDateTime.parse("2026-10-27T12:00:00+01:00[Europe/Budapest]")
        val window = HealthWindow(emptyMap<String, Any>(), now.zone, now.toLocalDate())
        val granted = mutableSetOf(HealthMetric.SLEEP)
        val client = fakeClient(granted, history = true) { _, _ ->
            granted.clear()
            ReadRecordsResponse<SleepSessionRecord>(emptyList(), null)
        }
        val denied = readSleepSessions(client, window, source, authorizedStart = null) { now }
        assertEquals("denied", denied["status"])
        assertNull(denied["sessions"])

        var current = now
        val clockShift = fakeClient(setOf(HealthMetric.SLEEP), history = true) { _, _ ->
            current = now.plusDays(1)
            ReadRecordsResponse<SleepSessionRecord>(emptyList(), null)
        }
        val invalidated = readSleepSessions(clockShift, window, source, authorizedStart = null) { current }
        assertEquals("error", invalidated["status"])
        assertNull(invalidated["sessions"])
    }

    private fun providerSleep(source: HealthSource, id: String, start: Instant, end: Instant): SleepSessionRecord {
        // The SDK's app-side insert factories cannot assign the provider-owned ID and origin.
        val metadata = Metadata::class.java.constructors.single { it.parameterCount == 7 }.newInstance(
            Metadata.RECORDING_METHOD_MANUAL_ENTRY, id, source.origins.single(), end, null, 0L, null,
        ) as Metadata
        return SleepSessionRecord(start, null, end, null, metadata)
    }

    @Test
    fun basicFloorExcludesThePotentiallyTruncatedGrantBoundaryDay() {
        val zone = ZoneId.of("Europe/Budapest")
        assertEquals(LocalDate.of(2026, 11, 6), conservativeBasicStart(Instant.parse("2026-12-05T15:00:00Z"), zone))
    }

    @Test
    fun basicFloorRemainsConservativeAcrossTheAutumnTransition() {
        val zone = ZoneId.of("Europe/Budapest")
        assertEquals(LocalDate.of(2026, 9, 27), conservativeBasicStart(Instant.parse("2026-10-25T22:30:00Z"), zone))
    }

    @Test
    fun paginationContinuesThroughEmptyPageAndDeduplicatesById() = runBlocking {
        val requests = mutableListOf<String?>()
        val pages = mapOf(
            null to (listOf("A" to 1, "ignored" to 0) to "next"),
            "next" to (emptyList<Pair<String, Int>>() to "last"),
            "last" to (listOf("A" to 2, "B" to 1) to ""),
        )
        val values = collectPageItems(
            load = { token ->
                requests.add(token)
                pages.getValue(token)
            },
            id = { item -> item.first },
            transform = { item -> item.second.takeIf { it > 0 } },
        )
        assertEquals(listOf(null, "next", "last"), requests)
        assertEquals(listOf(1, 1), values)
    }

    @Test
    fun repeatedPageTokenFailsRatherThanReturningPartialData() {
        assertThrows(IllegalStateException::class.java) {
            runBlocking {
                collectPageItems(
                    load = { listOf("record") to "same" }, id = { it }, transform = { it },
                )
            }
        }
    }

    @Test
    fun budapestMidnightsReflectBothDstTransitions() {
        val zone = ZoneId.of("Europe/Budapest")
        val today = LocalDate.of(2026, 12, 5)
        for ((start, hours) in listOf(LocalDate.of(2026, 3, 29) to 23L, LocalDate.of(2026, 10, 25) to 25L)) {
            val end = start.plusDays(1)
            val window = HealthWindow(mapOf("start_date" to start.toString(), "end_date" to end.toString()), zone, today)
            assertEquals(listOf(start), window.days)
            assertEquals(hours, Duration.between(window.midnight(start), window.midnight(end)).toHours())
        }
    }

    @Test
    fun defaultWindowExcludesCurrentDayAndFutureBoundsFail() {
        val zone = ZoneId.of("Europe/Budapest")
        val today = LocalDate.of(2026, 12, 5)
        val window = HealthWindow(emptyMap<String, Any>(), zone, today)
        assertEquals(today.minusDays(7), window.start)
        assertEquals(today.minusDays(1), window.days.last())
        assertThrows(IllegalArgumentException::class.java) {
            HealthWindow(mapOf("start_date" to "2026-12-05", "end_date" to "2026-12-06"), zone, today)
        }
    }
}
