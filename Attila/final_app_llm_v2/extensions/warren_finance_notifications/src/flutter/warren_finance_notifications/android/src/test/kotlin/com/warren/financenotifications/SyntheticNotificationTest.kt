package com.warren.financenotifications

import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class SyntheticNotificationTest {
    @Test
    fun acceptsTheExactFixturesInMinorUnits() {
        val cases = listOf(
            "HUF 1\u00a0250 · Fixture Grocery" to Purchase("HUF", 125_000, "Fixture Grocery"),
            "EUR 3,50 · Fixture Cafe" to Purchase("EUR", 350, "Fixture Cafe"),
            "USD 7.25 · Fixture Books" to Purchase("USD", 725, "Fixture Books"),
            "HUF 2\u00a0475 · Fixture Transit" to Purchase("HUF", 247_500, "Fixture Transit"),
            "HUF 2\u00a0675 · Fixture Lock Test" to Purchase("HUF", 267_500, "Fixture Lock Test"),
            "HUF 1\u00a0990 · Fixture Market" to Purchase("HUF", 199_000, "Fixture Market"),
        )
        for ((text, expected) in cases) assertEquals(expected, parseSyntheticPurchase(FIXTURE_TITLE, text))
    }

    @Test
    fun handlesUnicodeGroupingAndLocaleDecimalUsingIntegerArithmetic() {
        assertEquals(123_456_789L, parseSyntheticPurchase(FIXTURE_TITLE, "EUR 1\u202f234\u00a0567,89 · Fixture Café")?.amountMinor)
        assertEquals(1_250L, parseSyntheticPurchase(FIXTURE_TITLE, "USD 12.5 · Fixture Books")?.amountMinor)
        assertEquals(99_999_999_999L, parseSyntheticPurchase(FIXTURE_TITLE, "HUF 999 999 999,99 · Fixture Market")?.amountMinor)
        assertEquals(1L, parseSyntheticPurchase(FIXTURE_TITLE, "USD 0.01 · Fixture Books")?.amountMinor)
    }

    @Test
    fun rejectsAmbiguousAmountsUnsupportedCurrenciesAndNonPurchases() {
        for (text in listOf(
            "EUR 1,234 · Fixture Ambiguous", "EUR 1.234 · Fixture Ambiguous",
            "EUR 1.234,56 · Fixture Market", "USD 1,234.56 · Fixture Market",
            "GBP 4.20 · Fixture Gift", "HUF 1250 · ", "HUF 1250 · Unscoped merchant",
            "HUF 00 · Fixture Market", "HUF 0 · Fixture Market", "HUF -12 · Fixture Market",
            "HUF 01 · Fixture Market", "HUF 12 50 · Fixture Market", "HUF 1250 · Fixture 1234",
            "HUF 1000000000 · Fixture Market", "HUF 1250 · Fixture Market · appended",
            "HUF 1250 · Fixture Market\nverification", "HUF 1250 · Fixture Market ",
        )) {
            assertNull(parseSyntheticPurchase(FIXTURE_TITLE, text))
        }
        for (title in listOf(
            null, "Warren Fixture Declined", "Warren Fixture Refund", "Warren Fixture Security",
            "Warren Fixture Promotion", "Warren Fixture Purchase\u200B", "Warren Fixture Purchase\n",
        )) {
            assertNull(parseSyntheticPurchase(title, "HUF 1 250 · Fixture Grocery"))
        }
        assertNull(parseSyntheticPurchase(FIXTURE_TITLE, "HUF 1 · Fixture " + "X".repeat(MAX_FIXTURE_TEXT)))
    }

    @Test
    fun exactPackageAndConsentGateRunsBeforeExtras() {
        var authorized = 0
        var read = 0
        val authorize = { ++authorized }
        val fields = { _: Int -> ++read }
        for (source in listOf("com.warren.financefixture.extra", "com.warren.FinanceFixture", "com.google.android.apps.walletnfcrel")) {
            assertNull(inspectFixture(source, authorize, fields))
        }
        assertEquals(0, authorized)
        assertEquals(0, read)
        assertNull(inspectFixture(FIXTURE_PACKAGE, { null }, fields))
        assertEquals(0, read)
        assertEquals(1, inspectFixture(FIXTURE_PACKAGE, authorize, fields))
    }

    @Test
    fun preservesGenuinelySeparateEqualPaymentsByKeyAndClassifiesSameKeyUpdates() {
        val first = Purchase("HUF", 125_000, "Fixture Grocery")
        assertEquals(Replay.NEW, classifyReplay(null, first))
        assertEquals(Replay.DUPLICATE, classifyReplay(first, first.copy()))
        assertEquals(Replay.AMBIGUOUS_UPDATE, classifyReplay(first, first.copy(merchant = "Fixture Test Update")))
        val one = hashIdentity("fixture-key-101")
        assertEquals(one, hashIdentity("fixture-key-101"))
        assertTrue(one.matches(Regex("[0-9a-f]{64}")))
        assertNotEquals(one, hashIdentity("fixture-key-104"))
    }

    @Test
    fun consentGenerationOrRevokedGrantStopsQueuedWork() {
        assertTrue(stillAuthorized(1, 1, consent = true, grant = true))
        assertFalse(stillAuthorized(1, 1, consent = true, grant = false))
        assertFalse(stillAuthorized(1, 1, consent = false, grant = true))
        assertFalse(stillAuthorized(1, 3, consent = true, grant = true))
    }

    @Test
    fun dropsWhenQueueIsFullAndProcessesTheAcceptedPendingTask() {
        val worker = boundedWorker(1, "warren-fixture-test")
        val started = CountDownLatch(1)
        val unblock = CountDownLatch(1)
        val pending = CountDownLatch(1)
        try {
            assertTrue(offer(worker) {
                started.countDown()
                unblock.await(5, TimeUnit.SECONDS)
            })
            assertTrue(started.await(5, TimeUnit.SECONDS))
            assertTrue(offer(worker, pending::countDown))
            assertFalse(offer(worker) { throw AssertionError("A full queue must reject traffic") })
            unblock.countDown()
            assertTrue(pending.await(5, TimeUnit.SECONDS))
        } finally {
            unblock.countDown()
            worker.shutdownNow()
        }
        assertFalse(offer(worker) {})
    }
}
