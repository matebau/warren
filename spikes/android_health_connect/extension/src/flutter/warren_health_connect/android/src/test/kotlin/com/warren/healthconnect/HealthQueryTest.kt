package com.warren.healthconnect

import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.PermissionController
import androidx.health.connect.client.aggregate.AggregationResult
import androidx.health.connect.client.records.ExerciseSessionRecord
import androidx.health.connect.client.records.Record
import androidx.health.connect.client.records.SleepSessionRecord
import androidx.health.connect.client.records.metadata.DataOrigin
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
        granted: Set<HealthMetric>, respond: (String, Any?) -> Any,
    ): HealthConnectClient {
        val permissions = object : PermissionController {
            override suspend fun getGrantedPermissions() = granted.map { it.permission }.toSet()
            override suspend fun revokeAllPermissions() = throw AssertionError("A read must not revoke permissions")
        }
        val type = HealthConnectClient::class.java
        return Proxy.newProxyInstance(type.classLoader, arrayOf(type)) { _, method, args ->
            if (method.name == "getPermissionController") permissions else respond(method.name, args?.firstOrNull())
        } as HealthConnectClient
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
