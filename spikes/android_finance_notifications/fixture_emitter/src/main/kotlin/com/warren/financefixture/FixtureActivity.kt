package com.warren.financefixture

import android.Manifest
import android.app.Activity
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.ActivityNotFoundException
import android.content.Intent
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import android.view.View
import android.widget.Button
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView

class FixtureActivity : Activity() {
    private val handler = Handler(Looper.getMainLooper())
    private val scenarioButtons = mutableListOf<Button>()
    private lateinit var manager: NotificationManager
    private lateinit var permissionStatus: TextView
    private lateinit var lastAction: TextView
    private var sequenceRunning = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        manager = requireNotNull(getSystemService(NotificationManager::class.java))
        createChannels()

        val padding = (20 * resources.displayMetrics.density).toInt()
        val layout = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(padding, padding, padding, padding)
        }
        layout.addView(TextView(this).apply {
            text = "Warren Notification Fixture — SYNTHETIC ONLY"
            textSize = 23f
        })
        layout.addView(TextView(this).apply {
            text = "Posts fictional notifications from this app for the Warren listener test. " +
                "Use the approved synthetic test profile."
        })
        permissionStatus = TextView(this)
        lastAction = TextView(this).apply {
            text = "Choose a fixture to send."
            accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE
        }
        layout.addView(permissionStatus)
        layout.addView(lastAction)
        addButton(layout, "Request posting permission", ::requestPostingPermission)
        addButton(layout, "Open block-test channel settings", ::openBlockTestSettings)
        scenario(layout, "Post normal payment", listOf(Fixtures.normal))
        scenario(layout, "Post silent payment", listOf(Fixtures.silent))
        scenario(layout, "Post block-test payment", listOf(Fixtures.blockTest))
        scenario(layout, "Post normal and silent sequence", listOf(Fixtures.normal, Fixtures.silent))
        scenario(layout, "Replay normal payment", listOf(Fixtures.replay))
        scenario(layout, "Update normal payment", listOf(Fixtures.update))
        scenario(layout, "Post two distinct equal payments", Fixtures.equalPair)
        scenario(layout, "Post rejected fixture sequence", Fixtures.rejections)
        scenario(layout, "Delay transit fixture 12 seconds", listOf(Fixtures.delayed), LOCK_DELAY_MILLIS)
        scenario(layout, "Delay lock fixture 12 seconds", listOf(Fixtures.delayedLock), LOCK_DELAY_MILLIS)

        setContentView(ScrollView(this).apply {
            fitsSystemWindows = true
            addView(layout)
        })
    }

    override fun onResume() {
        super.onResume()
        refreshPermissionStatus()
    }

    override fun onDestroy() {
        handler.removeCallbacksAndMessages(null)
        super.onDestroy()
    }

    private fun createChannels() {
        val normal = NotificationChannel(Channel.NORMAL.id, Channel.NORMAL.label, NotificationManager.IMPORTANCE_DEFAULT)
        val silent = NotificationChannel(Channel.SILENT.id, Channel.SILENT.label, NotificationManager.IMPORTANCE_LOW).apply {
            setSound(null, null)
            enableVibration(false)
        }
        val blockTest = NotificationChannel(
            Channel.BLOCK_TEST.id, Channel.BLOCK_TEST.label, NotificationManager.IMPORTANCE_DEFAULT,
        )
        manager.createNotificationChannels(listOf(normal, silent, blockTest))
    }

    private fun refreshPermissionStatus() {
        val posting = if (manager.areNotificationsEnabled()) "enabled" else "disabled"
        val blocked = manager.getNotificationChannel(Channel.BLOCK_TEST.id)?.importance == NotificationManager.IMPORTANCE_NONE
        val channel = if (blocked) "disabled" else "enabled"
        permissionStatus.text = "App notifications $posting. Block-test channel $channel."
    }

    private fun requestPostingPermission() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
            checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED
        ) {
            requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), REQUEST_POST_PERMISSION)
        } else {
            refreshPermissionStatus()
            lastAction.text = "The app's current posting status appears above. Review Android app settings if disabled."
        }
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == REQUEST_POST_PERMISSION) refreshPermissionStatus()
    }

    private fun openBlockTestSettings() {
        try {
            startActivity(Intent(Settings.ACTION_CHANNEL_NOTIFICATION_SETTINGS).apply {
                putExtra(Settings.EXTRA_APP_PACKAGE, packageName)
                putExtra(Settings.EXTRA_CHANNEL_ID, Channel.BLOCK_TEST.id)
            })
        } catch (_: ActivityNotFoundException) {
            lastAction.text = "Open Android Settings, then this app's Notifications and Warren fixture block test."
        }
    }

    private fun addButton(layout: LinearLayout, label: String, onClick: () -> Unit): Button =
        Button(this).apply {
            text = label
            isAllCaps = false
            setOnClickListener { onClick() }
            layout.addView(this)
        }

    private fun scenario(layout: LinearLayout, label: String, fixtures: List<Fixture>, delayMillis: Long = 0L) {
        scenarioButtons += addButton(layout, label) { postScenario(fixtures, delayMillis) }
    }

    private fun postScenario(fixtures: List<Fixture>, delayMillis: Long) {
        if (sequenceRunning) return
        if (!manager.areNotificationsEnabled()) {
            lastAction.text = "Android posting is disabled for this app. No post attempted."
            return
        }
        sequenceRunning = true
        scenarioButtons.forEach { it.isEnabled = false }
        lastAction.text = if (delayMillis > 0) {
            "Fixture queued for 12 seconds. You can leave this app in the background or lock the screen."
        } else "Sending synthetic fixture notifications."

        fun finish(message: String) {
            lastAction.text = message
            sequenceRunning = false
            scenarioButtons.forEach { it.isEnabled = true }
            refreshPermissionStatus()
        }

        fun postNext(index: Int, disabledChannels: Int) {
            if (index == fixtures.size) {
                finish("Notify calls completed: $index. Calls on disabled channels: $disabledChannels.")
                return
            }
            if (!manager.areNotificationsEnabled()) {
                finish("Android disabled app notifications after $index notify calls.")
                return
            }
            val fixture = fixtures[index]
            val disabled = manager.getNotificationChannel(fixture.channel.id)?.importance == NotificationManager.IMPORTANCE_NONE
            try {
                manager.notify(fixture.id, buildNotification(fixture))
            } catch (_: SecurityException) {
                finish("Android refused posting after $index notify calls.")
                return
            }
            val next = index + 1
            val blocked = disabledChannels + if (disabled) 1 else 0
            if (next == fixtures.size) postNext(next, blocked)
            else handler.postDelayed({ postNext(next, blocked) }, SEQUENCE_GAP_MILLIS)
        }

        if (delayMillis > 0) handler.postDelayed({ postNext(0, 0) }, delayMillis)
        else postNext(0, 0)
    }

    private fun buildNotification(fixture: Fixture): Notification =
        Notification.Builder(this, fixture.channel.id)
            .setSmallIcon(android.R.drawable.ic_dialog_info)
            .setContentTitle(fixture.title)
            .setContentText(fixture.body)
            .setVisibility(Notification.VISIBILITY_PRIVATE)
            .setOnlyAlertOnce(true)
            .apply {
                fixture.group?.let {
                    setGroup(it)
                    setGroupSummary(fixture.summary)
                }
            }
            .build()

    private companion object {
        const val REQUEST_POST_PERMISSION = 41
        const val LOCK_DELAY_MILLIS = 12_000L
        const val SEQUENCE_GAP_MILLIS = 950L
    }
}
