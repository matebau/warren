package com.warren.devicecalendar

import android.Manifest
import android.content.ContentUris
import android.content.Context
import android.content.pm.PackageManager
import android.os.Handler
import android.os.Looper
import android.provider.BaseColumns
import android.provider.CalendarContract
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import io.flutter.embedding.engine.plugins.FlutterPlugin
import io.flutter.embedding.engine.plugins.activity.ActivityAware
import io.flutter.embedding.engine.plugins.activity.ActivityPluginBinding
import io.flutter.plugin.common.MethodCall
import io.flutter.plugin.common.MethodChannel
import io.flutter.plugin.common.PluginRegistry
import java.util.TimeZone
import java.util.concurrent.Executors

class WarrenDeviceCalendarPlugin : FlutterPlugin, ActivityAware {
    private lateinit var context: Context
    private lateinit var channel: MethodChannel
    private var activityBinding: ActivityPluginBinding? = null
    private var pendingPermissionResult: MethodChannel.Result? = null
    private val executor = Executors.newSingleThreadExecutor()
    private val mainHandler = Handler(Looper.getMainLooper())

    private val permissionListener = PluginRegistry.RequestPermissionsResultListener { requestCode, _, grantResults ->
        if (requestCode != REQUEST_READ_CALENDAR || pendingPermissionResult == null) {
            false
        } else {
            val callback = pendingPermissionResult!!
            pendingPermissionResult = null
            val granted = grantResults.isNotEmpty() && grantResults[0] == PackageManager.PERMISSION_GRANTED
            callback.success(mapOf("status" to if (granted) "granted" else "denied"))
            true
        }
    }

    override fun onAttachedToEngine(binding: FlutterPlugin.FlutterPluginBinding) {
        context = binding.applicationContext
        channel = MethodChannel(binding.binaryMessenger, "com.warren.devicecalendar/events")
        channel.setMethodCallHandler { call, result -> handleCall(call, result) }
    }

    override fun onDetachedFromEngine(binding: FlutterPlugin.FlutterPluginBinding) {
        channel.setMethodCallHandler(null)
        pendingPermissionResult = null
        executor.shutdownNow()
    }

    override fun onAttachedToActivity(binding: ActivityPluginBinding) {
        activityBinding = binding
        binding.addRequestPermissionsResultListener(permissionListener)
    }

    override fun onDetachedFromActivityForConfigChanges() {
        detachActivity()
    }

    override fun onReattachedToActivityForConfigChanges(binding: ActivityPluginBinding) {
        onAttachedToActivity(binding)
    }

    override fun onDetachedFromActivity() {
        detachActivity()
    }

    private fun detachActivity() {
        activityBinding?.removeRequestPermissionsResultListener(permissionListener)
        activityBinding = null
    }

    private fun hasPermission(): Boolean {
        return ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.READ_CALENDAR,
        ) == PackageManager.PERMISSION_GRANTED
    }

    private fun handleCall(call: MethodCall, result: MethodChannel.Result) {
        when (call.method) {
            "permissionStatus" -> {
                result.success(mapOf("status" to if (hasPermission()) "granted" else "denied"))
            }
            "requestPermission" -> {
                if (hasPermission()) {
                    result.success(mapOf("status" to "granted"))
                    return
                }
                val activity = activityBinding?.activity
                if (activity == null) {
                    result.success(mapOf("status" to "error", "message" to "No active Android activity."))
                    return
                }
                if (pendingPermissionResult != null) {
                    result.success(mapOf("status" to "busy"))
                    return
                }
                pendingPermissionResult = result
                ActivityCompat.requestPermissions(
                    activity,
                    arrayOf(Manifest.permission.READ_CALENDAR),
                    REQUEST_READ_CALENDAR,
                )
            }
            "readEvents" -> {
                if (!hasPermission()) {
                    result.success(mapOf("status" to "denied", "events" to emptyList<Map<String, Any>>()))
                    return
                }
                val nowMs = System.currentTimeMillis()
                val startMs = (call.argument<Number>("start_ms")?.toLong()) ?: (nowMs - 14L * DAY_MS)
                val endMs = (call.argument<Number>("end_ms")?.toLong()) ?: (nowMs + 45L * DAY_MS)
                val accountEmail = call.argument<String>("account_email")?.trim().orEmpty()
                executor.execute {
                    try {
                        val payload = queryDeviceEvents(startMs, endMs, accountEmail)
                        mainHandler.post { result.success(payload) }
                    } catch (exc: Exception) {
                        mainHandler.post {
                            result.success(mapOf(
                                "status" to "error",
                                "message" to (exc.message ?: "Failed to query device calendar."),
                            ))
                        }
                    }
                }
            }
            else -> result.success(mapOf("status" to "invalid_method"))
        }
    }

    private fun matchesEmailFilter(filterEmail: String, accountName: String, displayName: String): Boolean {
        if (filterEmail.isEmpty()) return true
        return accountName.equals(filterEmail, ignoreCase = true) ||
            displayName.equals(filterEmail, ignoreCase = true)
    }

    private fun queryDeviceEvents(startMs: Long, endMs: Long, accountEmail: String = ""): Map<String, Any> {
        val resolver = context.contentResolver
        val calendars = mutableListOf<String>()
        val accountsByCalendarId = mutableMapOf<Long, String>()
        val calProjection = arrayOf(
            BaseColumns._ID,
            CalendarContract.Calendars.CALENDAR_DISPLAY_NAME,
            CalendarContract.Calendars.ACCOUNT_NAME,
            CalendarContract.Calendars.VISIBLE,
        )
        resolver.query(
            CalendarContract.Calendars.CONTENT_URI,
            calProjection,
            "${CalendarContract.Calendars.VISIBLE} = 1",
            null,
            null,
        )?.use { cursor ->
            while (cursor.moveToNext()) {
                val displayName = cursor.getString(1)?.trim().orEmpty()
                val accountName = cursor.getString(2)?.trim().orEmpty()
                accountsByCalendarId[cursor.getLong(0)] = accountName
                if (!matchesEmailFilter(accountEmail, accountName, displayName)) {
                    continue
                }
                val label = when {
                    displayName.isNotEmpty() -> displayName
                    accountName.isNotEmpty() -> accountName
                    else -> continue
                }
                if (label !in calendars) {
                    calendars.add(label)
                }
            }
        }

        val uriBuilder = CalendarContract.Instances.CONTENT_URI.buildUpon()
        ContentUris.appendId(uriBuilder, startMs)
        ContentUris.appendId(uriBuilder, endMs)

        val projection = arrayOf(
            CalendarContract.Instances.EVENT_ID,
            CalendarContract.Instances.TITLE,
            CalendarContract.Instances.BEGIN,
            CalendarContract.Instances.END,
            CalendarContract.Instances.ALL_DAY,
            CalendarContract.Instances.EVENT_LOCATION,
            CalendarContract.Instances.CALENDAR_DISPLAY_NAME,
            CalendarContract.Instances.STATUS,
            CalendarContract.Instances.CALENDAR_ID,
        )
        val selection = "${CalendarContract.Instances.VISIBLE} = 1"
        val sortOrder = "${CalendarContract.Instances.BEGIN} ASC"

        val events = mutableListOf<Map<String, Any>>()
        resolver.query(uriBuilder.build(), projection, selection, null, sortOrder)?.use { cursor ->
            while (cursor.moveToNext() && events.size < MAX_EVENTS) {
                val statusVal = cursor.getInt(7)
                if (statusVal == CalendarContract.Events.STATUS_CANCELED) {
                    continue
                }
                val calName = cursor.getString(6)?.trim().orEmpty()
                val accountName = accountsByCalendarId[cursor.getLong(8)].orEmpty()
                if (!matchesEmailFilter(accountEmail, accountName, calName)) {
                    continue
                }
                val eventId = cursor.getLong(0)
                val title = cursor.getString(1)?.trim().orEmpty().ifEmpty { "Untitled event" }
                val beginMs = cursor.getLong(2)
                val endValMs = cursor.getLong(3)
                val allDay = cursor.getInt(4) == 1
                val location = cursor.getString(5)?.trim().orEmpty()

                events.add(mapOf(
                    "id" to "android:${eventId}:${beginMs}",
                    "title" to title,
                    "start_ms" to beginMs,
                    "end_ms" to if (endValMs > beginMs) endValMs else (beginMs + 3600_000L),
                    "is_all_day" to allDay,
                    "location" to location,
                    "calendar_name" to calName,
                    "account_name" to accountName,
                ))
            }
        }

        return mapOf(
            "status" to "ok",
            "timezone" to TimeZone.getDefault().id,
            "filtered_email" to accountEmail,
            "calendars" to calendars,
            "events" to events,
        )
    }

    companion object {
        private const val REQUEST_READ_CALENDAR = 44201
        private const val DAY_MS = 24L * 60L * 60L * 1000L
        private const val MAX_EVENTS = 500
    }
}
