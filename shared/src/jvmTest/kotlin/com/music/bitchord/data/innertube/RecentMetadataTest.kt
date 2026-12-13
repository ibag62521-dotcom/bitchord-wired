package com.music.bitchord.data.innertube

import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.async
import kotlinx.coroutines.runBlocking
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFailsWith

class RecentMetadataTest {
    @Test fun concurrentIdenticalLookupsShareOneResult() = runBlocking {
        val memory = RecentMetadata<String, String> { 1L }
        val started = CompletableDeferred<Unit>()
        val finish = CompletableDeferred<Unit>()
        var calls = 0
        val first = async(start = CoroutineStart.UNDISPATCHED) {
            memory.get("track/session") {
                calls++
                started.complete(Unit)
                finish.await()
                "lyrics" to 30_000L
            }
        }
        started.await()
        val second = async(start = CoroutineStart.UNDISPATCHED) {
            memory.get("track/session") { calls++; "wrong" to 30_000L }
        }
        finish.complete(Unit)
        assertEquals("lyrics", first.await())
        assertEquals("lyrics", second.await())
        assertEquals(1, calls)
    }

    @Test fun missExpiresAndOtherKeysRemainIndependent() = runBlocking {
        var time = 1L
        val memory = RecentMetadata<String, String> { time }
        assertEquals("", memory.get("a/session1") { "" to 120_000L })
        assertEquals("", memory.get("a/session1") { "unexpected" to 30_000L })
        assertEquals("other", memory.get("b/session1") { "other" to 30_000L })
        assertEquals("new login", memory.get("a/session2") { "new login" to 30_000L })
        time += 120_001L
        assertEquals("recovered", memory.get("a/session1") { "recovered" to 30_000L })
    }

    @Test fun transientFailuresDoNotPoisonCache() = runBlocking {
        val memory = RecentMetadata<String, String> { 1L }
        assertFailsWith<IllegalStateException> {
            memory.get("a") { error("network") }
        }
        assertEquals("recovered", memory.get("a") { "recovered" to 30_000L })
    }
}
