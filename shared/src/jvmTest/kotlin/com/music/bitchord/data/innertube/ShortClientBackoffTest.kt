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
        time += 60_001L
        assertFalse(b.shouldSkip("wireguard"))
        b.recordFailure("wireguard")
        assertFalse(b.shouldSkip("wireguard"))
        b.recordFailure("wireguard")
        b.clear()
        assertFalse(b.shouldSkip("wireguard"))
    }

    @Test fun lateFailuresCannotResetOrExtendCooldown() {
        var time = 1L
        val b = ShortClientBackoff { time }
        b.recordFailure("wireguard")
        b.recordFailure("wireguard")
        time += 25_000L
        b.recordFailure("wireguard")
        assertTrue(b.shouldSkip("wireguard"))
        time += 35_001L
        assertFalse(b.shouldSkip("wireguard"))
    }

    @Test fun successClearsOnlyMatchingRoute() {
        val b = ShortClientBackoff { 1L }
        b.recordFailure("wireguard")
        b.recordFailure("wireguard")
        b.recordSuccess("direct")
        assertTrue(b.shouldSkip("wireguard"))
        b.recordSuccess("wireguard")
        assertFalse(b.shouldSkip("wireguard"))
    }

    @Test fun staleHttpResponsesCannotPoisonNewSession() {
        val b = ShortClientBackoff { 1L }
        val old = b.generation()
        b.clear()
        b.recordHttpFailure("wireguard", old)
        b.recordHttpFailure("wireguard", old)
        assertFalse(b.shouldSkip("wireguard"))
        val current = b.generation()
        b.recordHttpFailure("wireguard", current)
        b.recordHttpFailure("wireguard", current)
        assertTrue(b.shouldSkip("wireguard"))
        b.recordHttpSuccess("wireguard", old)
        assertTrue(b.shouldSkip("wireguard"))
        b.recordHttpSuccess("wireguard", current)
        assertFalse(b.shouldSkip("wireguard"))
    }

    @Test fun isolatedFailuresDoNotBenchClient() {
        var time = 1L
        val b = ShortClientBackoff { time }
        b.recordFailure("wireguard")
        time += 20_001L
        b.recordFailure("wireguard")
        assertFalse(b.shouldSkip("wireguard"))
    }
}
