package com.warren.financenotifications

import android.app.NotificationManager
import android.content.ComponentName
import android.content.Context
import android.os.SystemClock
import java.security.SecureRandom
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

internal data class CaptureLease(
    val generation: Long, val cutoffMillis: Long, val connection: Any, val source: RealSource? = null,
)
internal data class FixtureEvent(
    val lease: CaptureLease,
    val observedMillis: Long,
    val capturedMillis: Long,
    val keyHash: String? = null,
    val title: String? = null,
    val text: String? = null,
    val rejection: Rejection? = null,
    val normalized: Purchase? = null,
)

internal data class NativeReply(
    val fields: Map<String, Any?>, val privateGeneration: Long? = null, val privateSource: RealSource? = null,
)

private class OutcomeCounters {
    val dropped = AtomicLong()
    val failed = AtomicLong()
}

private class Consent(val generation: Long, val cutoffMillis: Long, val enabled: Boolean) {
    val outcomes = OutcomeCounters()
}

private class Pilot(
    val window: PilotWindow,
    val outcomes: Map<RealSource, OutcomeCounters> = window.sources.associateWith { OutcomeCounters() },
)

internal class CaptureRuntime private constructor(context: Context) {
    private val lock = Any()
    private val settings = context.getSharedPreferences("warren-notification-synthetic-consent-v1", Context.MODE_PRIVATE)
    private val manager = context.getSystemService(NotificationManager::class.java)
    private val listener = ComponentName(context, FixtureNotificationListener::class.java)
    private val store = ObservationStore(context)
    private val realStores = RealSource.entries.associateWith { ObservationStore(context, it) }
    private val worker = boundedWorker(64, "warren-notification-capture")
    private val random = SecureRandom()

    @Volatile
    private var consent = Consent(
        settings.getLong("generation", 0), settings.getLong("cutoff_ms", Long.MAX_VALUE),
        settings.getString("source_mode", "off") == SYNTHETIC_MODE,
    )

    @Volatile private var pilot: Pilot? = null
    @Volatile private var connection: Any? = null
    @Volatile private var lastConnectionMillis: Long? = null

    fun connected(): Any = synchronized(lock) {
        pilot = null
        val token = Any()
        lastConnectionMillis = System.currentTimeMillis()
        connection = token
        token
    }

    fun disconnected(token: Any?) = synchronized(lock) {
        if (token != null && connection === token) {
            connection = null
            pilot = null
        }
    }

    private fun granted(): Boolean = try {
        manager?.isNotificationListenerAccessGranted(listener) == true
    } catch (_: RuntimeException) {
        false
    }

    fun authorizeRead(generation: Long, source: RealSource? = null): Boolean {
        if (source == null) {
            val current = consent
            return stillAuthorized(generation, current.generation, current.enabled, granted())
        }
        val current = activePilot()?.window ?: return false
        return current.generation == generation && current.permits(source, SystemClock.elapsedRealtime()) && granted()
    }

    fun lease(token: Any?, source: RealSource? = null): CaptureLease? {
        if (token == null || connection !== token) return null
        val lease = if (source == null) {
            val current = consent
            CaptureLease(current.generation, current.cutoffMillis, token)
        } else {
            val current = activePilot()?.window ?: return null
            CaptureLease(current.generation, current.cutoffMillis, token, source)
        }
        return lease.takeIf(::authorizeCapture)
    }

    fun authorizeCapture(lease: CaptureLease): Boolean =
        connection === lease.connection && authorizeRead(lease.generation, lease.source)

    fun enqueue(event: FixtureEvent) {
        val source = event.lease.source
        val outcomes = if (source == null) consent.outcomes else pilot?.outcomes?.get(source) ?: return
        if (!authorizeCapture(event.lease)) return
        val accepted = offer(worker) {
            if (!authorizeCapture(event.lease)) return@offer
            try {
                val purchase = if (source == null && event.rejection == null) {
                    parseSyntheticPurchase(event.title, event.text)
                } else {
                    event.normalized
                }
                val rejection = event.rejection ?: if (purchase == null) Rejection.UNRECOGNIZED_FORMAT else null
                synchronized(lock) {
                    storeFor(source).record(event, purchase, rejection) { authorizeCapture(event.lease) }
                }
            } catch (_: RuntimeException) {
                if (authorizeCapture(event.lease)) outcomes.failed.incrementAndGet()
            }
        }
        if (!accepted && authorizeCapture(event.lease)) outcomes.dropped.incrementAndGet()
    }

    fun status(): NativeReply = synchronized(lock) { statusLocked() }

    fun realStatus(source: RealSource): NativeReply = synchronized(lock) { statusLocked(source) }

    fun enable(): NativeReply = synchronized(lock) {
        if (activePilot() != null) return@synchronized NativeReply(envelope("denied"))
        if (!consent.enabled) {
            replaceConsent(Consent(Math.incrementExact(consent.generation), System.currentTimeMillis(), true))
        }
        statusLocked()
    }

    fun clear(): NativeReply = synchronized(lock) {
        if (activePilot() != null) return@synchronized NativeReply(envelope("denied"))
        // Disable first so failed cleanup cannot make old rows visible.
        replaceConsent(Consent(Math.incrementExact(consent.generation), Long.MAX_VALUE, false))
        worker.queue.clear()
        store.clear()
        statusLocked()
    }

    fun startPilot(sources: Set<RealSource>): NativeReply = synchronized(lock) {
        if (sources.isEmpty() || consent.enabled || activePilot() != null || connection == null || !granted()) {
            return@synchronized NativeReply(envelope("denied"))
        }
        val generation = random.nextLong().ushr(1).coerceAtLeast(1L)
        val window = PilotWindow(
            sources, generation, System.currentTimeMillis(), SystemClock.elapsedRealtime() + PILOT_WINDOW_MS,
        )
        pilot = Pilot(window)
        NativeReply(envelope("ok"))
    }

    fun stopPilot(source: RealSource? = null, clear: Boolean = false): NativeReply = synchronized(lock) {
        val current = pilot
        pilot = if (source != null && current != null) {
            val remaining = current.window.sources - source
            if (remaining.isEmpty()) null else Pilot(current.window.copy(sources = remaining), current.outcomes - source)
        } else {
            null
        }
        if (clear) {
            if (source == null) realStores.values.forEach(ObservationStore::clear)
            else realStores.getValue(source).clear()
        }
        NativeReply(envelope("ok"))
    }

    fun read(beforeId: Long?, limit: Int, source: RealSource? = null): NativeReply = synchronized(lock) {
        val generation = if (source == null) consent.generation else activePilot()?.window?.generation
            ?: return@synchronized NativeReply(envelope("denied"))
        val page = storeFor(source).page(generation, System.currentTimeMillis(), beforeId, limit) {
            authorizeRead(generation, source)
        } ?: return@synchronized NativeReply(envelope("denied"))
        NativeReply(
            envelope("ok") + mapOf(
                "observations" to page.items.map { it.toWire(source) },
                "next_before_id" to page.nextBeforeId,
            ),
            privateGeneration = generation, privateSource = source,
        )
    }

    private fun activePilot(): Pilot? =
        pilot?.takeIf { !consent.enabled && SystemClock.elapsedRealtime() < it.window.expiresElapsed }

    private fun storeFor(source: RealSource?) = if (source == null) store else realStores.getValue(source)

    private fun statusLocked(source: RealSource? = null): NativeReply {
        val current = consent
        val real = if (source == null) null else activePilot()
        val enabled = if (source == null) current.enabled else real?.window?.sources?.contains(source) == true
        val generation = if (source == null) current.generation else real?.window?.generation
        val grant = granted()
        val counters = if (enabled && grant && generation != null) {
            storeFor(source).statusCounters(generation, System.currentTimeMillis()) { authorizeRead(generation, source) }
        } else {
            null
        }
        val reasons = Rejection.entries.filter { source != null || !it.realOnly }
            .associate { it.wire to (counters?.get(it.wire) ?: 0L) }
        val visible = counters != null
        val outcomes = if (source == null) current.outcomes else real?.outcomes?.get(source)
        val fields = envelope("ok") + mapOf(
            "consent" to enabled,
            "granted" to grant,
            "connected" to (connection != null),
            "source_mode" to if (!enabled) "off" else if (source == null) SYNTHETIC_MODE else REAL_MODE,
            "accepted" to (counters?.get("accepted") ?: 0L),
            "rejected" to reasons.values.sum(),
            "rejected_by_reason" to reasons,
            "duplicates" to (counters?.get("duplicates") ?: 0L),
            "ambiguous_updates" to (counters?.get("ambiguous_updates") ?: 0L),
            "dropped" to if (visible) outcomes?.dropped?.get() ?: 0L else 0L,
            "failed" to if (visible) outcomes?.failed?.get() ?: 0L else 0L,
            "last_capture_at" to counters?.get("last_capture_at")?.let(::timestamp),
            "last_connection_at" to lastConnectionMillis?.let(::timestamp),
        )
        val scopedFields = if (source == null) fields else fields + ("source" to source.wire)
        return NativeReply(scopedFields, if (visible) generation else null, source)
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
