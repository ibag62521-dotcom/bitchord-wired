package com.music.bitchord.data.innertube
import kotlin.test.Test
import kotlin.test.assertTrue
import kotlin.test.assertFalse

class ShortClientBackoffTest {
    @Test fun requiresRepeatedFailuresAndExpiresWithoutExtendingOnSkips() {
        var time = 1L
        val b = ShortClientBackoff { time }
        b.recordFailure("wireguard")
        assertFalse(b.shouldSkip("wireguard"))
        b.recordFailure("wireguard")
        assertTrue(b.shouldSkip("wireguard"))
        assertFalse(b.shouldSkip("direct"))
        time += 20_001L
        assertFalse(b.shouldSkip("wireguard"))
        b.recordFailure("wireguard")
        assertFalse(b.shouldSkip("wireguard"))
        b.recordFailure("wireguard")
        b.clear()
        assertFalse(b.shouldSkip("wireguard"))
    }
}
