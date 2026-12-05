package com.warren.financefixture

internal enum class Channel(val id: String, val label: String) {
    NORMAL("fixture_normal", "Warren fixture normal"),
    SILENT("fixture_silent", "Warren fixture silent"),
    BLOCK_TEST("fixture_block_test", "Warren fixture block test"),
}

internal data class Fixture(
    val id: Int,
    val channel: Channel,
    val title: String,
    val body: String,
    val group: String? = null,
    val summary: Boolean = false,
)

internal object Fixtures {
    private const val PURCHASE_TITLE = "Warren Fixture Purchase"
    private const val REJECTION_GROUP = "warren.fixture.rejection_group"

    val normal = purchase(101, "HUF 1\u00a0250 · Fixture Grocery")
    val silent = purchase(102, "EUR 3,50 · Fixture Cafe", Channel.SILENT)
    val blockTest = purchase(103, "USD 7.25 · Fixture Books", Channel.BLOCK_TEST)
    val equalPair = listOf(
        purchase(104, "HUF 1\u00a0990 · Fixture Market"),
        purchase(105, "HUF 1\u00a0990 · Fixture Market"),
    )
    val delayed = purchase(106, "HUF 2\u00a0475 · Fixture Transit")
    val delayedLock = purchase(107, "HUF 2\u00a0675 · Fixture Lock Test")
    val replay = normal
    val update = normal.copy(body = "HUF 1\u00a0250 · Fixture Test Update")

    val rejections = listOf(
        purchase(201, "EUR 1,234 · Fixture Ambiguous", Channel.SILENT),
        purchase(202, "HUF 1250 · ", Channel.SILENT),
        purchase(203, "GBP 4.20 · Fixture Gift", Channel.SILENT),
        Fixture(204, Channel.SILENT, "Warren Fixture Declined", "Fictional purchase declined."),
        Fixture(205, Channel.SILENT, "Warren Fixture Refund", "Fictional refund notice."),
        Fixture(206, Channel.SILENT, "Warren Fixture Security", "Fictional login verification. No code."),
        Fixture(207, Channel.SILENT, "Warren Fixture Promotion", "Fictional offer.", group = REJECTION_GROUP),
        purchase(208, "HUF 1\u00a0250 · Fixture Group", Channel.SILENT)
            .copy(group = REJECTION_GROUP, summary = true),
    )

    private fun purchase(id: Int, body: String, channel: Channel = Channel.NORMAL) =
        Fixture(id, channel, PURCHASE_TITLE, body)
}
