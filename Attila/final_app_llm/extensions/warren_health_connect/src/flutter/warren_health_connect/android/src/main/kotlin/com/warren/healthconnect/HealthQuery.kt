package com.warren.healthconnect

import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.HealthConnectFeatures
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
import java.time.ZonedDateTime
import java.time.temporal.ChronoUnit
import kotlin.reflect.KClass

internal enum class HealthMetric(
    val key: String, val unit: String, val permission: String, val aggregate: AggregateMetric<*>,
) {
    STEPS("steps", "steps", HealthPermission.getReadPermission(StepsRecord::class), StepsRecord.COUNT_TOTAL),
    SLEEP("sleep", "seconds", HealthPermission.getReadPermission(SleepSessionRecord::class), SleepSessionRecord.SLEEP_DURATION_TOTAL),
    EXERCISE("exercise", "seconds", HealthPermission.getReadPermission(ExerciseSessionRecord::class), ExerciseSessionRecord.EXERCISE_DURATION_TOTAL),
}

internal enum class HealthSource(val key: String, packageName: String) {
    TOOLBOX("toolbox", "androidx.health.connect.client.devtool"),
    DEMO_SEEDER("demo_seeder", "com.warren.demoseeder");

    val origins = setOf(DataOrigin(packageName))

    fun checkAggregateOrigins(actual: Set<DataOrigin>, hasValue: Boolean) {
        check(origins.containsAll(actual))
        check(this != DEMO_SEEDER || !hasValue || actual == origins)
    }

    companion object {
        fun scope(args: Map<*, *>, aggregatesOnly: Boolean): HealthSource? {
            if (args.containsKey("source_mode")) {
                require(!args.containsKey("toolbox_only"))
                return requireNotNull(entries.find { it.key == args["source_mode"] })
            }
            if (aggregatesOnly && requireNotNull(args["toolbox_only"] as? Boolean)) {
                return TOOLBOX
            }
            return null
        }
    }
}

internal class HealthWindow(
    args: Map<*, *>, val zone: ZoneId = ZoneId.systemDefault(), val today: LocalDate = LocalDate.now(zone),
) {
    private val defaultWindow = !args.containsKey("start_date") && !args.containsKey("end_date")
    val start: LocalDate = if (defaultWindow) today.minusDays(7) else parseHealthDate(args["start_date"])
    val end: LocalDate = if (defaultWindow) today else parseHealthDate(args["end_date"])
    private val length = ChronoUnit.DAYS.between(start, end)

    init {
        require(length in 1..30 && end <= today)
    }

    val days: List<LocalDate> = (0 until length).map(start::plusDays)

    fun midnight(day: LocalDate): Instant = day.atStartOfDay(zone).toInstant()
}

internal fun parseHealthDate(value: Any?): LocalDate {
    require(value is String && value.matches(Regex("[0-9]{4}-[0-9]{2}-[0-9]{2}")))
    return LocalDate.parse(value)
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

private val maxSleepSpan = Duration.ofDays(7)

internal suspend fun readSleepSessions(
    client: HealthConnectClient, window: HealthWindow, source: HealthSource, authorizedStart: LocalDate?,
    clock: () -> ZonedDateTime = ZonedDateTime::now,
): Map<String, Any> {
    fun status(value: String) = mapOf("schema_version" to 1, "status" to value)
    fun inWindow(now: ZonedDateTime) = now.zone == window.zone && now.toLocalDate() == window.today

    val now = clock()
    if (!inWindow(now)) return status("error")
    val granted = client.permissionController.getGrantedPermissions()
    val sleep = HealthMetric.SLEEP.permission
    if (sleep !in granted) return status("denied")
    val history = HISTORY_PERMISSION in granted
    if (authorizedStart == null && !history) {
        return status(
            if (client.features.getFeatureStatus(HealthConnectFeatures.FEATURE_READ_HEALTH_DATA_HISTORY) ==
                HealthConnectFeatures.FEATURE_STATUS_AVAILABLE) "denied" else "unsupported"
        )
    }

    val asOf = now.toInstant()
    val requestedStart = window.midnight(window.start).minus(maxSleepSpan)
    val queryStart = if (authorizedStart == null) requestedStart else maxOf(
        requestedStart,
        window.midnight(maxOf(authorizedStart, conservativeBasicStart(asOf, window.zone))),
    )
    val queryEnd = window.midnight(window.end)
    val coveredFrom = window.days.firstOrNull { !window.midnight(it).minus(maxSleepSpan).isBefore(queryStart) }
        ?: window.end
    val sessions = if (coveredFrom == window.end) emptyList() else try {
        val coveredStart = window.midnight(coveredFrom)
        readSessionPages(
            client, SleepSessionRecord::class, TimeRangeFilter.between(queryStart, queryEnd), source.origins,
        ) { record ->
            val start = record.startTime
            val end = record.endTime
            check(record.metadata.id.isNotBlank() && end > start && end <= asOf && Duration.between(start, end) <= maxSleepSpan)
            if (start >= queryStart && start < queryEnd && end >= coveredStart) {
                SessionValue(start, end, record.metadata.dataOrigin.packageName, null)
            } else {
                null
            }
        }
    } catch (_: SecurityException) {
        return status("denied")
    }
    val current = client.permissionController.getGrantedPermissions()
    if (sleep !in current) return status("denied")
    if ((HISTORY_PERMISSION in current) != history || !inWindow(clock())) return status("error")
    val result = when {
        coveredFrom == window.end -> "limited"
        sessions.isEmpty() -> "empty"
        else -> "ok"
    }
    return status(result) + mapOf(
        "timezone" to window.zone.id, "start_date" to window.start.toString(), "end_date" to window.end.toString(),
        "covered_from" to coveredFrom.toString(), "as_of" to asOf.toString(), "sessions" to sessions.map { it.toWire() },
    )
}

internal suspend fun readHealth(
    client: HealthConnectClient, metrics: List<HealthMetric>, window: HealthWindow,
    aggregatesOnly: Boolean = false, source: HealthSource? = null,
): Map<String, Any> {
    val checkHistory = aggregatesOnly || source != null
    val initial = if (checkHistory) client.permissionController.getGrantedPermissions() else emptySet()
    val values = metrics.associateWith { metric -> readMetric(client, metric, window, aggregatesOnly, source) }
    // Drop results if a grant was revoked while another metric was being queried.
    val current = client.permissionController.getGrantedPermissions()
    if (checkHistory && (HISTORY_PERMISSION in initial) != (HISTORY_PERMISSION in current)) {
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
    aggregatesOnly: Boolean, source: HealthSource?,
): Map<String, Any> {
    try {
        if (metric.permission !in client.permissionController.getGrantedPermissions()) {
            return metric.failure("denied")
        }
        val origins = source?.origins.orEmpty()
        val days = window.days.map { day ->
            val span = TimeRangeFilter.between(window.midnight(day), window.midnight(day.plusDays(1)))
            val aggregate = client.aggregate(AggregateRequest(setOf(metric.aggregate), span, origins))
            val value = when (metric) {
                HealthMetric.STEPS -> aggregate[StepsRecord.COUNT_TOTAL]
                HealthMetric.SLEEP -> aggregate[SleepSessionRecord.SLEEP_DURATION_TOTAL]?.seconds
                HealthMetric.EXERCISE -> aggregate[ExerciseSessionRecord.EXERCISE_DURATION_TOTAL]?.seconds
            }
            source?.checkAggregateOrigins(aggregate.dataOrigins, value != null)
            val sources = if (value == null) emptyList() else aggregate.dataOrigins.map { it.packageName }.sorted()
            mapOf("date" to day.toString(), "value" to value, "sources" to sources)
        }
        val sessions = if (aggregatesOnly) emptyList() else when (metric) {
            HealthMetric.STEPS -> emptyList()
            HealthMetric.SLEEP -> readSessions(client, SleepSessionRecord::class, window, origins) { record ->
                SessionValue(record.startTime, record.endTime, record.metadata.dataOrigin.packageName, null)
            }
            HealthMetric.EXERCISE -> readSessions(client, ExerciseSessionRecord::class, window, origins) { record ->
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
    client: HealthConnectClient, type: KClass<T>, window: HealthWindow, origins: Set<DataOrigin>,
    toSession: (T) -> SessionValue,
): List<SessionValue> {
    val start = window.midnight(window.start)
    val end = window.midnight(window.end)
    // Raw reads select by record start on Android 15. Include nearby preceding starts.
    val range = TimeRangeFilter.between(window.midnight(window.start.minusDays(7)), end)
    return readSessionPages(client, type, range, origins) { record ->
        toSession(record).takeIf { it.start < end && it.end > start }
    }
}

private suspend fun <T : Record> readSessionPages(
    client: HealthConnectClient, type: KClass<T>, range: TimeRangeFilter, origins: Set<DataOrigin>,
    toSession: (T) -> SessionValue?,
): List<SessionValue> {
    val sessions = collectPageItems(
        load = { token ->
            val page = client.readRecords(ReadRecordsRequest(type, range, dataOriginFilter = origins, pageSize = 100, pageToken = token))
            if (origins.isNotEmpty()) {
                check(page.records.all { it.metadata.dataOrigin in origins })
            }
            page.records to page.pageToken
        },
        id = { record -> record.metadata.id },
        transform = toSession,
    )
    return sessions.sortedWith(compareBy(SessionValue::start, SessionValue::end, SessionValue::source, SessionValue::exerciseType))
}
