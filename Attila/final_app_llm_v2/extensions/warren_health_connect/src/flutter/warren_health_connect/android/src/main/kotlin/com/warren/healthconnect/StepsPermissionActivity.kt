package com.warren.healthconnect

import android.app.Activity
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.health.connect.client.PermissionController

class StepsPermissionActivity : ComponentActivity() {
    private val launcher = registerForActivityResult(
        PermissionController.createRequestPermissionResultContract(),
    ) {
        // The plugin reads the provider's current grant state after this activity returns.
        setResult(Activity.RESULT_OK)
        finish()
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        if (savedInstanceState == null) {
            try {
                val permissions = intent.getStringArrayListExtra(PERMISSIONS)?.toSet().orEmpty()
                require(permissions == setOf(HISTORY_PERMISSION) || permissions.isNotEmpty() && permissions.all { permission ->
                    HealthMetric.entries.any { it.permission == permission }
                })
                launcher.launch(permissions)
            } catch (_: RuntimeException) {
                setResult(ERROR)
                finish()
            }
        }
    }

    companion object {
        const val ERROR = Activity.RESULT_FIRST_USER
        const val PERMISSIONS = "warren_requested_read_permissions"
    }
}
