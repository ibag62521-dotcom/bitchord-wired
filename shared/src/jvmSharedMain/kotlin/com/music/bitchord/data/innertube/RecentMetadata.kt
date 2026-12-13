package com.music.bitchord.data.innertube

import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

/** Bounded, exact-key reuse for optional metadata only. Errors and cancellation
 * are not cached unless the caller explicitly converts a definite miss into
 * a short-lived value. No independently running job survives its caller. */
internal class RecentMetadata<K : Any, V : Any>(private val now: () -> Long) {
    private data class Entry<V>(val value: V, val expiresAt: Long)
    private class Flight(val mutex: Mutex = Mutex(), var users: Int = 0)
    private val entries = LinkedHashMap<K, Entry<V>>()
    private val flights = HashMap<K, Flight>()

    @Synchronized private fun acquire(key: K): Flight =
        flights.getOrPut(key) { Flight() }.also { it.users++ }

    @Synchronized private fun release(key: K, flight: Flight) {
        flight.users--
        if (flight.users == 0 && flights[key] === flight) flights.remove(key)
    }

    @Synchronized private fun recent(key: K): V? =
        entries[key]?.takeIf { it.expiresAt > now() }?.value

    @Synchronized private fun save(key: K, value: V, ttlMs: Long) {
        entries.entries.removeAll { it.value.expiresAt <= now() }
        if (entries.size >= 32 && key !in entries) entries.remove(entries.keys.first())
        entries[key] = Entry(value, now() + ttlMs)
    }

    suspend fun get(key: K, load: suspend () -> Pair<V, Long>): V {
        currentCoroutineContext().ensureActive()
        recent(key)?.let { return it }
        val flight = acquire(key)
        try {
            return flight.mutex.withLock {
                currentCoroutineContext().ensureActive()
                recent(key)?.let { return@withLock it }
                val (value, ttlMs) = load()
                currentCoroutineContext().ensureActive()
                if (ttlMs > 0) save(key, value, ttlMs)
                value
            }
        } finally {
            release(key, flight)
        }
    }
}
