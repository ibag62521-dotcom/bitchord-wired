package com.music.bitchord.data.innertube

/** Process-local, short-lived hints. Never a permanent content verdict. */
internal class PlaybackRouteMemory(private val now: () -> Long) {
    private var preferUntil = 0L
    private val tracks = LinkedHashMap<String, Long>()
    private val profiles = LinkedHashMap<Pair<String, String>, Long>()

    @Synchronized fun confirmNewPipe(id: String) {
        val t = now()
        if ((tracks[id] ?: 0L) <= t && preferUntil <= t) preferUntil = t + 60_000L
        if (tracks.size >= 128) tracks.remove(tracks.keys.first())
        tracks[id] = t + 300_000L
    }

    @Synchronized fun prefersNewPipe(id: String): Boolean =
        (tracks[id] ?: 0L) > now() || preferUntil > now()

    @Synchronized fun rejectNewPipe(id: String) {
        tracks.remove(id)
        preferUntil = 0L
    }

    @Synchronized fun rejectProfile(id: String, profile: String) {
        if (profiles.size >= 256) profiles.remove(profiles.keys.first())
        profiles[id to profile] = now() + 60_000L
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
    }
}
