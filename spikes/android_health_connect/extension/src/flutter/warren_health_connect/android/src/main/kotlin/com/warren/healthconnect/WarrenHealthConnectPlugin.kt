package com.warren.healthconnect

import android.content.Context
import android.content.Intent
import androidx.health.connect.client.HealthConnectClient
import io.flutter.embedding.engine.plugins.FlutterPlugin
import io.flutter.embedding.engine.plugins.activity.ActivityAware
import io.flutter.embedding.engine.plugins.activity.ActivityPluginBinding
import io.flutter.plugin.common.MethodChannel
import io.flutter.plugin.common.PluginRegistry
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch
import java.time.DateTimeException

class WarrenHealthConnectPlugin : FlutterPlugin, ActivityAware {
    private lateinit var context: Context
    private lateinit var channel: MethodChannel
    private lateinit var scope: CoroutineScope
    private var activityBinding: ActivityPluginBinding? = null
    private data class PendingPermission(val metrics: List<HealthMetric>, val result: MethodChannel.Result)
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
                handle("metricStatus", mapOf("metrics" to pending.metrics.map { it.key }), pending.result)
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
        if (method !in setOf("metricStatus", "requestPermissions", "read")) {
            result.notImplemented()
            return
        }
        val metrics: List<HealthMetric>
        val window: HealthWindow?
        try {
            val args = requireNotNull(arguments as? Map<*, *>)
            val names = requireNotNull(args["metrics"] as? List<*>)
            require(names.isNotEmpty() && names.size <= HealthMetric.entries.size)
            metrics = names.map { name -> requireNotNull(HealthMetric.entries.find { it.key == name }) }
            require(metrics.distinct().size == metrics.size)
            val keys = if (method == "read") setOf("metrics", "start_date", "end_date") else setOf("metrics")
            require(args.keys.all { it in keys })
            window = if (method == "read") HealthWindow(args) else null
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
                if (window != null) {
                    result.success(readHealth(client, metrics, window))
                    return@launch
                }
                val granted = client.permissionController.getGrantedPermissions()
                val missing = metrics.map { it.permission }.filterNot(granted::contains)
                if (method == "requestPermissions" && missing.isNotEmpty()) {
                    launchPermissionRequest(metrics, missing, result)
                } else {
                    result.success(status("ok") + ("metrics" to metrics.associate { metric ->
                        metric.key to if (metric.permission in granted) "ready" else "denied"
                    }))
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (_: Exception) {
                result.success(status("error"))
            }
        }
    }

    @Suppress("DEPRECATION")
    private fun launchPermissionRequest(
        metrics: List<HealthMetric>, missing: List<String>, result: MethodChannel.Result,
    ) {
        val activity = activityBinding?.activity
        if (activity == null || pendingPermission != null) {
            result.success(status("error"))
            return
        }
        pendingPermission = PendingPermission(metrics, result)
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
