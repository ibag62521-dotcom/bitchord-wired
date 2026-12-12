package com.music.bitchord.data.innertube

import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

/** Exact request and session only; never treat a different byte range as verified. */
internal class SuccessfulProbeMemory(private val now: () -> Long) {
    data class Key(val url: String, val range: String, val headers: Map<String, String>, val session: Long)
    private val entries = LinkedHashMap<Key, Long>()

    // One network validation at a time for an identical request. Waiters only
    // reuse a positive result; a failed call does not poison the next attempt.
    internal class Flight {
        val mutex = Mutex()
        var users = 0
    }
    private val flights = HashMap<Key, Flight>()

    @Synchronized private fun acquire(key: Key): Flight =
        flights.getOrPut(key) { Flight() }.also { it.users++ }

    @Synchronized private fun release(key: Key, flight: Flight) {
        flight.users--
        if (flight.users == 0 && flights[key] === flight) flights.remove(key)
    }

    suspend fun <T> withRequest(key: Key, block: suspend (Flight) -> T): T {
        val flight = acquire(key)
        try {
            return flight.mutex.withLock { block(flight) }
        } finally {
            release(key, flight)
        }
    }

    // An actual playback refusal or settings/session reset must win over a
    // probe completing late. A new flight can validate independently.
    @Synchronized fun isCurrent(key: Key, flight: Flight): Boolean =
        flights[key] === flight

    @Synchronized fun recordIfCurrent(key: Key, flight: Flight): Boolean {
        if (!isCurrent(key, flight)) return false
        record(key)
        return true
    }
    @Synchronized fun contains(key: Key): Boolean = (entries[key] ?: 0L) > now()
    @Synchronized fun record(key: Key) {
        entries.entries.removeAll { it.value <= now() }
        if (entries.size >= 32) entries.remove(entries.keys.first())
        entries[key] = now() + 15_000L
    }
    @Synchronized fun forgetUrl(url: String) {
        entries.keys.removeAll { it.url == url }
        flights.keys.removeAll { it.url == url }
    }
    @Synchronized fun clear() {
        entries.clear()
        flights.clear()
    }
}
