package com.warren.healthconnect

import android.content.Context
import android.content.Intent
import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.HealthConnectFeatures
import androidx.health.connect.client.permission.HealthPermission
import io.flutter.embedding.engine.plugins.FlutterPlugin
import io.flutter.embedding.engine.plugins.activity.ActivityAware
import io.flutter.embedding.engine.plugins.activity.ActivityPluginBinding
import io.flutter.plugin.common.MethodChannel
import io.flutter.plugin.common.PluginRegistry
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.TimeoutCancellationException
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeout
import java.time.DateTimeException
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId

internal const val HISTORY_PERMISSION = HealthPermission.PERMISSION_READ_HEALTH_DATA_HISTORY

class WarrenHealthConnectPlugin : FlutterPlugin, ActivityAware {
    private lateinit var context: Context
    private lateinit var channel: MethodChannel
    private lateinit var scope: CoroutineScope
    private var activityBinding: ActivityPluginBinding? = null
    private data class PendingPermission(
        val metrics: List<HealthMetric>, val history: Boolean, val result: MethodChannel.Result,
    )
    private var pendingPermission: PendingPermission? = null

    private val listener = PluginRegistry.ActivityResultListener { requestCode, resultCode, _ ->
        if (requestCode != REQUEST_PERMISSIONS || pendingPermission == null) {
            false
        } else {
            val pending = checkNotNull(pendingPermission)
            pendingPermission = null
            if (resultCode == StepsPermissionActivity.ERROR) {
                pending.result.success(status("error"))
            } else {
                if (pending.history) handle("accessSnapshot", null, pending.result)
                else handle("metricStatus", mapOf("metrics" to pending.metrics.map { it.key }), pending.result)
            }
            true
        }
    }

    override fun onAttachedToEngine(binding: FlutterPlugin.FlutterPluginBinding) {
        context = binding.applicationContext
        scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
        channel = MethodChannel(binding.binaryMessenger, "com.warren.healthconnect/steps")
        channel.setMethodCallHandler { call, result -> handle(call.method, call.arguments, result) }
    }

    override fun onDetachedFromEngine(binding: FlutterPlugin.FlutterPluginBinding) {
        channel.setMethodCallHandler(null)
        pendingPermission = null
        scope.cancel()
    }

    private fun handle(method: String, arguments: Any?, result: MethodChannel.Result) {
        val historyCall = method in setOf("accessSnapshot", "requestHistoryPermission")
        val aggregatesOnly = method == "readAggregates"
        val rawSleep = method == "readSleepSessions"
        val read = method == "read" || aggregatesOnly || rawSleep
        if (!historyCall && !read && method !in setOf("metricStatus", "requestPermissions")) {
            result.notImplemented()
            return
        }
        var metrics = HealthMetric.entries.toList()
        var window: HealthWindow? = null
        var source: HealthSource? = null
        var authorizedStart: LocalDate? = null
        try {
            if (historyCall) {
                require(arguments == null)
            } else {
                val args = requireNotNull(arguments as? Map<*, *>)
                if (!rawSleep) {
                    val names = requireNotNull(args["metrics"] as? List<*>)
                    require(names.isNotEmpty() && names.size <= HealthMetric.entries.size)
                    metrics = names.map { name -> requireNotNull(HealthMetric.entries.find { it.key == name }) }
                    require(metrics.distinct().size == metrics.size)
                }
                val keys = when {
                    rawSleep -> setOf("start_date", "end_date", "source_mode", "authorized_start")
                    aggregatesOnly -> setOf("metrics", "start_date", "end_date", "toolbox_only", "source_mode")
                    read -> setOf("metrics", "start_date", "end_date", "source_mode")
                    else -> setOf("metrics")
                }
                require(args.keys.all { it in keys })
                if (read) {
                    val zone = ZoneId.systemDefault()
                    val today = Instant.now().atZone(zone).toLocalDate()
                    window = HealthWindow(args, zone, today)
                    source = HealthSource.scope(args, aggregatesOnly)
                    if (rawSleep) {
                        require(args.keys == keys && source != null)
                        authorizedStart = args["authorized_start"]?.let(::parseHealthDate)
                        require(authorizedStart == null || authorizedStart <= today)
                    }
                    if (aggregatesOnly) {
                        require(args.containsKey("start_date") && args.containsKey("end_date"))
                    }
                    require((!aggregatesOnly && source == null) || window.start >= today.minusDays(90))
                }
            }
        } catch (_: IllegalArgumentException) {
            result.success(status("invalid_input"))
            return
        } catch (_: DateTimeException) {
            result.success(status("invalid_input"))
            return
        }

        scope.launch {
            try {
                when (HealthConnectClient.getSdkStatus(context)) {
                    HealthConnectClient.SDK_AVAILABLE -> Unit
                    HealthConnectClient.SDK_UNAVAILABLE_PROVIDER_UPDATE_REQUIRED -> {
                        result.success(status("update_required"))
                        return@launch
                    }
                    else -> {
                        result.success(status("unavailable"))
                        return@launch
                    }
                }

                val client = HealthConnectClient.getOrCreate(context)
                val query = window
                if (query != null) {
                    result.success(withTimeout(80_000) {
                        if (rawSleep) readSleepSessions(client, query, checkNotNull(source), authorizedStart)
                        else readHealth(client, metrics, query, aggregatesOnly, source)
                    })
                    return@launch
                }
                val granted = client.permissionController.getGrantedPermissions()
                if (historyCall) {
                    val history = when {
                        client.features.getFeatureStatus(HealthConnectFeatures.FEATURE_READ_HEALTH_DATA_HISTORY) !=
                            HealthConnectFeatures.FEATURE_STATUS_AVAILABLE -> "unsupported"
                        HISTORY_PERMISSION in granted -> "ready"
                        else -> "denied"
                    }
                    if (method == "requestHistoryPermission" && history == "denied") {
                        launchPermissionRequest(metrics, listOf(HISTORY_PERMISSION), result, history = true)
                    } else {
                        val now = Instant.now()
                        val zone = ZoneId.systemDefault()
                        val local = now.atZone(zone)
                        val basicStart = conservativeBasicStart(now, zone)
                        result.success(status("ok") + mapOf(
                            "history" to history, "timezone" to zone.id,
                            "today" to local.toLocalDate().toString(), "basic_start" to basicStart.toString(),
                            "metrics" to metrics.associate { it.key to if (it.permission in granted) "ready" else "denied" },
                        ))
                    }
                    return@launch
                }
                val missing = metrics.map { it.permission }.filterNot(granted::contains)
                if (method == "requestPermissions" && missing.isNotEmpty()) {
                    launchPermissionRequest(metrics, missing, result)
                } else {
                    result.success(status("ok") + ("metrics" to metrics.associate { metric ->
                        metric.key to if (metric.permission in granted) "ready" else "denied"
                    }))
                }
            } catch (_: TimeoutCancellationException) {
                result.success(status("error"))
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (_: Exception) {
                result.success(status("error"))
            }
        }
    }

    @Suppress("DEPRECATION")
    private fun launchPermissionRequest(
        metrics: List<HealthMetric>, missing: List<String>, result: MethodChannel.Result, history: Boolean = false,
    ) {
        val activity = activityBinding?.activity
        if (activity == null || pendingPermission != null) {
            result.success(status("error"))
            return
        }
        pendingPermission = PendingPermission(metrics, history, result)
        try {
            val intent = Intent(activity, StepsPermissionActivity::class.java)
                .putStringArrayListExtra(StepsPermissionActivity.PERMISSIONS, ArrayList(missing))
            activity.startActivityForResult(intent, REQUEST_PERMISSIONS)
        } catch (_: RuntimeException) {
            pendingPermission = null
            result.success(status("error"))
        }
    }

    override fun onAttachedToActivity(binding: ActivityPluginBinding) {
        activityBinding = binding
        binding.addActivityResultListener(listener)
    }

    override fun onDetachedFromActivityForConfigChanges() {
        activityBinding?.removeActivityResultListener(listener)
        activityBinding = null
    }

    override fun onReattachedToActivityForConfigChanges(binding: ActivityPluginBinding) {
        onAttachedToActivity(binding)
    }

    override fun onDetachedFromActivity() {
        onDetachedFromActivityForConfigChanges()
        pendingPermission?.result?.success(status("error"))
        pendingPermission = null
    }

    private fun status(value: String): Map<String, Any> = mapOf("schema_version" to 1, "status" to value)

    private companion object {
        const val REQUEST_PERMISSIONS = 1326
    }
}
