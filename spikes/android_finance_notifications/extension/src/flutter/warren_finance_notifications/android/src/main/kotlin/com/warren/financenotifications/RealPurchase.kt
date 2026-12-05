package com.warren.financenotifications

internal const val REAL_MODE = "real"
internal const val PILOT_WINDOW_MS = 15 * 60 * 1000L

internal enum class RealSource(val wire: String, val packageName: String) {
    WALLET("wallet", "com.google.android.apps.walletnfcrel"),
    REVOLUT("revolut", "com.revolut.revolut");

    companion object {
        fun fromPackage(name: String) = entries.firstOrNull { it.packageName == name }
        fun fromWire(name: Any?) = entries.firstOrNull { it.wire == name }
    }
}

internal data class PilotWindow(
    val sources: Set<RealSource>,
    val generation: Long,
    val cutoffMillis: Long,
    val expiresElapsed: Long,
) {
    fun permits(source: RealSource, elapsed: Long) = source in sources && elapsed < expiresElapsed
}

internal inline fun <Lease, Snapshot> inspectReal(
    packageName: String, authorize: (RealSource) -> Lease?, snapshot: (Lease) -> Snapshot,
): Snapshot? {
    val source = RealSource.fromPackage(packageName) ?: return null
    return authorize(source)?.let(snapshot)
}

private data class PurchaseGrammar(val title: String, val separator: String, val hungarian: Boolean)
private val candidateGrammars = mapOf(
    RealSource.WALLET to listOf(
        PurchaseGrammar("Payment successful", " at ", false),
        PurchaseGrammar("Sikeres fizetés", " · ", true),
    ),
    RealSource.REVOLUT to listOf(
        PurchaseGrammar("Card payment approved", " at ", false),
        PurchaseGrammar("Jóváhagyott kártyás fizetés", " · ", true),
    ),
)
// Add a source and exact title only after reviewing a user-sanitized format.
// These candidates are for offline parser tests and safe pilot diagnostics.
private val verifiedGrammars: Set<Pair<RealSource, String>> = emptySet()
private val controls = Regex("""[\p{Cc}\p{Cf}]""")
private val spaces = Regex("""\p{Zs}+""")
private val merchantName = Regex("""\p{L}[\p{L}\p{M} .'\-]{0,59}""")
private val excluded = Regex(
    """(?iu)\b(?:otp|pin|passcode|code|security|login|declined|refunded|refund|transfer|balance|offer|promo|promotion|kód|belépés|elutasítva|visszatérítés|átutalás|egyenleg|ajánlat)\b""",
)

internal data class RealParse(val purchase: Purchase? = null, val rejection: Rejection? = null)

internal fun parseRealPurchase(source: RealSource, title: String?, body: () -> String?): RealParse {
    val normalizedTitle = normalize(title) ?: return RealParse(rejection = Rejection.NO_TITLE)
    val grammar = candidateGrammars.getValue(source).firstOrNull { it.title == normalizedTitle }
        ?: return RealParse(rejection = Rejection.UNRECOGNIZED_FORMAT)
    val text = normalize(body()) ?: return RealParse(rejection = Rejection.NO_TEXT)
    val purchase = parseCandidate(grammar, text) ?: return RealParse(rejection = Rejection.UNRECOGNIZED_FORMAT)
    if ((source to grammar.title) !in verifiedGrammars) return RealParse(rejection = Rejection.UNVERIFIED_FORMAT)
    return RealParse(purchase = purchase)
}

internal fun parseCandidatePurchase(source: RealSource, title: String, text: String): Purchase? {
    val grammar = candidateGrammars.getValue(source).firstOrNull { it.title == normalize(title) } ?: return null
    return normalize(text)?.let { parseCandidate(grammar, it) }
}

private fun normalize(input: String?): String? =
    input?.takeIf { it.length <= 160 && !controls.containsMatchIn(it) }
        ?.replace(spaces, " ")?.trim()?.takeIf(String::isNotEmpty)

private fun parseCandidate(grammar: PurchaseGrammar, text: String): Purchase? {
    val parts = text.split(grammar.separator, limit = 3)
    if (parts.size != 2 || excluded.containsMatchIn(text)) return null
    val (price, merchant) = parts
    if (!merchantName.matches(merchant) || merchant.endsWith(' ')) return null
    val currencyPrefix = Regex("""(HUF|EUR|USD) (.+)""").matchEntire(price)
    val currencySuffix = Regex("""(.+) (HUF|EUR|USD|Ft|€)""").matchEntire(price)
    val (code, number) = when {
        currencyPrefix != null -> currencyPrefix.groupValues[1] to currencyPrefix.groupValues[2]
        currencySuffix != null -> currencySuffix.groupValues[2] to currencySuffix.groupValues[1]
        price.startsWith('€') -> "EUR" to price.drop(1).trimStart()
        else -> return null
    }
    val currency = when (code) {
        "€" -> "EUR"
        "Ft" -> "HUF"
        else -> code
    }
    val pattern = if (grammar.hungarian) {
        Regex("""(0|[1-9][0-9]{0,8}|[1-9][0-9]{0,2}(?: [0-9]{3}){1,2})(?:,([0-9]{1,2}))?""")
    } else {
        Regex("""(0|[1-9][0-9]{0,8}|[1-9][0-9]{0,2}(?:,[0-9]{3}){1,2})(?:\.([0-9]{1,2}))?""")
    }
    val (whole, fraction) = pattern.matchEntire(number)?.destructured ?: return null
    val minor = whole.replace(",", "").replace(" ", "").toLong() * 100 + fraction.padEnd(2, '0').toLong()
    return if (minor in 1..99_999_999_999L) Purchase(currency, minor, merchant) else null
}
