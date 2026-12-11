package com.music.bitchord.data

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue
import kotlin.test.assertNull

class UnplayableTracksTest {
    @Test fun verdictIsTrackSpecificAndCanBeCleared() {
        UnplayableTracks.clearAll()
        try {
            UnplayableTracks.mark("a")
            UnplayableTracks.mark("b")
            assertTrue(UnplayableTracks.remainingMs(UnplayableTracks.expiries.value["a"]) > 0L)
            assertNull(UnplayableTracks.expiries.value["other"])
            UnplayableTracks.clear("a")
            assertNull(UnplayableTracks.expiries.value["a"])
            assertTrue(UnplayableTracks.remainingMs(UnplayableTracks.expiries.value["b"]) > 0L)
            UnplayableTracks.clearAll()
            assertEquals(emptyMap(), UnplayableTracks.expiries.value)
        } finally { UnplayableTracks.clearAll() }
    }
}
