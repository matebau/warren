package com.warren.financefixture

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class FixturesTest {
    @Test
    fun primaryFixturesUseThreeDistinctChannelsAndExactText() {
        val fixtures = listOf(Fixtures.normal, Fixtures.silent, Fixtures.blockTest)
        assertEquals(Channel.entries.toList(), fixtures.map { it.channel })
        assertEquals(3, fixtures.map { it.channel.id }.distinct().size)
        assertEquals(listOf(101, 102, 103), fixtures.map { it.id })
        assertTrue(fixtures.all { it.title == "Warren Fixture Purchase" })
        assertEquals(
            listOf(
                "HUF 1\u00a0250 · Fixture Grocery",
                "EUR 3,50 · Fixture Cafe",
                "USD 7.25 · Fixture Books",
            ),
            fixtures.map { it.body },
        )
    }

    @Test
    fun replayAndUpdateUseTheNormalKey() {
        assertEquals(Fixtures.normal, Fixtures.replay)
        assertEquals(Fixtures.normal.id, Fixtures.update.id)
        assertEquals(Fixtures.normal.channel, Fixtures.update.channel)
        assertNotEquals(Fixtures.normal.body, Fixtures.update.body)
    }

    @Test
    fun equalPurchasesAndDelayedCasesHaveDistinctKeys() {
        val (first, second) = Fixtures.equalPair
        assertEquals(first.copy(id = second.id), second)
        val positives = listOf(Fixtures.normal, Fixtures.silent, Fixtures.blockTest, Fixtures.delayed, Fixtures.delayedLock) +
            Fixtures.equalPair
        assertEquals(positives.size, positives.map { it.id }.distinct().size)
        assertEquals(listOf(106, 107), listOf(Fixtures.delayed.id, Fixtures.delayedLock.id))
    }

    @Test
    fun rejectedFixturesCoverMalformedAndSecurityWithoutNumericCodes() {
        assertEquals((201..208).toList(), Fixtures.rejections.map { it.id })
        val bodies = Fixtures.rejections.take(3).map { it.body }
        assertEquals(listOf("EUR 1,234 · Fixture Ambiguous", "HUF 1250 · ", "GBP 4.20 · Fixture Gift"), bodies)
        val deniedTitles = Fixtures.rejections.slice(3..6).map { it.title }
        assertEquals(
            listOf("Warren Fixture Declined", "Warren Fixture Refund", "Warren Fixture Security", "Warren Fixture Promotion"),
            deniedTitles,
        )
        val security = Fixtures.rejections.single { it.id == 206 }
        assertFalse(security.body.any { it.isDigit() })
    }

    @Test
    fun groupSummaryIsPaymentLookingWithASeparateRejectedChild() {
        val summary = Fixtures.rejections.single { it.summary }
        assertEquals(208, summary.id)
        assertEquals(Fixtures.normal.title, summary.title)
        assertTrue(summary.body.startsWith("HUF "))
        val child = Fixtures.rejections.single { !it.summary && it.group == summary.group }
        assertEquals(207, child.id)
        assertNotEquals(summary.title, child.title)
    }
}
