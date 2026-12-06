package com.warren.healthconnect

internal suspend fun <T, R : Any> collectPageItems(
    load: suspend (String?) -> Pair<List<T>, String?>,
    id: (T) -> String,
    transform: (T) -> R?,
): List<R> {
    val seenIds = mutableSetOf<String>()
    val seenTokens = mutableSetOf<String>()
    val items = mutableListOf<R>()
    var token: String? = null
    do {
        val (records, nextToken) = load(token)
        for (record in records) {
            if (seenIds.add(id(record))) transform(record)?.let(items::add)
        }
        token = nextToken?.takeIf(String::isNotEmpty)
        check(token == null || seenTokens.add(token)) { "Repeated Health Connect page token" }
    } while (token != null)
    return items
}
