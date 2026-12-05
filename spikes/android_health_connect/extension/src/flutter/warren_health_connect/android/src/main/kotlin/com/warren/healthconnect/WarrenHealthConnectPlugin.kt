package com.warren.healthconnect

import android.content.Context
import android.content.Intent
import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.permission.HealthPermission
import androidx.health.connect.client.records.StepsRecord
import androidx.health.connect.client.request.AggregateRequest
import androidx.health.connect.client.time.TimeRangeFilter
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
import java.time.LocalDate
import java.time.ZoneId

internal val readStepsPermission = HealthPermission.getReadPermission(StepsRecord::class)

class WarrenHealthConnectPlugin : FlutterPlugin, ActivityAware {
    private lateinit var context: Context
    private lateinit var channel: MethodChannel
    private lateinit var scope: CoroutineScope
    private var activityBinding: ActivityPluginBinding? = null
    private var permissionResult: MethodChannel.Result? = null

    private val listener = PluginRegistry.ActivityResultListener { requestCode, resultCode, _ ->
        if (requestCode != REQUEST_STEPS || permissionResult == null) {
            false
        } else {
            val result = checkNotNull(permissionResult)
            permissionResult = null
            if (resultCode == StepsPermissionActivity.ERROR) {
                result.success(status("error"))
            } else {
                handle("status", result)
            }
            true
        }
    }

    override fun onAttachedToEngine(binding: FlutterPlugin.FlutterPluginBinding) {
        context = binding.applicationContext
        scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
        channel = MethodChannel(binding.binaryMessenger, "com.warren.healthconnect/steps")
        channel.setMethodCallHandler { call, result -> handle(call.method, result) }
    }

    override fun onDetachedFromEngine(binding: FlutterPlugin.FlutterPluginBinding) {
        channel.setMethodCallHandler(null)
        scope.cancel()
    }

    private fun handle(method: String, result: MethodChannel.Result) {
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
                val granted = readStepsPermission in client.permissionController.getGrantedPermissions()
                when (method) {
                    "status" -> result.success(status(if (granted) "ready" else "denied"))
                    "requestSteps" -> {
                        if (granted) result.success(status("ready")) else launchPermissionRequest(result)
                    }
                    "readDailySteps" -> {
                        result.success(if (granted) readDays(client) else status("denied"))
                    }
                    else -> result.notImplemented()
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (_: SecurityException) {
                result.success(status("denied"))
            } catch (_: Exception) {
                result.success(status("error"))
            }
        }
    }

    @Suppress("DEPRECATION")
    private fun launchPermissionRequest(result: MethodChannel.Result) {
        val activity = activityBinding?.activity
        if (activity == null || permissionResult != null) {
            result.success(status("error"))
            return
        }
        permissionResult = result
        try {
            activity.startActivityForResult(Intent(activity, StepsPermissionActivity::class.java), REQUEST_STEPS)
        } catch (_: RuntimeException) {
            permissionResult = null
            result.success(status("error"))
        }
    }

    private suspend fun readDays(client: HealthConnectClient): Map<String, Any> {
        val zone = ZoneId.systemDefault()
        val today = LocalDate.now(zone)
        val days = (7L downTo 1L).map { offset ->
            val day = today.minusDays(offset)
            val range = TimeRangeFilter.between(
                day.atStartOfDay(zone).toInstant(),
                day.plusDays(1).atStartOfDay(zone).toInstant(),
            )
            val steps = client.aggregate(AggregateRequest(setOf(StepsRecord.COUNT_TOTAL), range))[
                StepsRecord.COUNT_TOTAL
            ]
            mapOf("date" to day.toString(), "steps" to steps)
        }
        return mapOf(
            "status" to if (days.all { it["steps"] == null }) "empty" else "ok",
            "timezone" to zone.id,
            "days" to days,
        )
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
        permissionResult?.success(status("error"))
        permissionResult = null
    }

    private fun status(value: String) = mapOf("status" to value)

    private companion object {
        const val REQUEST_STEPS = 1326
    }
}
