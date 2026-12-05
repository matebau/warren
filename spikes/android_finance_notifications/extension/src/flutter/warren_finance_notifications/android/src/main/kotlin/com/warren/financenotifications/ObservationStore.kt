package com.warren.financenotifications

import android.content.ContentValues
import android.content.Context
import android.database.sqlite.SQLiteDatabase
import android.database.sqlite.SQLiteOpenHelper
import java.time.Duration

internal data class Observation(
    val rowId: Long,
    val observationId: String,
    val observedMillis: Long,
    val capturedMillis: Long,
    val purchase: Purchase,
    val parserVersion: Int,
) {
    fun toWire(source: RealSource? = null) = mapOf(
        "observation_id" to observationId,
        "source_package" to (source?.packageName ?: FIXTURE_PACKAGE),
        "source_kind" to "notification",
        "source_mode" to if (source == null) SYNTHETIC_MODE else REAL_MODE,
        "observed_at" to timestamp(observedMillis),
        "capture_at" to timestamp(capturedMillis),
        "transaction_at" to null,
        "amount_minor" to purchase.amountMinor,
        "currency" to purchase.currency,
        "direction" to "outgoing",
        "merchant" to purchase.merchant,
        "card_alias" to null,
        "card_last4" to null,
        "status" to "provisional",
        "parser_version" to parserVersion,
        "delivery_kind" to "live",
    )
}

internal data class ObservationPage(val items: List<Observation>, val nextBeforeId: Long?)

internal class ObservationStore(context: Context, private val source: RealSource? = null) : SQLiteOpenHelper(
    context, "warren-notification-${source?.wire ?: SYNTHETIC_MODE}-v1.sqlite3", null, 1,
) {
    private val retentionMillis = Duration.ofDays(if (source == null) 30 else 1).toMillis()
    private val maxObservations = if (source == null) 500 else 100
    override fun onConfigure(db: SQLiteDatabase) {
        db.rawQuery("PRAGMA secure_delete = ON", null).use { it.moveToFirst() }
    }

    override fun onCreate(db: SQLiteDatabase) {
        db.execSQL(
            """CREATE TABLE observation (
                _id INTEGER PRIMARY KEY AUTOINCREMENT,
                generation INTEGER NOT NULL,
                key_hash TEXT NOT NULL,
                observation_id TEXT NOT NULL,
                observed_ms INTEGER NOT NULL,
                captured_ms INTEGER NOT NULL,
                currency TEXT NOT NULL CHECK(currency IN ('HUF','EUR','USD')),
                amount_minor INTEGER NOT NULL CHECK(amount_minor BETWEEN 1 AND 99999999999),
                merchant TEXT NOT NULL,
                parser_version INTEGER NOT NULL,
                UNIQUE (generation, key_hash),
                UNIQUE (generation, observation_id)
            )""",
        )
        db.execSQL(
            """CREATE TABLE counter (
                generation INTEGER NOT NULL,
                name TEXT NOT NULL,
                count INTEGER NOT NULL,
                PRIMARY KEY (generation, name)
            )""",
        )
    }

    override fun onUpgrade(db: SQLiteDatabase, oldVersion: Int, newVersion: Int) {
        throw IllegalStateException("Unsupported observation schema")
    }

    fun record(event: FixtureEvent, purchase: Purchase?, rejected: Rejection?, authorized: () -> Boolean) {
        val generation = event.lease.generation
        transaction(authorized) { db ->
            prune(db, generation, event.capturedMillis)
            if (rejected != null) {
                increment(db, generation, rejected.wire)
                return@transaction
            }

            val candidate = requireNotNull(purchase)
            val keyHash = requireNotNull(event.keyHash)
            val prior = db.query(
                "observation", arrayOf("currency", "amount_minor", "merchant"), "generation=? AND key_hash=?",
                arrayOf(generation.toString(), keyHash), null, null, null,
            ).use { cursor ->
                if (cursor.moveToFirst()) Purchase(cursor.getString(0), cursor.getLong(1), cursor.getString(2)) else null
            }
            when (classifyReplay(prior, candidate)) {
                Replay.DUPLICATE -> increment(db, generation, "duplicates")
                Replay.AMBIGUOUS_UPDATE -> increment(db, generation, "ambiguous_updates")
                Replay.NEW -> {
                    val values = ContentValues().apply {
                        put("generation", generation)
                        put("key_hash", keyHash)
                        put("observation_id", hashIdentity("$keyHash|"+event.observedMillis))
                        put("observed_ms", event.observedMillis)
                        put("captured_ms", event.capturedMillis)
                        put("currency", candidate.currency)
                        put("amount_minor", candidate.amountMinor)
                        put("merchant", candidate.merchant)
                        put("parser_version", PARSER_VERSION)
                    }
                    db.insertOrThrow("observation", null, values)
                    db.execSQL(
                        """DELETE FROM observation WHERE _id NOT IN
                            (SELECT _id FROM observation ORDER BY _id DESC LIMIT $maxObservations)""",
                    )
                    increment(db, generation, "accepted")
                    writeCounter(db, generation, "last_capture_at", event.capturedMillis)
                }
            }
        }
    }

    fun statusCounters(generation: Long, now: Long, authorized: () -> Boolean): Map<String, Long>? =
        transaction(authorized) { db ->
            prune(db, generation, now)
            db.query(
                "counter", arrayOf("name", "count"), "generation=?",
                arrayOf(generation.toString()), null, null, null,
            ).use { cursor ->
                buildMap {
                    while (cursor.moveToNext()) put(cursor.getString(0), cursor.getLong(1))
                }
            }
        }

    fun page(generation: Long, now: Long, beforeId: Long?, limit: Int, authorized: () -> Boolean): ObservationPage? =
        transaction(authorized) { db ->
            prune(db, generation, now)
            val selection = if (beforeId == null) "generation=?" else "generation=? AND _id<?"
            val args = listOfNotNull(generation, beforeId).map(Long::toString).toTypedArray()
            val rows = db.query(
                "observation", arrayOf("_id", "observation_id", "observed_ms", "captured_ms", "currency",
                    "amount_minor", "merchant", "parser_version"), selection, args, null, null, "_id DESC",
                (limit + 1).toString(),
            ).use { cursor ->
                buildList {
                    while (cursor.moveToNext()) add(Observation(
                        cursor.getLong(0), cursor.getString(1), cursor.getLong(2), cursor.getLong(3),
                        Purchase(cursor.getString(4), cursor.getLong(5), cursor.getString(6)), cursor.getInt(7),
                    ))
                }
            }
            val items = rows.take(limit)
            ObservationPage(items, if (rows.size > limit) items.last().rowId else null)
        }

    fun clear() {
        transaction({ true }) { db ->
            db.delete("observation", null, null)
            db.delete("counter", null, null)
        }
    }

    private fun prune(db: SQLiteDatabase, generation: Long, now: Long) {
        val cutoff = (now - retentionMillis).toString()
        if (source == null) {
            db.delete("observation", "generation<>? OR captured_ms<?", arrayOf(generation.toString(), cutoff))
        } else {
            db.delete("observation", "captured_ms<?", arrayOf(cutoff))
        }
        db.delete("counter", "generation<>?", arrayOf(generation.toString()))
    }

    private fun increment(db: SQLiteDatabase, generation: Long, name: String) {
        db.execSQL("INSERT OR IGNORE INTO counter VALUES (?, ?, 0)", arrayOf<Any>(generation, name))
        db.execSQL("UPDATE counter SET count=count+1 WHERE generation=? AND name=?", arrayOf<Any>(generation, name))
    }

    private fun writeCounter(db: SQLiteDatabase, generation: Long, name: String, value: Long) {
        db.execSQL("INSERT OR REPLACE INTO counter VALUES (?, ?, ?)", arrayOf<Any>(generation, name, value))
    }

    private inline fun <T> transaction(authorized: () -> Boolean, work: (SQLiteDatabase) -> T): T? {
        if (!authorized()) return null
        val db = writableDatabase
        db.beginTransaction()
        try {
            val result = work(db)
            if (!authorized()) return null
            db.setTransactionSuccessful()
            return result
        } finally {
            db.endTransaction()
        }
    }
}
