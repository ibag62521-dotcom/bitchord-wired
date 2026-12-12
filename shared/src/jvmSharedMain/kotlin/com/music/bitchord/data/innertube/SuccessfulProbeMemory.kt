package com.music.bitchord.data.innertube

/** Exact request and session only; never treat a different byte range as verified. */
internal class SuccessfulProbeMemory(private val now: () -> Long) {
    data class Key(val url: String, val range: String, val headers: Map<String, String>, val session: Long)
    private val entries = LinkedHashMap<Key, Long>()
    @Synchronized fun contains(key: Key): Boolean = (entries[key] ?: 0L) > now()
    @Synchronized fun record(key: Key) {
        entries.entries.removeAll { it.value <= now() }
        if (entries.size >= 32) entries.remove(entries.keys.first())
        entries[key] = now() + 15_000L
    }
    @Synchronized fun forgetUrl(url: String) { entries.keys.removeAll { it.url == url } }
    @Synchronized fun clear() { entries.clear() }
}
