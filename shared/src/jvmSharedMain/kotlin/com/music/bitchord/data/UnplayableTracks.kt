package com.music.bitchord.data

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

/** UI-only playback verdicts; never deletes songs or blocks retrying them. */
object UnplayableTracks {
    private const val TTL_MS = 10 * 60 * 1000L
    private const val MAX_ENTRIES = 500
    private val _expiries = MutableStateFlow<Map<String, Long>>(emptyMap())
    val expiries = _expiries.asStateFlow()

    fun mark(videoId: String, temporary: Boolean = false) {
        if (videoId.isBlank()) return
        val now = MonotonicClock.nowMs()
        _expiries.update { old ->
            val live = old.filterValues { it > now }
            val bounded = if (live.size >= MAX_ENTRIES) live.entries.sortedByDescending { it.value }
                .take(MAX_ENTRIES - 1).associate { it.key to it.value } else live
            bounded + (videoId to now + (if (temporary) 60_000L else TTL_MS))
        }
    }

    fun remainingMs(expiry: Long?): Long = ((expiry ?: 0L) - MonotonicClock.nowMs()).coerceAtLeast(0L)

    fun clear(videoId: String) { _expiries.update { it - videoId } }

    fun clearAll() { _expiries.value = emptyMap() }
}
