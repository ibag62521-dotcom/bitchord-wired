package com.music.bitchord.data.innertube

import kotlin.test.Test
import kotlin.test.assertTrue
import kotlin.test.assertFalse
import kotlin.test.assertEquals

class PlaybackRouteMemoryTest {
    @Test fun repeatedDirectRefusalsShortenOnlyTheTemporaryHedge() {
        var time = 1L
        val m = PlaybackRouteMemory { time }
        assertEquals(850L, m.hedgeDelayMs("new"))
        m.rejectProfile("a", "WEB_REMIX__po")
        m.rejectProfile("a", "WEB_REMIX__po")
        assertEquals(850L, m.hedgeDelayMs("new"))
        m.rejectProfile("a", "WEB_CREATOR__po")
        assertEquals(200L, m.hedgeDelayMs("new"))
        time += 45_001L
        assertEquals(850L, m.hedgeDelayMs("new"))
        m.confirmNewPipe("a")
        assertEquals(150L, m.hedgeDelayMs("new"))
        m.clear()
        assertEquals(850L, m.hedgeDelayMs("new"))
    }
    @Test fun twoDistinctRecentDirectSuccessesTemporarilyExtendHedge() {
        var time = 1L
        val m = PlaybackRouteMemory { time }
        m.confirmInnerTube("a", "WEB_REMIX__po")
        m.confirmInnerTube("a", "WEB_REMIX__po")
        assertEquals(850L, m.hedgeDelayMs("b"))
        m.confirmInnerTube("b", "WEB_REMIX__po")
        assertEquals(1_100L, m.hedgeDelayMs("c"))
        time += 30_001L
        assertEquals(850L, m.hedgeDelayMs("c"))
        m.confirmInnerTube("c", "WEB_REMIX__po")
        m.confirmInnerTube("d", "WEB_REMIX__po")
        m.rejectProfile("e", "WEB_REMIX__po")
        assertEquals(850L, m.hedgeDelayMs("f"))
    }

    @Test fun slowDirectTemporarilyDisablesLongerHedge() {
        var time = 1L
        val m = PlaybackRouteMemory { time }
        m.confirmInnerTube("a", "WEB_REMIX__po")
        m.confirmInnerTube("b", "WEB_REMIX__po")
        assertEquals(1_100L, m.hedgeDelayMs("c"))
        m.recordSlowDirect()
        m.confirmInnerTube("c", "WEB_REMIX__po")
        assertEquals(850L, m.hedgeDelayMs("d"))
        time += 30_001L
        m.confirmInnerTube("d", "WEB_REMIX__po")
        m.confirmInnerTube("e", "WEB_REMIX__po")
        assertEquals(1_100L, m.hedgeDelayMs("f"))
    }

    @Test fun confirmedInnerTubeOnlyOverridesForSameTrack() {
        var time = 1L
        val m = PlaybackRouteMemory { time }
        m.confirmNewPipe("a")
        m.confirmInnerTube("b", "WEB_REMIX__po")
        assertEquals("WEB_REMIX", m.preferredInnerTube("b"))
        assertFalse(m.prefersNewPipe("b"))
        assertTrue(m.prefersNewPipe("a"))
        m.rejectProfile("b", "WEB_REMIX__po")
        assertEquals(null, m.preferredInnerTube("b"))
        time += 60_001L
        assertEquals(null, m.preferredInnerTube("b"))
    }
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
