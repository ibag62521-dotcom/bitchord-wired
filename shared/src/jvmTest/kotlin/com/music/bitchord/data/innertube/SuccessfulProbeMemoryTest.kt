package com.music.bitchord.data.innertube
import kotlin.test.Test
import kotlin.test.assertTrue
import kotlin.test.assertFalse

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
}
