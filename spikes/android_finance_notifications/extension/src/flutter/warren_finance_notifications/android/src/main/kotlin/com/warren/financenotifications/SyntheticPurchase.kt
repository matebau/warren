package com.warren.financenotifications

import java.security.MessageDigest
import java.time.Instant

internal const val FIXTURE_PACKAGE = "com.warren.financefixture"
internal const val FIXTURE_TITLE = "Warren Fixture Purchase"
internal const val MAX_FIXTURE_TEXT = 160
internal const val SYNTHETIC_MODE = "synthetic"
internal const val PARSER_VERSION = 1

internal enum class Rejection(val wire: String, val realOnly: Boolean = false) {
    GROUP_SUMMARY("group_summary"),
    UNRECOGNIZED_FORMAT("unrecognized_format"),
    INVALID_EVENT("invalid_event"),
    NO_TITLE("no_title", true),
    NO_TEXT("no_text", true),
    UNVERIFIED_FORMAT("unverified_format", true),
}

internal data class Purchase(val currency: String, val amountMinor: Long, val merchant: String)

private val currencyAndAmount = Regex("""(HUF|EUR|USD) ([0-9 ,.\u00A0\u202F]{1,24})""")
private val whole = Regex("""(?:0|[1-9][0-9]{0,8}|[1-9][0-9]{0,2}(?: [0-9]{3}){1,2})""")
private val amount = Regex("""([^,.]+)(?:[,.]([0-9]{1,2}))?""")
private val merchantName = Regex("""Fixture \p{L}[\p{L} '\-]{0,59}""")

internal fun parseSyntheticPurchase(title: String?, text: String?): Purchase? {
    if (title != FIXTURE_TITLE || text == null || text.length > MAX_FIXTURE_TEXT) return null
    val split = text.split(" · ", limit = 3)
    if (split.size != 2) return null
    val (left, merchant) = split
    if (!merchantName.matches(merchant) || merchant.endsWith(' ')) return null
    val price = currencyAndAmount.matchEntire(left) ?: return null
    val (currency, numeric) = price.destructured
    val normalized = numeric.replace('\u00A0', ' ').replace('\u202F', ' ')
    val parts = amount.matchEntire(normalized) ?: return null
    val (integer, decimals) = parts.destructured
    if (!whole.matches(integer)) return null
    // HUF, EUR and USD all have ISO 4217 exponent 2.
    val minor = integer.replace(" ", "").toLong() * 100 + decimals.padEnd(2, '0').toLong()
    if (minor == 0L) return null
    return Purchase(currency, minor, merchant)
}

internal enum class Replay { NEW, DUPLICATE, AMBIGUOUS_UPDATE }

internal fun classifyReplay(old: Purchase?, candidate: Purchase): Replay = when (old) {
    null -> Replay.NEW
    candidate -> Replay.DUPLICATE
    else -> Replay.AMBIGUOUS_UPDATE
}

internal fun hashIdentity(value: String): String = MessageDigest.getInstance("SHA-256")
    .digest(value.toByteArray(Charsets.UTF_8)).joinToString("") { "%02x".format(it.toInt() and 0xff) }

internal fun timestamp(millis: Long): String = Instant.ofEpochMilli(millis).toString()

internal inline fun <Lease, Snapshot> inspectFixture(
    source: String, authorize: () -> Lease?, snapshot: (Lease) -> Snapshot,
): Snapshot? {
    if (source != FIXTURE_PACKAGE) return null
    return authorize()?.let(snapshot)
}

internal fun stillAuthorized(
    expectedGeneration: Long, activeGeneration: Long, consent: Boolean, grant: Boolean,
): Boolean = consent && grant && activeGeneration == expectedGeneration
