package com.warren.financenotifications

import android.app.NotificationManager
import android.content.ComponentName
import android.content.Context
import java.util.concurrent.ArrayBlockingQueue
import java.util.concurrent.RejectedExecutionException
import java.util.concurrent.ThreadPoolExecutor
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicLong

internal fun envelope(status: String) = mapOf("schema_version" to 1, "status" to status)

internal fun boundedWorker(capacity: Int, name: String) = ThreadPoolExecutor(
    1, 1, 0, TimeUnit.MILLISECONDS, ArrayBlockingQueue(capacity),
    { runnable -> Thread(runnable, name) }, ThreadPoolExecutor.AbortPolicy(),
)

internal fun offer(worker: ThreadPoolExecutor, task: Runnable): Boolean = try {
    worker.execute(task)
    true
} catch (_: RejectedExecutionException) {
    false
}

internal data class CaptureLease(val generation: Long, val cutoffMillis: Long, val connection: Any)
internal data class FixtureEvent(
    val lease: CaptureLease,
    val observedMillis: Long,
    val capturedMillis: Long,
    val keyHash: String? = null,
    val title: String? = null,
    val text: String? = null,
    val rejection: Rejection? = null,
)

internal data class NativeReply(val fields: Map<String, Any?>, val privateGeneration: Long? = null)

private class Consent(val generation: Long, val cutoffMillis: Long, val enabled: Boolean) {
    val dropped = AtomicLong()
    val failed = AtomicLong()
}

internal class CaptureRuntime private constructor(context: Context) {
    private val lock = Any()
    private val settings = context.getSharedPreferences("warren-notification-synthetic-consent-v1", Context.MODE_PRIVATE)
    private val manager = context.getSystemService(NotificationManager::class.java)
    private val listener = ComponentName(context, FixtureNotificationListener::class.java)
    private val store = ObservationStore(context)
    private val worker = boundedWorker(64, "warren-fixture-capture")

    @Volatile
    private var consent = Consent(
        settings.getLong("generation", 0), settings.getLong("cutoff_ms", Long.MAX_VALUE),
        settings.getString("source_mode", "off") == SYNTHETIC_MODE,
    )

    @Volatile private var connection: Any? = null
    @Volatile private var lastConnectionMillis: Long? = null

    fun connected(): Any {
        val token = Any()
        lastConnectionMillis = System.currentTimeMillis()
        connection = token
        return token
    }

    fun disconnected(token: Any?) {
        if (token != null && connection === token) connection = null
    }

    private fun granted(): Boolean = try {
        manager?.isNotificationListenerAccessGranted(listener) == true
    } catch (_: RuntimeException) {
        false
    }

    fun authorizeRead(generation: Long): Boolean {
        val current = consent
        return stillAuthorized(generation, current.generation, current.enabled, granted())
    }

    fun lease(token: Any?): CaptureLease? {
        val current = consent
        if (token == null || connection !== token || !current.enabled || !granted()) return null
        return CaptureLease(current.generation, current.cutoffMillis, token)
    }

    fun authorizeCapture(lease: CaptureLease): Boolean =
        connection === lease.connection && authorizeRead(lease.generation)

    fun enqueue(event: FixtureEvent) {
        val current = consent
        if (event.lease.generation != current.generation || !authorizeCapture(event.lease)) return
        val accepted = offer(worker) {
            if (!authorizeCapture(event.lease)) return@offer
            try {
                val purchase = if (event.rejection == null) parseSyntheticPurchase(event.title, event.text) else null
                val rejection = event.rejection ?: if (purchase == null) Rejection.UNRECOGNIZED_FORMAT else null
                synchronized(lock) {
                    store.record(event, purchase, rejection) { authorizeCapture(event.lease) }
                }
            } catch (_: RuntimeException) {
                if (authorizeCapture(event.lease)) current.failed.incrementAndGet()
            }
        }
        if (!accepted && authorizeCapture(event.lease)) current.dropped.incrementAndGet()
    }

    fun status(): NativeReply = synchronized(lock) { statusLocked() }

    fun enable(): NativeReply = synchronized(lock) {
        if (!consent.enabled) {
            replaceConsent(Consent(Math.incrementExact(consent.generation), System.currentTimeMillis(), true))
        }
        statusLocked()
    }

    fun clear(): NativeReply = synchronized(lock) {
        // Disable first so failed cleanup cannot make old rows visible.
        replaceConsent(Consent(Math.incrementExact(consent.generation), Long.MAX_VALUE, false))
        worker.queue.clear()
        store.clear()
        statusLocked()
    }

    fun read(beforeId: Long?, limit: Int): NativeReply = synchronized(lock) {
        val generation = consent.generation
        val page = store.page(generation, System.currentTimeMillis(), beforeId, limit) { authorizeRead(generation) }
            ?: return@synchronized NativeReply(envelope("denied"))
        NativeReply(
            envelope("ok") + mapOf(
                "observations" to page.items.map(Observation::toWire),
                "next_before_id" to page.nextBeforeId,
            ),
            privateGeneration = generation,
        )
    }

    private fun statusLocked(): NativeReply {
        val current = consent
        val grant = granted()
        val counters = if (current.enabled && grant) {
            store.statusCounters(current.generation, System.currentTimeMillis()) { authorizeRead(current.generation) }
        } else {
            null
        }
        val reasons = Rejection.entries.associate { it.wire to (counters?.get(it.wire) ?: 0L) }
        val visible = counters != null
        return NativeReply(
            envelope("ok") + mapOf(
                "consent" to current.enabled,
                "granted" to grant,
                "connected" to (connection != null),
                "source_mode" to if (current.enabled) SYNTHETIC_MODE else "off",
                "accepted" to (counters?.get("accepted") ?: 0L),
                "rejected" to reasons.values.sum(),
                "rejected_by_reason" to reasons,
                "duplicates" to (counters?.get("duplicates") ?: 0L),
                "ambiguous_updates" to (counters?.get("ambiguous_updates") ?: 0L),
                "dropped" to if (visible) current.dropped.get() else 0L,
                "failed" to if (visible) current.failed.get() else 0L,
                "last_capture_at" to counters?.get("last_capture_at")?.let(::timestamp),
                "last_connection_at" to lastConnectionMillis?.let(::timestamp),
            ),
            privateGeneration = if (visible) current.generation else null,
        )
    }

    private fun replaceConsent(next: Consent) {
        // The in-memory gate changes before any blocking preference write.
        if (!next.enabled) consent = next
        check(settings.edit()
            .putLong("generation", next.generation)
            .putLong("cutoff_ms", next.cutoffMillis)
            .putString("source_mode", if (next.enabled) SYNTHETIC_MODE else "off")
            .commit())
        consent = next
    }

    companion object {
        @Volatile private var instance: CaptureRuntime? = null

        fun get(context: Context): CaptureRuntime = instance ?: synchronized(this) {
            instance ?: CaptureRuntime(context.applicationContext).also { instance = it }
        }
    }
}
