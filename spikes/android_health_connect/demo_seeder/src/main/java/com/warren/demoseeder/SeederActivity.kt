package com.warren.demoseeder

import android.app.Activity
import android.app.AlertDialog
import android.os.Bundle
import android.view.View
import android.widget.Button
import android.widget.CheckBox
import android.widget.LinearLayout
import android.widget.ScrollView
import android.widget.TextView
import androidx.activity.ComponentActivity
import androidx.health.connect.client.HealthConnectClient
import androidx.health.connect.client.PermissionController
import androidx.health.connect.client.permission.HealthPermission
import androidx.health.connect.client.records.Record
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.time.Instant

private const val LABEL = "Warren Demo Seeder — SYNTHETIC ONLY"
private const val WARNING = "This adds fictional health records to Health Connect. Use only a dedicated " +
    "synthetic test phone or profile with no real health records or account sync. Demo records can " +
    "appear in other apps with permission to read Health Connect."
private val requiredPermissions = Kind.entries.map { HealthPermission.getWritePermission(it.recordType) }.toSet()

class SeederActivity : ComponentActivity() {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)
    private var dataset: SeedDataset? = null
    private var busy = true
    private lateinit var details: TextView
    private lateinit var feedback: TextView
    private lateinit var consent: CheckBox
    private lateinit var request: Button
    private lateinit var seed: Button
    private lateinit var remove: Button

    private val permissionLauncher = registerForActivityResult(
        PermissionController.createRequestPermissionResultContract(),
    ) {
        scope.launch {
            try {
                val client = getClient()
                verifyGrants(client)
                feedback.text = "All three write permissions are granted. Confirm isolation, then select Seed."
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: OperationBlocked) {
                feedback.text = error.message
            } catch (_: Exception) {
                feedback.text = "Could not check the Health Connect write permissions."
            } finally {
                setBusy(false)
            }
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val padding = (24 * resources.displayMetrics.density).toInt()
        val layout = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(padding, padding, padding, padding)
        }
        layout.addView(TextView(this).apply { text = LABEL; textSize = 23f })
        layout.addView(TextView(this).apply { text = WARNING })
        details = TextView(this).apply { text = "Checking the bundled fixture…" }
        layout.addView(details)
        consent = CheckBox(this).apply { text = "I confirm this is an isolated synthetic test device or profile" }
        layout.addView(consent)
        request = Button(this).apply { text = "Request write permissions"; setOnClickListener { requestPermissions() } }
        seed = Button(this).apply { text = "Seed"; setOnClickListener { runOperation(removing = false) } }
        remove = Button(this).apply { text = "Remove demo records"; setOnClickListener { confirmRemoval() } }
        listOf(request, seed, remove).forEach { layout.addView(it) }
        feedback = TextView(this).apply { accessibilityLiveRegion = View.ACCESSIBILITY_LIVE_REGION_POLITE }
        layout.addView(feedback)
        setContentView(ScrollView(this).apply { fitsSystemWindows = true; addView(layout) })
        setBusy(true)
        scope.launch {
            try {
                val verified = withContext(Dispatchers.Default) {
                    loadCanonicalAsset(assets.open(ASSET_NAME).use { it.readBytes() })
                }
                dataset = verified
                val counts = verified.records.groupingBy { it.kind }.eachCount()
                details.text = buildString {
                    appendLine("Dataset: ${verified.datasetId}")
                    appendLine("Source: $SOURCE_PACKAGE")
                    appendLine("Observation cutoff: ${verified.observationCutoff}")
                    append(
                        "${verified.records.size} records (${counts[Kind.STEPS]} steps, " +
                            "${counts[Kind.SLEEP]} sleep, ${counts[Kind.EXERCISE]} exercise)",
                    )
                }
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (_: Exception) {
                details.text = "The bundled fixture could not be verified. No operation was run."
            } finally {
                setBusy(false)
            }
        }
    }

    override fun onDestroy() {
        scope.cancel()
        super.onDestroy()
    }

    private fun setBusy(value: Boolean) {
        busy = value
        val enabled = dataset != null && !value
        listOf(request, seed, remove).forEach { it.isEnabled = enabled }
        consent.isEnabled = enabled
    }

    private fun getClient(): HealthConnectClient = when (HealthConnectClient.getSdkStatus(this)) {
        HealthConnectClient.SDK_AVAILABLE -> HealthConnectClient.getOrCreate(this)
        HealthConnectClient.SDK_UNAVAILABLE_PROVIDER_UPDATE_REQUIRED ->
            throw OperationBlocked("Health Connect needs to be installed or updated.")
        else -> throw OperationBlocked("Health Connect is unavailable on this device or profile.")
    }

    private suspend fun verifyGrants(client: HealthConnectClient) {
        val granted = client.permissionController.getGrantedPermissions()
        val missing = Kind.entries.filter { HealthPermission.getWritePermission(it.recordType) !in granted }
        if (missing.isNotEmpty()) {
            throw OperationBlocked("Missing write permissions: ${missing.joinToString { it.wire }}.")
        }
    }

    private fun requestPermissions() {
        if (busy) return
        setBusy(true)
        try {
            getClient()
            permissionLauncher.launch(requiredPermissions)
        } catch (error: OperationBlocked) {
            feedback.text = error.message
            setBusy(false)
        } catch (_: Exception) {
            feedback.text = "Could not open the Health Connect permission screen."
            setBusy(false)
        }
    }

    private fun confirmIsolation(): Boolean {
        if (consent.isChecked) return true
        feedback.text = "Confirm isolation before making any change to Health Connect."
        return false
    }

    private fun confirmRemoval() {
        if (busy || !confirmIsolation()) return
        AlertDialog.Builder(this)
            .setTitle("Remove demo records?")
            .setMessage("Remove only this bundled dataset's exact record IDs from $SOURCE_PACKAGE.")
            .setNegativeButton("Cancel", null)
            .setPositiveButton("Remove demo records") { _, _ -> runOperation(removing = true) }
            .show()
    }

    private fun runOperation(removing: Boolean) {
        val verified = dataset ?: return
        if (busy || !confirmIsolation()) return
        setBusy(true)
        val total = verified.records.size
        var completed = 0
        var completedBatches = 0
        val label = if (removing) "Removal" else "Seeding"
        feedback.text = "$label started."
        val onProgress: (Int) -> Unit = {
            completed = it
            completedBatches++
            feedback.text = "$label in progress. $completed of $total fixture IDs processed in $completedBatches batches."
        }
        scope.launch {
            try {
                if (!removing) verified.requireNotFuture(Instant.now())
                val client = getClient()
                val target = createTarget(client)
                if (removing) removeDataset(verified, target, onProgress)
                else seedDataset(verified, Instant.now(), target, onProgress)
                feedback.text = "$label complete. $completed of $total fixture IDs processed in $completedBatches batches."
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: OperationBlocked) {
                feedback.text = "$label stopped after $completed of $total in $completedBatches batches. ${error.message}"
            } catch (error: IllegalArgumentException) {
                val reason = if (!removing && verified.observationCutoff.toInstant() > Instant.now()) {
                    "The fixture ends at ${verified.observationCutoff}. Wait until the phone's real time reaches the cutoff."
                } else "Health Connect or the local fixture rejected the operation."
                feedback.text = "$label stopped after $completed of $total in $completedBatches batches. $reason"
            } catch (_: SecurityException) {
                feedback.text = "$label stopped after $completed of $total in $completedBatches batches. Health Connect refused access."
            } catch (_: Exception) {
                feedback.text = "$label stopped after $completed of $total in $completedBatches batches. Health Connect did not complete the operation. " +
                    "Check availability and retry explicitly."
            } finally {
                setBusy(false)
            }
        }
    }

    private fun createTarget(client: HealthConnectClient) = object : SeedTarget {
        override suspend fun insert(batch: List<Record>) {
            verifyGrants(client)
            client.insertRecords(batch)
        }

        override suspend fun delete(kind: Kind, clientIds: List<String>) {
            verifyGrants(client)
            client.deleteRecords(kind.recordType, emptyList(), clientIds)
        }
    }
}

private class OperationBlocked(message: String) : IllegalStateException(message)

class RationaleActivity : Activity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(TextView(this).apply {
            val padding = (24 * resources.displayMetrics.density).toInt()
            setPadding(padding, padding, padding, padding)
            text = "$LABEL\n\n$WARNING\n\nThis developer app requests write access for Steps, Sleep, " +
                "and Exercise. It uses no internet connection and requests no health read permission. " +
                "Seeding and removal start only after explicit action and apply to the bundled fictional records."
        })
    }
}
