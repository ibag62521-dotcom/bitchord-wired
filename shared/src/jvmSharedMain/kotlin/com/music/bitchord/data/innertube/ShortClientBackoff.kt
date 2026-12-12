package com.music.bitchord.data.innertube

/** Short, route-scoped hint, never a content verdict. Skipped calls do not extend it. */
internal class ShortClientBackoff(private val now: () -> Long) {
    private var route: String? = null
    private var failures = 0
    private var firstAt = 0L
    private var until = 0L

    @Synchronized fun recordFailure(key: String) {
        val time = now()
        if (route != key || time - firstAt > 20_000L) {
            route = key
            failures = 0
            firstAt = time
            until = 0L
        }
        if (until > time) return
        if (++failures >= 2) {
            until = time + 20_000L
            failures = 0
            firstAt = time
        }
    }

    @Synchronized fun shouldSkip(key: String): Boolean = route == key && until > now()
    @Synchronized fun clear() { route = null; failures = 0; firstAt = 0L; until = 0L }
}
