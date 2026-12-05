package com.warren.financenotifications

import android.app.Notification
import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification

class FixtureNotificationListener : NotificationListenerService() {
    private lateinit var capture: CaptureRuntime
    private var connection: Any? = null

    override fun onCreate() {
        super.onCreate()
        capture = CaptureRuntime.get(applicationContext)
    }

    override fun onListenerConnected() {
        super.onListenerConnected()
        connection = capture.connected()
    }

    override fun onListenerDisconnected() {
        capture.disconnected(connection)
        connection = null
        super.onListenerDisconnected()
    }

    override fun onDestroy() {
        capture.disconnected(connection)
        super.onDestroy()
    }

    override fun onNotificationPosted(sbn: StatusBarNotification) {
        val event = inspectFixture(sbn.packageName, { capture.lease(connection) }) { lease ->
            snapshot(sbn, lease)
        } ?: return
        capture.enqueue(event)
    }

    private fun snapshot(sbn: StatusBarNotification, lease: CaptureLease): FixtureEvent? {
        val observed = sbn.postTime
        if (observed < lease.cutoffMillis || !capture.authorizeCapture(lease)) return null
        val captured = System.currentTimeMillis()
        fun rejection(reason: Rejection) = FixtureEvent(lease, observed, captured, rejection = reason)
        if (observed <= 0 || observed > captured) return rejection(Rejection.INVALID_EVENT)

        return try {
            val notification = sbn.notification
            if (notification.flags and Notification.FLAG_GROUP_SUMMARY != 0) {
                return rejection(Rejection.GROUP_SUMMARY)
            }
            val key = sbn.key
            if (key.isEmpty() || key.length > 512) return rejection(Rejection.INVALID_EVENT)
            val extras = notification.extras ?: return rejection(Rejection.UNRECOGNIZED_FORMAT)
            val title = extras.getCharSequence(Notification.EXTRA_TITLE)?.boundedString()
            if (title != FIXTURE_TITLE) return rejection(Rejection.UNRECOGNIZED_FORMAT)
            val text = extras.getCharSequence(Notification.EXTRA_TEXT)?.boundedString()
            FixtureEvent(lease, observed, captured, hashIdentity(key), title, text)
        } catch (_: RuntimeException) {
            rejection(Rejection.INVALID_EVENT)
        }
    }

    private fun CharSequence.boundedString(): String? = if (length <= MAX_FIXTURE_TEXT) toString() else null
}
