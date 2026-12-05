package com.warren.healthconnect

import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Test
import java.time.Duration
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId

class HealthQueryTest {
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
