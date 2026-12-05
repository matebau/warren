package com.warren.demoseeder

import androidx.health.connect.client.records.ExerciseSessionRecord
import androidx.health.connect.client.records.Record
import androidx.health.connect.client.records.SleepSessionRecord
import androidx.health.connect.client.records.StepsRecord
import androidx.health.connect.client.records.metadata.Metadata
import com.google.gson.JsonElement
import com.google.gson.JsonObject
import com.google.gson.JsonParser
import com.google.gson.Strictness
import com.google.gson.stream.JsonReader
import com.google.gson.stream.JsonToken
import java.io.StringReader
import java.security.MessageDigest
import java.time.Instant
import java.time.LocalDate
import java.time.OffsetDateTime
import java.time.ZoneId
import kotlin.reflect.KClass

internal const val ASSET_NAME = "warren_demo_health.json"
internal const val ASSET_SHA256 = "f6a8501696f062acd83fa4ef31e43b3f625a686dc089668d89df98cd42b721d9"
internal const val SOURCE_PACKAGE = "com.warren.demoseeder"

internal enum class Kind(val wire: String, val recordType: KClass<out Record>, val extraField: String?) {
    STEPS("steps", StepsRecord::class, "count"),
    SLEEP("sleep", SleepSessionRecord::class, null),
    EXERCISE("exercise", ExerciseSessionRecord::class, "exercise_type"),
}

internal data class SeedEntry(
    val kind: Kind,
    val clientId: String,
    val version: Long,
    val start: OffsetDateTime,
    val end: OffsetDateTime,
    val count: Long?,
    val exerciseType: Int?,
) {
    fun toHealthRecord(): Record {
        val metadata = Metadata.manualEntry(clientRecordId = clientId, clientRecordVersion = version)
        val startTime = start.toInstant()
        val endTime = end.toInstant()
        return when (kind) {
            Kind.STEPS -> StepsRecord(
                startTime = startTime, startZoneOffset = start.offset,
                endTime = endTime, endZoneOffset = end.offset,
                metadata = metadata, count = checkNotNull(count),
            )
            Kind.SLEEP -> SleepSessionRecord(
                startTime = startTime, startZoneOffset = start.offset,
                endTime = endTime, endZoneOffset = end.offset, metadata = metadata,
            )
            Kind.EXERCISE -> ExerciseSessionRecord(
                startTime = startTime, startZoneOffset = start.offset,
                endTime = endTime, endZoneOffset = end.offset,
                metadata = metadata, exerciseType = checkNotNull(exerciseType),
            )
        }
    }
}

internal data class SeedDataset(
    val datasetId: String,
    val observationCutoff: OffsetDateTime,
    val records: List<SeedEntry>,
) {
    fun requireNotFuture(now: Instant) {
        require(records.none { it.end.toInstant() > now }) {
            "The fixture ends at $observationCutoff. Wait until the phone's real time reaches the cutoff."
        }
    }
}

internal fun loadCanonicalAsset(bytes: ByteArray): SeedDataset {
    val sha256 = MessageDigest.getInstance("SHA-256").digest(bytes).joinToString("") {
        (it.toInt() and 0xff).toString(16).padStart(2, '0')
    }
    require(sha256 == ASSET_SHA256) { "Bundled fixture checksum mismatch. No operation was run." }
    return parseDataset(bytes.decodeToString(throwOnInvalidSequence = true))
}

internal fun parseDataset(text: String): SeedDataset {
    val root = JsonReader(StringReader(text)).use { reader ->
        reader.strictness = Strictness.STRICT
        val value = JsonParser.parseReader(reader).objectValue()
        require(reader.peek() == JsonToken.END_DOCUMENT) { "Expected a single JSON document." }
        value
    }
    root.requireFields(
        setOf("schema_version", "synthetic", "timezone", "dataset_id", "seed", "calendar_window",
            "observation_cutoff", "records"),
    )
    require(root.integer("schema_version") == 1L) { "Unsupported fixture schema." }
    require(root["synthetic"].let { it.isJsonPrimitive && it.asJsonPrimitive.isBoolean && it.asBoolean }) {
        "Expected a synthetic fixture."
    }
    require(root.string("timezone") == "Europe/Budapest") { "Unsupported fixture timezone." }
    val zone = ZoneId.of("Europe/Budapest")
    val datasetId = root.string("dataset_id")
    require(datasetId == "warren-demo-student-2026-v1") { "Unexpected dataset identifier." }
    require(root.integer("seed") == 20261205L) { "Unexpected fixture seed." }
    val calendar = root["calendar_window"].objectValue()
    calendar.requireFields(setOf("start", "end_inclusive", "source"))
    val firstDay = LocalDate.parse(calendar.string("start"))
    val lastDay = LocalDate.parse(calendar.string("end_inclusive"))
    calendar.string("source")
    require(firstDay == LocalDate.of(2026, 9, 1) && lastDay == LocalDate.of(2026, 12, 5)) {
        "Unexpected fixture dates."
    }
    val cutoff = root.timestamp("observation_cutoff", zone)
    require(cutoff == OffsetDateTime.parse("2026-12-05T19:00:00+01:00")) {
        "Unexpected fixture observation cutoff."
    }
    val array = root["records"]
    require(array.isJsonArray && !array.asJsonArray.isEmpty) { "Expected fixture records." }
    val ids = HashSet<String>()
    val records = array.asJsonArray.map { element ->
        val row = element.objectValue()
        val kind = Kind.entries.firstOrNull { it.wire == row.string("kind") }
        requireNotNull(kind) { "Unknown record kind." }
        row.requireFields(
            setOf("kind", "client_record_id", "client_record_version", "start", "end") +
                listOfNotNull(kind.extraField),
        )
        val id = row.string("client_record_id")
        require(id.matches(Regex("wd26-v1-${kind.wire}-[a-z0-9-]{1,60}")) && ids.add(id)) {
            "Invalid or duplicate fixture record identifier."
        }
        val version = row.integer("client_record_version")
        require(version == 1L) { "Unsupported fixture record version." }
        val start = row.timestamp("start", zone)
        val end = row.timestamp("end", zone)
        require(start.toInstant() < end.toInstant()) { "Expected a positive record interval." }
        val earliestDay = if (kind == Kind.SLEEP) firstDay.minusDays(1) else firstDay
        require(start.toLocalDate() >= earliestDay && end.toInstant() <= cutoff.toInstant()) {
            "Record lies outside the bundled observation window."
        }
        val count = if (kind == Kind.STEPS) row.integer("count").also {
            require(it in 1..1_000_000) { "Invalid step count." }
        } else null
        val exerciseType = if (kind == Kind.EXERCISE) exerciseType(row.string("exercise_type")) else null
        SeedEntry(kind, id, version, start, end, count, exerciseType)
    }
    records.groupBy { it.kind }.values.forEach { group ->
        val ordered = group.sortedBy { it.start.toInstant() }
        require(ordered.zipWithNext().none { (earlier, later) ->
            earlier.end.toInstant() > later.start.toInstant()
        }) { "Overlapping intervals for the same record kind." }
    }
    return SeedDataset(datasetId, cutoff, records)
}

private fun exerciseType(value: String): Int = when (value) {
    "running" -> ExerciseSessionRecord.EXERCISE_TYPE_RUNNING
    "strength_training" -> ExerciseSessionRecord.EXERCISE_TYPE_STRENGTH_TRAINING
    "stretching" -> ExerciseSessionRecord.EXERCISE_TYPE_STRETCHING
    else -> throw IllegalArgumentException("Unknown exercise type.")
}

private fun JsonElement.objectValue(): JsonObject {
    require(isJsonObject) { "Expected a JSON object." }
    return asJsonObject
}

private fun JsonObject.requireFields(fields: Set<String>) {
    require(keySet() == fields) { "Unexpected or missing fixture fields." }
}

private fun JsonObject.string(key: String): String {
    val item = get(key)
    require(item != null && item.isJsonPrimitive && item.asJsonPrimitive.isString) { "Expected a string field." }
    return item.asString
}

private fun JsonObject.integer(key: String): Long {
    val item = get(key)
    require(item != null && item.isJsonPrimitive && item.asJsonPrimitive.isNumber) {
        "Expected an integer field."
    }
    return item.asString.toLongOrNull() ?: throw IllegalArgumentException("Expected an integer field.")
}

private fun JsonObject.timestamp(key: String, zone: ZoneId): OffsetDateTime {
    val value = OffsetDateTime.parse(string(key))
    require(value.offset in zone.rules.getValidOffsets(value.toLocalDateTime())) {
        "Timestamp offset is invalid in the fixture timezone."
    }
    return value
}
