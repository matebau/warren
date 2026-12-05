package com.warren.demoseeder

import androidx.health.connect.client.records.Record
import java.time.Instant

internal const val BATCH_SIZE = 200

internal interface SeedTarget {
    suspend fun insert(batch: List<Record>)
    suspend fun delete(kind: Kind, clientIds: List<String>)
}

internal suspend fun seedDataset(
    dataset: SeedDataset,
    now: Instant,
    target: SeedTarget,
    progress: (Int) -> Unit,
) {
    dataset.requireNotFuture(now)
    val records = dataset.records.map { it.toHealthRecord() }
    var completed = 0
    for (batch in records.chunked(BATCH_SIZE)) {
        target.insert(batch)
        completed += batch.size
        progress(completed)
    }
}

internal suspend fun removeDataset(dataset: SeedDataset, target: SeedTarget, progress: (Int) -> Unit) {
    var completed = 0
    for ((kind, entries) in dataset.records.groupBy { it.kind }) {
        for (batch in entries.chunked(BATCH_SIZE)) {
            target.delete(kind, batch.map { it.clientId })
            completed += batch.size
            progress(completed)
        }
    }
}
