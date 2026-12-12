package com.music.bitchord.data.innertube
import kotlin.test.Test
import kotlin.test.assertTrue
import kotlin.test.assertFalse
import kotlin.test.assertEquals
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.async
import kotlinx.coroutines.runBlocking

class SuccessfulProbeMemoryTest {
    @Test fun onlyExactRequestCanReuseValidation() {
        var time = 1L
        val m = SuccessfulProbeMemory { time }
        val key = SuccessfulProbeMemory.Key("https://example.com/audio", "bytes=1048576-", mapOf("Accept" to "audio/*"), 1L)
        m.record(key)
        assertTrue(m.contains(key))
        assertFalse(m.contains(key.copy(range = "bytes=0-")))
        assertFalse(m.contains(key.copy(headers = emptyMap())))
        assertFalse(m.contains(key.copy(session = 2L)))
        m.forgetUrl(key.url)
        assertFalse(m.contains(key))
        m.record(key)
        time += 15_001L
        assertFalse(m.contains(key))
    }

    @Test fun concurrentExactRequestsReuseOnlySuccessfulValidation() = runBlocking {
        val memory = SuccessfulProbeMemory { 1L }
        val key = SuccessfulProbeMemory.Key("https://example.com/audio", "bytes=1048576-", emptyMap(), 1L)
        val entered = CompletableDeferred<Unit>()
        val finish = CompletableDeferred<Unit>()
        var requests = 0
        val first = async(start = CoroutineStart.UNDISPATCHED) {
            memory.withRequest(key) { flight ->
                requests++
                entered.complete(Unit)
                finish.await()
                memory.recordIfCurrent(key, flight)
            }
        }
        entered.await()
        val second = async(start = CoroutineStart.UNDISPATCHED) {
            memory.withRequest(key) { flight ->
                if (memory.contains(key)) true else {
                    requests++
                    memory.recordIfCurrent(key, flight)
                }
            }
        }
        assertFalse(second.isCompleted)
        finish.complete(Unit)
        assertTrue(first.await())
        assertTrue(second.await())
        assertEquals(1, requests)
    }

    @Test fun failedRequestDoesNotPreventRetry() = runBlocking {
        val memory = SuccessfulProbeMemory { 1L }
        val key = SuccessfulProbeMemory.Key("https://example.com/audio", "bytes=0-", emptyMap(), 1L)
        memory.withRequest(key) { assertFalse(memory.contains(key)) }
        memory.withRequest(key) { flight ->
            assertFalse(memory.contains(key))
            assertTrue(memory.recordIfCurrent(key, flight))
        }
        assertTrue(memory.contains(key))
    }

    @Test fun refusalAndClearInvalidateInFlightResults() = runBlocking {
        val memory = SuccessfulProbeMemory { 1L }
        val key = SuccessfulProbeMemory.Key("https://example.com/audio", "bytes=0-", emptyMap(), 1L)
        memory.withRequest(key) { flight ->
            memory.forgetUrl(key.url)
            assertFalse(memory.recordIfCurrent(key, flight))
        }
        memory.withRequest(key) { flight ->
            memory.clear()
            assertFalse(memory.recordIfCurrent(key, flight))
        }
        assertFalse(memory.contains(key))
        memory.withRequest(key) { flight ->
            assertTrue(memory.recordIfCurrent(key, flight))
        }
        assertTrue(memory.contains(key))
    }
}
