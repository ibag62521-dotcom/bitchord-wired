package com.music.bitchord.data.innertube

import kotlin.test.Test
import kotlin.test.assertTrue
import kotlin.test.assertFalse
import kotlin.test.assertEquals

class PlaybackRouteMemoryTest {
    @Test fun confirmedPlaybackPrefersNewPipeTemporarily() {
        var time = 1L
        val m = PlaybackRouteMemory { time }
        assertFalse(m.prefersNewPipe("a"))
        m.confirmNewPipe("a")
        assertTrue(m.prefersNewPipe("b"))
        time += 60_001L
        assertFalse(m.prefersNewPipe("b"))
        assertTrue(m.prefersNewPipe("a"))
        m.rejectNewPipe("a")
        assertFalse(m.prefersNewPipe("a"))
    }
    @Test fun rejectedProfilesAreTrackScopedAndExpire() {
        var time = 1L
        val m = PlaybackRouteMemory { time }
        m.rejectProfile("a", "WEB_REMIX__po")
        assertEquals(setOf("WEB_REMIX__po"), m.rejectedProfiles("a"))
        assertTrue(m.rejectedProfiles("b").isEmpty())
        time += 60_001L
        assertTrue(m.rejectedProfiles("a").isEmpty())
        m.confirmNewPipe("a")
        m.clear()
        assertFalse(m.prefersNewPipe("a"))
    }
}
