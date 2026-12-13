package com.music.bitchord.data.innertube.potoken

import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.async
import kotlinx.coroutines.runBlocking
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNotNull

class PoTokenConcurrentTest {
    @Test fun identicalRequestsShareCompletedMint() = runBlocking {
        var calls = 0
        val started = CompletableDeferred<Unit>()
        val release = CompletableDeferred<Unit>()
        val generator = PoTokenGenerator(createMinter = {
            object : PoTokenMinter {
                override val isExpired = false
                override val isDead = false
                override suspend fun generatePoToken(identifier: String): String {
                    if (identifier == "track") {
                        calls++
                        started.complete(Unit)
                        release.await()
                    }
                    return "test-token"
                }
                override fun close() {}
            }
        })
        val first = async(start = CoroutineStart.UNDISPATCHED) {
            generator.getWebClientPoToken("track", "visitor", "cookie")
        }
        started.await()
        val second = async(start = CoroutineStart.UNDISPATCHED) {
            generator.getWebClientPoToken("track", "visitor", "cookie")
        }
        release.complete(Unit)
        assertNotNull(first.await())
        assertNotNull(second.await())
        assertEquals(1, calls)
        generator.close()
    }
}
