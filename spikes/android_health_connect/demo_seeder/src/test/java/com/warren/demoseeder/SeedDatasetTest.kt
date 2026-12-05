package com.warren.demoseeder

import androidx.health.connect.client.records.ExerciseSessionRecord
import androidx.health.connect.client.records.Record
import androidx.health.connect.client.records.SleepSessionRecord
import androidx.health.connect.client.records.metadata.Metadata
import com.google.gson.JsonObject
import com.google.gson.JsonParser
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File
import java.time.Duration
import java.time.Instant
import java.time.ZoneOffset

class SeedDatasetTest {
    private val canonical by lazy { File("src/main/assets", ASSET_NAME).readBytes() }
    private val dataset by lazy { loadCanonicalAsset(canonical) }
    private val afterCutoff = Instant.parse("2026-12-05T18:00:00Z")

    @Test
    fun canonicalFixtureHashAndCounts() {
        assertEquals(505_003, canonical.size)
        assertEquals("warren-demo-student-2026-v1", dataset.datasetId)
        assertEquals(
            mapOf(Kind.STEPS to 2732, Kind.SLEEP to 92, Kind.EXERCISE to 49),
            dataset.records.groupingBy { it.kind }.eachCount(),
        )
        assertEquals(2873, dataset.records.map { it.clientId }.distinct().size)
        assertEquals(afterCutoff, dataset.records.maxOf { it.end.toInstant() })
    }

    @Test
    fun changedAssetFailsChecksumBeforeParsing() {
        val changed = canonical.copyOf()
        changed[changed.lastIndex] = ' '.code.toByte()
        assertThrows(IllegalArgumentException::class.java) { loadCanonicalAsset(changed) }
    }

    @Test
    fun rejectsUnsupportedSchemaNonSyntheticAndWrongTimezone() {
        reject { addProperty("schema_version", 2) }
        reject { addProperty("synthetic", false) }
        reject { addProperty("synthetic", "true") }
        reject { addProperty("timezone", "UTC") }
    }

    @Test
    fun rejectsDuplicateClientIdsAndInvalidVersions() {
        reject {
            rows()[1].asJsonObject.addProperty("client_record_id", rows()[0].asJsonObject["client_record_id"].asString)
        }
        reject { firstRecord().addProperty("client_record_version", 2) }
        reject { firstRecord().addProperty("client_record_version", "1") }
        reject { firstRecord().addProperty("client_record_id", "foreign-record") }
    }

    @Test
    fun rejectsInvalidFieldTypesCountAndExerciseType() {
        for (invalid in listOf(0, -1, 1_000_001, 4.5)) {
            reject { firstOf("steps").addProperty("count", invalid) }
        }
        reject { firstOf("steps").addProperty("count", "30") }
        reject { firstOf("exercise").addProperty("exercise_type", "cycling") }
        reject { firstOf("sleep").addProperty("title", "unexpected field") }
    }

    @Test
    fun rejectsInvalidDateOffsetIntervalOverlapAndCutoff() {
        reject { firstRecord().addProperty("start", "2026-09-01T07:55:00+01:00") }
        reject { firstRecord().addProperty("start", "2026-09-01T07:55:00") }
        reject { firstRecord().addProperty("end", firstRecord()["start"].asString) }
        reject { firstRecord().addProperty("end", "2026-12-05T19:01:00+01:00") }
        reject {
            val first = firstOf("steps")
            rows().add(first.deepCopy().apply { addProperty("client_record_id", "wd26-v1-steps-overlap") })
        }
    }

    @Test
    fun keepsOvernightAndDstOffsetsAndElapsedTime() {
        val overnight = dataset.records.first { it.kind == Kind.SLEEP && it.start.toLocalDate() != it.end.toLocalDate() }
        assertTrue(overnight.start.toInstant() < overnight.end.toInstant())
        val clockChange = dataset.records.single { it.start.offset != it.end.offset }
        val native = clockChange.toHealthRecord() as SleepSessionRecord
        assertEquals(ZoneOffset.ofHours(2), native.startZoneOffset)
        assertEquals(ZoneOffset.ofHours(1), native.endZoneOffset)
        assertEquals(Duration.ofMinutes(454), Duration.between(native.startTime, native.endTime))
        assertTrue(native.stages.isEmpty())
    }

    @Test
    fun usesNativeExerciseConstantsAndManualEntryMetadata() {
        val byType = dataset.records.filter { it.kind == Kind.EXERCISE }.map {
            val native = it.toHealthRecord() as ExerciseSessionRecord
            assertEquals(it.clientId, native.metadata.clientRecordId)
            assertEquals(1L, native.metadata.clientRecordVersion)
            assertEquals(Metadata.RECORDING_METHOD_MANUAL_ENTRY, native.metadata.recordingMethod)
            native.exerciseType
        }.toSet()
        assertEquals(
            setOf(
                ExerciseSessionRecord.EXERCISE_TYPE_RUNNING,
                ExerciseSessionRecord.EXERCISE_TYPE_STRENGTH_TRAINING,
                ExerciseSessionRecord.EXERCISE_TYPE_STRETCHING,
            ),
            byType,
        )
    }

    @Test
    fun refusesFutureRecordsBeforeAnyProviderCall() {
        val target = RecordingTarget()
        assertThrows(IllegalArgumentException::class.java) {
            runBlocking { seedDataset(dataset, afterCutoff.minusNanos(1), target) {} }
        }
        assertTrue(target.insertSizes.isEmpty())
    }

    @Test
    fun interruptedBatchRetryUsesTheSameIdsAndVersions() {
        val target = RecordingTarget()
        val progress = mutableListOf<Int>()
        target.stopAfter = 2
        assertThrows(SecurityException::class.java) {
            runBlocking { seedDataset(dataset, afterCutoff, target, progress::add) }
        }
        assertEquals(listOf(200, 400), progress)
        assertEquals(400, target.present.size)
        target.stopAfter = null
        runBlocking {
            seedDataset(dataset, afterCutoff, target) {}
            seedDataset(dataset, afterCutoff, target) {}
        }
        assertEquals(dataset.records.associate { it.clientId to 1L }, target.present)
        assertTrue(target.insertSizes.all { it in 1..BATCH_SIZE })
        assertEquals(32, target.insertSizes.size)
    }

    @Test
    fun exactCleanupTargetsBundledIdsInBoundedTypedBatches() = runBlocking {
        val target = RecordingTarget()
        seedDataset(dataset, afterCutoff, target) {}
        target.present["unrelated-test-id"] = 1L
        val progress = mutableListOf<Int>()
        removeDataset(dataset, target, progress::add)
        assertEquals(2873, progress.last())
        assertEquals(16, target.deletes.size)
        assertEquals(
            dataset.records.groupBy { it.kind }.mapValues { (_, entries) -> entries.map { it.clientId } },
            target.deletes.groupBy { it.first }.mapValues { (_, batches) -> batches.flatMap { it.second } },
        )
        assertTrue(target.deletes.all { it.second.size in 1..BATCH_SIZE })
        removeDataset(dataset, target) {}
        assertEquals(mapOf("unrelated-test-id" to 1L), target.present)
    }

    private fun reject(change: JsonObject.() -> Unit) {
        val root = JsonParser.parseString(canonical.decodeToString()).asJsonObject.apply(change)
        assertThrows(RuntimeException::class.java) { parseDataset(root.toString()) }
    }

    private fun JsonObject.rows() = getAsJsonArray("records")
    private fun JsonObject.firstRecord() = rows()[0].asJsonObject
    private fun JsonObject.firstOf(kind: String) = rows().first { it.asJsonObject["kind"].asString == kind }.asJsonObject

    private class RecordingTarget : SeedTarget {
        var stopAfter: Int? = null
        val insertSizes = mutableListOf<Int>()
        val present = mutableMapOf<String, Long>()
        val deletes = mutableListOf<Pair<Kind, List<String>>>()

        override suspend fun insert(batch: List<Record>) {
            if (insertSizes.size == stopAfter) throw SecurityException("synthetic test failure")
            insertSizes.add(batch.size)
            for (record in batch) {
                val metadata = record.metadata
                present.putIfAbsent(checkNotNull(metadata.clientRecordId), metadata.clientRecordVersion)
            }
        }

        override suspend fun delete(kind: Kind, clientIds: List<String>) {
            deletes.add(kind to clientIds)
            clientIds.forEach(present::remove)
        }
    }
}
