package com.warren.financenotifications

import org.junit.Assert.*
import org.junit.Test

class PilotPolicyTest {
    @Test
    fun exactPackageAndConsentGateBeforeSnapshot() {
        var snapshots = 0
        fun probe(pkg: String, allowed: Set<RealSource>) = inspectReal(
            pkg, { it.takeIf { source -> source in allowed } },
        ) { snapshots++; it }
        assertNull(probe("com.google.android.apps.walletnfcrel.clone", RealSource.entries.toSet()))
        assertNull(probe(FIXTURE_PACKAGE, RealSource.entries.toSet()))
        assertNull(probe(RealSource.REVOLUT.packageName, setOf(RealSource.WALLET)))
        assertNull(probe(RealSource.WALLET.packageName, emptySet()))
        assertEquals(0, snapshots)
        assertEquals(RealSource.REVOLUT, probe(RealSource.REVOLUT.packageName, setOf(RealSource.REVOLUT)))
        assertEquals(1, snapshots)
    }

    @Test
    fun oneOrBothSourcesExpireAndCanBeStoppedIndependently() {
        val window = PilotWindow(RealSource.entries.toSet(), 1, 5, 120)
        assertTrue(window.permits(RealSource.WALLET, 119))
        assertTrue(window.permits(RealSource.REVOLUT, 119))
        assertFalse(window.permits(RealSource.WALLET, 120))
        val one = window.copy(sources = setOf(RealSource.WALLET))
        assertTrue(one.permits(RealSource.WALLET, 119))
        assertFalse(one.permits(RealSource.REVOLUT, 119))
    }

    @Test
    fun fictionalLocalizedCandidatesUseExactIntegerMoney() {
        assertEquals(Purchase("USD", 123456, "Example Books"), parseCandidatePurchase(
            RealSource.WALLET, "Payment successful", "USD 1,234.56 at Example Books",
        ))
        assertEquals(Purchase("HUF", 123450, "Minta Bolt"), parseCandidatePurchase(
            RealSource.REVOLUT, "Jóváhagyott kártyás fizetés", "1\u202F234,5\u00A0Ft · Minta Bolt",
        ))
        assertEquals(Purchase("EUR", 700, "Example Shop"), parseCandidatePurchase(
            RealSource.REVOLUT, "Card payment approved", "€7 at Example Shop",
        ))
        assertNull(parseCandidatePurchase(RealSource.WALLET, "Card payment approved", "€7 at Example Shop"))
    }

    @Test
    fun securityAndUnknownTitlesDoNotReadBody() {
        for (title in listOf(
            null, "", "Private notification", "Security code", "New login", "Card payment declined",
            "Refund", "Incoming transfer", "Balance update", "Special offer", "Payment successful\u202e",
        )) {
            val result = parseRealPurchase(RealSource.WALLET, title) { fail("Unexpected body read"); null }
            assertNull(result.purchase)
            assertNotNull(result.rejection)
        }
    }

    @Test
    fun ambiguousMalformedAndSensitiveCandidatesAreRejected() {
        for (price in listOf(
            "$3", "GBP 7", "USD 0", "USD -2", "USD 1.234", "USD 12,34", "USD 1000000000",
            "USD 3 USD 6", "USD 7 (EUR 6)", "USD 7\n",
        )) {
            assertNull(parseCandidatePurchase(RealSource.WALLET, "Payment successful", "$price at Example Shop"))
        }
        for (merchant in listOf("", "Card ending 1234", "A 1234567812345678", "Security code", "Refund", "Offer")) {
            assertNull(parseCandidatePurchase(
                RealSource.WALLET, "Payment successful", "USD 5 at $merchant",
            ))
        }
    }

    @Test
    fun recognizedHypothesesCannotBecomeLiveObservations() {
        val candidate = "Payment successful"
        assertEquals(Rejection.NO_TEXT, parseRealPurchase(RealSource.WALLET, candidate) { null }.rejection)
        assertEquals(Rejection.UNRECOGNIZED_FORMAT, parseRealPurchase(RealSource.WALLET, candidate) {
            "USD 5 and EUR 6 at Example Shop"
        }.rejection)
        val match = parseRealPurchase(RealSource.WALLET, candidate) { "USD 5 at Example Shop" }
        assertEquals(Rejection.UNVERIFIED_FORMAT, match.rejection)
        assertNull(match.purchase)
    }
}
