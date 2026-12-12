package com.music.bitchord.data.innertube

import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.async
import kotlinx.coroutines.runBlocking
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertNull
import kotlin.test.assertTrue

class PlaybackRaceTest {
    @Test fun directSuccessCancelsUnneededAlternate() = runBlocking {
        val direct = CompletableDeferred<String?>("direct")
        val alternate = CompletableDeferred<String?>()
        assertEquals(PlaybackRaceWinner("direct", PlaybackRaceRoute.DIRECT), firstVerifiedPlayback(direct, alternate))
        assertTrue(alternate.isCancelled)
    }

    @Test fun directMissWaitsForAlternate() = runBlocking {
        val direct = CompletableDeferred<String?>(null)
        val alternate = CompletableDeferred<String?>()
        val race = async(start = CoroutineStart.UNDISPATCHED) { firstVerifiedPlayback(direct, alternate) }
        assertFalse(race.isCompleted)
        alternate.complete("backup")
        assertEquals(PlaybackRaceWinner("backup", PlaybackRaceRoute.ALTERNATE), race.await())
    }

    @Test fun alternateMissWaitsForDirect() = runBlocking {
        val direct = CompletableDeferred<String?>()
        val alternate = CompletableDeferred<String?>(null)
        val race = async(start = CoroutineStart.UNDISPATCHED) { firstVerifiedPlayback(direct, alternate) }
        assertFalse(race.isCompleted)
        direct.complete("primary")
        assertEquals(PlaybackRaceWinner("primary", PlaybackRaceRoute.DIRECT), race.await())
    }

    @Test fun bothMissesLeaveFurtherFallbackAvailable() = runBlocking {
        assertNull(firstVerifiedPlayback(CompletableDeferred<String?>(null), CompletableDeferred<String?>(null)))
    }
}
