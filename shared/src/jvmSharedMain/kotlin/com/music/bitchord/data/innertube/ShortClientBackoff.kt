package com.music.bitchord.data.innertube

/** Short route-scoped hint, never a content verdict. Skips and late failures
 * cannot extend an active cooldown. A different route starts afresh. */
internal class ShortClientBackoff(private val now: () -> Long) {
    private var route: String? = null
    private var failures = 0
    private var firstAt = 0L
    private var until = 0L

    @Synchronized fun recordFailure(key: String) {
        val time = now()
        if (route != key) {
            route = key
            failures = 0
            firstAt = time
            until = 0L
        }
        if (until > time) return
        if (until != 0L || time - firstAt > FAILURE_WINDOW_MS) {
            failures = 0
            firstAt = time
            until = 0L
        }
        if (failures == 0) firstAt = time
        if (++failures >= 2) {
            until = time + COOLDOWN_MS
            failures = 0
        }
    }

    @Synchronized fun shouldSkip(key: String): Boolean = route == key && until > now()
    @Synchronized fun recordSuccess(key: String) {
        if (route == key) clear()
    }
    @Synchronized fun clear() { route = null; failures = 0; firstAt = 0L; until = 0L }

    private companion object {
        const val FAILURE_WINDOW_MS = 20_000L
        const val COOLDOWN_MS = 60_000L
    }
}
