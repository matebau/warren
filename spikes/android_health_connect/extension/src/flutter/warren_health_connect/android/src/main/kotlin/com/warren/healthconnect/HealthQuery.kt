package com.warren.healthconnect

import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.aggregate.AggregateMetric
import androidx.health.connect.client.permission.HealthPermission
import androidx.health.connect.client.records.ExerciseSessionRecord
import androidx.health.connect.client.records.metadata.DataOrigin
import androidx.health.connect.client.records.Record
import androidx.health.connect.client.records.SleepSessionRecord
import androidx.health.connect.client.records.StepsRecord
import androidx.health.connect.client.request.AggregateRequest
import androidx.health.connect.client.request.ReadRecordsRequest
import androidx.health.connect.client.time.TimeRangeFilter
import kotlinx.coroutines.CancellationException
import java.time.Duration
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.time.temporal.ChronoUnit
import kotlin.reflect.KClass

internal enum class HealthMetric(
    val key: String, val unit: String, val permission: String, val aggregate: AggregateMetric<*>,
) {
    STEPS("steps", "steps", HealthPermission.getReadPermission(StepsRecord::class), StepsRecord.COUNT_TOTAL),
    SLEEP("sleep", "seconds", HealthPermission.getReadPermission(SleepSessionRecord::class), SleepSessionRecord.SLEEP_DURATION_TOTAL),
    EXERCISE("exercise", "seconds", HealthPermission.getReadPermission(ExerciseSessionRecord::class), ExerciseSessionRecord.EXERCISE_DURATION_TOTAL),
}

internal class HealthWindow(
    args: Map<*, *>, val zone: ZoneId = ZoneId.systemDefault(), today: LocalDate = LocalDate.now(zone),
) {
    private val defaultWindow = !args.containsKey("start_date") && !args.containsKey("end_date")
    val start: LocalDate = if (defaultWindow) today.minusDays(7) else parseDate(args["start_date"])
    val end: LocalDate = if (defaultWindow) today else parseDate(args["end_date"])
    private val length = ChronoUnit.DAYS.between(start, end)

    init {
        require(length in 1..30 && end <= today)
    }

    val days: List<LocalDate> = (0 until length).map(start::plusDays)

    fun midnight(day: LocalDate): Instant = day.atStartOfDay(zone).toInstant()

    private fun parseDate(value: Any?): LocalDate {
        require(value is String && value.matches(Regex("[0-9]{4}-[0-9]{2}-[0-9]{2}")))
        return LocalDate.parse(value)
    }
}

internal fun conservativeBasicStart(now: Instant, zone: ZoneId): LocalDate = maxOf(
    now.minus(30, ChronoUnit.DAYS).atZone(zone).toLocalDate(),
    now.atZone(zone).minusDays(30).toLocalDate(),
).plusDays(1)

private data class SessionValue(
    val start: Instant, val end: Instant, val source: String, val exerciseType: Int?,
) {
    fun toWire() = mapOf(
        "start" to start.toString(), "end" to end.toString(),
        "duration_seconds" to Duration.between(start, end).seconds,
        "source" to source, "exercise_type" to exerciseType,
    )
}

internal suspend fun readHealth(
    client: HealthConnectClient, metrics: List<HealthMetric>, window: HealthWindow,
    aggregatesOnly: Boolean = false, toolboxOnly: Boolean = false,
): Map<String, Any> {
    val initial = if (aggregatesOnly) client.permissionController.getGrantedPermissions() else emptySet()
    val values = metrics.associateWith { metric -> readMetric(client, metric, window, aggregatesOnly, toolboxOnly) }
    // Drop results if a grant was revoked while another metric was being queried.
    val current = client.permissionController.getGrantedPermissions()
    if (aggregatesOnly && (HISTORY_PERMISSION in initial) != (HISTORY_PERMISSION in current)) {
        return mapOf("schema_version" to 1, "status" to "error")
    }
    return mapOf(
        "schema_version" to 1, "status" to "ok", "timezone" to window.zone.id,
        "start_date" to window.start.toString(), "end_date" to window.end.toString(),
        "metrics" to values.map { (metric, value) ->
            metric.key to if (metric.permission in current) value else metric.failure("denied")
        }.toMap(),
    )
}

private suspend fun readMetric(
    client: HealthConnectClient, metric: HealthMetric, window: HealthWindow,
    aggregatesOnly: Boolean, toolboxOnly: Boolean,
): Map<String, Any> {
    try {
        if (metric.permission !in client.permissionController.getGrantedPermissions()) {
            return metric.failure("denied")
        }
        val days = window.days.map { day ->
            val span = TimeRangeFilter.between(window.midnight(day), window.midnight(day.plusDays(1)))
            val origins = if (toolboxOnly) setOf(DataOrigin("androidx.health.connect.client.devtool")) else emptySet()
            val aggregate = client.aggregate(AggregateRequest(setOf(metric.aggregate), span, origins))
            val value = when (metric) {
                HealthMetric.STEPS -> aggregate[StepsRecord.COUNT_TOTAL]
                HealthMetric.SLEEP -> aggregate[SleepSessionRecord.SLEEP_DURATION_TOTAL]?.seconds
                HealthMetric.EXERCISE -> aggregate[ExerciseSessionRecord.EXERCISE_DURATION_TOTAL]?.seconds
            }
            val sources = if (value == null) emptyList() else aggregate.dataOrigins.map { it.packageName }.sorted()
            mapOf("date" to day.toString(), "value" to value, "sources" to sources)
        }
        val sessions = if (aggregatesOnly) emptyList() else when (metric) {
            HealthMetric.STEPS -> emptyList()
            HealthMetric.SLEEP -> readSessions(client, SleepSessionRecord::class, window) { record ->
                SessionValue(record.startTime, record.endTime, record.metadata.dataOrigin.packageName, null)
            }
            HealthMetric.EXERCISE -> readSessions(client, ExerciseSessionRecord::class, window) { record ->
                SessionValue(record.startTime, record.endTime, record.metadata.dataOrigin.packageName, record.exerciseType)
            }
        }
        return mapOf(
            "status" to if (sessions.isEmpty() && days.all { it["value"] == null }) "empty" else "ok",
            "unit" to metric.unit, "days" to days, "sessions" to sessions.map { it.toWire() },
        )
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (_: SecurityException) {
        return metric.failure("denied")
    } catch (_: Exception) {
        return metric.failure("error")
    }
}

private fun HealthMetric.failure(status: String) = mapOf(
    "status" to status, "unit" to unit, "days" to emptyList<Any>(), "sessions" to emptyList<Any>(),
)

private suspend fun <T : Record> readSessions(
    client: HealthConnectClient, type: KClass<T>, window: HealthWindow,
    toSession: (T) -> SessionValue,
): List<SessionValue> {
    val start = window.midnight(window.start)
    val end = window.midnight(window.end)
    // Raw reads select by record start on Android 15. Include nearby preceding starts.
    val range = TimeRangeFilter.between(window.midnight(window.start.minusDays(7)), end)
    val sessions = collectPageItems(
        load = { token ->
            val page = client.readRecords(ReadRecordsRequest(type, range, pageSize = 100, pageToken = token))
            page.records to page.pageToken
        },
        id = { record -> record.metadata.id },
        transform = { record -> toSession(record).takeIf { it.start < end && it.end > start } },
    )
    return sessions.sortedWith(compareBy(SessionValue::start, SessionValue::end, SessionValue::source, SessionValue::exerciseType))
}
