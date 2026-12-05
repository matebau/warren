package com.warren.healthconnect

import android.app.Activity
import android.os.Bundle
import android.widget.TextView

class PermissionsRationaleActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(TextView(this).apply {
            val padding = (24 * resources.displayMetrics.density).toInt()
            setPadding(padding, padding, padding, padding)
            textSize = 18f
            text = "Warren reads the Steps, Sleep or Exercise data you choose for local tests with synthetic records. " +
                "Optional older-data access can fill up to 90 completed local days for those metrics. " +
                "Warren keeps the results in memory on this device. " +
                "You can revoke access in Health Connect's app permissions."
        })
    }
}
