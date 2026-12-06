package com.warren.financenotifications

import android.content.Context
import android.content.Intent
import android.content.pm.ApplicationInfo
import android.content.pm.PackageManager
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import io.flutter.embedding.engine.plugins.FlutterPlugin
import io.flutter.plugin.common.MethodChannel

class WarrenFinanceNotificationsPlugin : FlutterPlugin {
    private lateinit var context: Context
    private lateinit var channel: MethodChannel
    private lateinit var runtime: CaptureRuntime
    private val main = Handler(Looper.getMainLooper())
    private var attachment: Any? = null

    override fun onAttachedToEngine(binding: FlutterPlugin.FlutterPluginBinding) {
        context = binding.applicationContext
        runtime = CaptureRuntime.get(context)
        channel = MethodChannel(binding.binaryMessenger, "com.warren.financenotifications/fixture")
        attachment = Any()
        channel.setMethodCallHandler { call, result -> handle(call.method, call.arguments, result) }
    }

    override fun onDetachedFromEngine(binding: FlutterPlugin.FlutterPluginBinding) {
        attachment = null
        channel.setMethodCallHandler(null)
    }

    private fun handle(method: String, args: Any?, result: MethodChannel.Result) {
        if (method == "openNotificationAccessSettings") {
            result.success(if (args != null) envelope("invalid_input") else openSettings())
            return
        }

        val command: () -> NativeReply = when (method) {
            "status" -> runtime::status
            "enableSynthetic" -> runtime::enable
            "clearAndDisconnect" -> runtime::clear
            "realStatus" -> {
                val scope = args as? Map<*, *> ?: return result.success(envelope("invalid_input"))
                val source = RealSource.fromWire(scope["source"]) ?: return result.success(envelope("invalid_input"))
                if (scope.keys != setOf("source")) return result.success(envelope("invalid_input"))
                val request: () -> NativeReply = { runtime.realStatus(source) }
                request
            }
            "startPilot" -> {
                val scope = args as? Map<*, *> ?: return result.success(envelope("invalid_input"))
                val values = scope["sources"] as? List<*> ?: return result.success(envelope("invalid_input"))
                if (scope.keys != setOf("sources")) return result.success(envelope("invalid_input"))
                if (values.size !in 1..RealSource.entries.size) return result.success(envelope("invalid_input"))
                val sources = values.map { RealSource.fromWire(it) ?: return result.success(envelope("invalid_input")) }.toSet()
                if (sources.size != values.size) return result.success(envelope("invalid_input"))
                val request: () -> NativeReply = { runtime.startPilot(sources) }
                request
            }
            "stopPilot", "clearPilot" -> {
                val scope = args as? Map<*, *> ?: return result.success(envelope("invalid_input"))
                val source = RealSource.fromWire(scope["source"])
                if (scope.keys != setOf("source") || (scope["source"] != null && source == null)) {
                    return result.success(envelope("invalid_input"))
                }
                val request: () -> NativeReply = { runtime.stopPilot(source, clear = method == "clearPilot") }
                request
            }
            "readObservations", "readRealObservations" -> {
                val source = if (method == "readRealObservations") {
                    RealSource.fromWire((args as? Map<*, *>)?.get("source"))
                        ?: return result.success(envelope("invalid_input"))
                } else null
                val arguments = if (source != null) (args as Map<*, *>).filterKeys { it != "source" } else args
                val page = parsePage(arguments)
                if (page == null) {
                    result.success(envelope("invalid_input"))
                    return
                }
                val (beforeId, limit) = page
                val request: () -> NativeReply = { runtime.read(beforeId, limit, source) }
                request
            }
            else -> {
                result.success(envelope("invalid_input"))
                return
            }
        }
        if (method in setOf("status", "enableSynthetic", "clearAndDisconnect") && args != null) {
            result.success(envelope("invalid_input"))
            return
        }

        val owner = attachment
        val accepted = offer(controlWorker) {
            val reply = try {
                command()
            } catch (_: RuntimeException) {
                NativeReply(envelope("error"))
            }
            main.post {
                if (attachment !== owner) return@post
                val generation = reply.privateGeneration
                result.success(if (generation == null || runtime.authorizeRead(generation, reply.privateSource)) reply.fields else envelope("denied"))
            }
        }
        if (!accepted) result.success(envelope("error"))
    }

    private fun parsePage(args: Any?): Pair<Long?, Int>? {
        if (args !is Map<*, *> || args.keys.any { it != "before_id" && it != "limit" }) return null
        val limit = args["limit"] as? Int ?: return null
        if (limit !in 1..100) return null
        val beforeId = when (val value = args["before_id"]) {
            null -> null
            is Int -> value.toLong()
            is Long -> value
            else -> return null
        }
        if (beforeId != null && beforeId <= 0) return null
        return beforeId to limit
    }

    private fun openSettings(): Map<String, Any> = try {
        val intent = Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS).setPackage("com.android.settings")
        val activity = context.packageManager.resolveActivity(intent, PackageManager.MATCH_DEFAULT_ONLY)?.activityInfo
        val systemFlags = ApplicationInfo.FLAG_SYSTEM or ApplicationInfo.FLAG_UPDATED_SYSTEM_APP
        if (activity == null || !activity.exported || activity.packageName != "com.android.settings" ||
            activity.applicationInfo.flags and systemFlags == 0
        ) {
            envelope("unavailable")
        } else {
            intent.setClassName(activity.packageName, activity.name).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            context.startActivity(intent)
            envelope("ok")
        }
    } catch (_: RuntimeException) {
        envelope("unavailable")
    }

    private companion object {
        val controlWorker = boundedWorker(8, "warren-fixture-control")
    }
}
