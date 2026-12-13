package com.music.bitchord.data.innertube

/** Process-local, short-lived hints. Never a permanent content verdict. */
internal class PlaybackRouteMemory(private val now: () -> Long) {
    private var preferUntil = 0L
    private var refusalWindowUntil = 0L
    private var recentRefusals = 0
    private var directHealthyUntil = 0L
    private var directSuccesses = 0
    private var lastDirectTrack: String? = null
    private var slowDirectUntil = 0L

    @Synchronized fun hedgeDelayMs(id: String): Long = when {
        prefersNewPipe(id) -> 150L
        refusalWindowUntil > now() && recentRefusals >= 2 -> 200L
        slowDirectUntil > now() -> 850L
        directSuccesses >= 2 && directHealthyUntil > now() -> 1_100L
        preferredInnerTube(id) != null -> 850L
        else -> 850L
    }
    private val tracks = LinkedHashMap<String, Long>()
    private val profiles = LinkedHashMap<Pair<String, String>, Long>()
    private val innerTube = LinkedHashMap<String, Pair<String, Long>>()

    @Synchronized fun confirmInnerTube(id: String, profile: String) {
        // These are ordinary direct audio clients with a catalog override.
        val client = profile.substringBefore("__")
        if (client !in setOf("WEB_REMIX", "WEB_CREATOR")) return
        if (innerTube.size >= 128) innerTube.remove(innerTube.keys.first())
        innerTube[id] = profile to (now() + 60_000L)
        tracks.remove(id)
        val time = now()
        if (directHealthyUntil <= time) {
            directSuccesses = 0
            lastDirectTrack = null
        }
        if (lastDirectTrack != id) directSuccesses = (directSuccesses + 1).coerceAtMost(2)
        lastDirectTrack = id
        directHealthyUntil = time + 30_000L
        recentRefusals = 0
        refusalWindowUntil = 0L
    }

    @Synchronized fun preferredInnerTube(id: String): String? = innerTube[id]
        ?.takeIf { it.second > now() && it.first !in rejectedProfiles(id) && it.first.substringBefore("__") !in rejectedProfiles(id) }
        ?.first?.substringBefore("__")

    @Synchronized fun forgetInnerTube(id: String) {
        innerTube.remove(id)
        resetDirectHealth()
    }

    @Synchronized fun recordSlowDirect() {
        slowDirectUntil = now() + 30_000L
    }

    private fun resetDirectHealth() {
        directHealthyUntil = 0L
        directSuccesses = 0
        lastDirectTrack = null
    }

    @Synchronized fun confirmNewPipe(id: String) {
        val t = now()
        innerTube.remove(id)
        resetDirectHealth()
        preferUntil = t + 60_000L
        if (tracks.size >= 128) tracks.remove(tracks.keys.first())
        tracks[id] = t + 300_000L
    }

    @Synchronized fun prefersNewPipe(id: String): Boolean =
        preferredInnerTube(id) == null && ((tracks[id] ?: 0L) > now() || preferUntil > now())

    @Synchronized fun rejectNewPipe(id: String) {
        tracks.remove(id)
        preferUntil = 0L
    }

    @Synchronized fun rejectProfile(id: String, profile: String) {
        resetDirectHealth()
        if (profiles.size >= 256) profiles.remove(profiles.keys.first())
        val at = now()
        if ((profiles[id to profile] ?: 0L) <= at) {
            if (refusalWindowUntil <= at) recentRefusals = 0
            recentRefusals = (recentRefusals + 1).coerceAtMost(8)
            refusalWindowUntil = at + 45_000L
        }
        profiles[id to profile] = at + 60_000L
    }

    @Synchronized fun rejectedProfiles(id: String): Set<String> {
        val t = now()
        profiles.entries.removeAll { it.value <= t }
        return profiles.keys.filter { it.first == id }.map { it.second }.toSet()
    }

    @Synchronized fun clear() {
        preferUntil = 0L
        tracks.clear()
        profiles.clear()
        innerTube.clear()
        slowDirectUntil = 0L
        resetDirectHealth()
        recentRefusals = 0
        refusalWindowUntil = 0L
    }
}
