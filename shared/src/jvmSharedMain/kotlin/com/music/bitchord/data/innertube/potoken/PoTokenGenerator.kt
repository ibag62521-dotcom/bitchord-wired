package com.music.bitchord.data.innertube.potoken

import com.metrolist.innertubex.extraction.TokenProvider
import com.metrolist.innertubex.extraction.TokenProviderCapabilities
import com.metrolist.innertubex.extraction.strategy.PoTokenProviderKind
import com.music.bitchord.data.TrackLog
import com.music.bitchord.data.MonotonicClock
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withTimeoutOrNull

/**
 * One loaded BotGuard: a browser page that has run the challenge, holds an
 * integrity token, and mints PoTokens from it until it expires or dies. The
 * phone's is an Android WebView, the desktop's a JavaFX one; both drive the
 * same [PO_TOKEN_HTML].
 */
interface PoTokenMinter {
    /** Past the integrity token's lifetime, less a margin. */
    val isExpired: Boolean

    /** The page crashed, threw after start-up, or a mint timed out. */
    val isDead: Boolean

    /** A PoToken bound to [identifier] — a visitor data or a video id. */
    suspend fun generatePoToken(identifier: String): String

    /** Tears the page down, on whatever thread the browser needs. */
    fun close()
}

/**
 * BotGuard PoTokens for YouTube's web clients, minted in a browser page.
 *
 * Keeps one loaded page per session (visitor data): the session's streaming
 * token is minted once when the page is made, and each track's player token is
 * minted from the same page. A page that has expired, died or belongs to
 * another session is replaced; a mint that fails on an old page gets one retry
 * on a fresh one.
 *
 * @param createMinter loads a new BotGuard page; the platform's browser.
 * @param available whether this platform can host a page at all.
 */
class PoTokenGenerator(
    private val createMinter: suspend () -> PoTokenMinter,
    private val available: () -> Boolean = { true },
) {
    private val TAG = "PoTokenGenerator"

    @Volatile private var webViewBadImpl = false // whether the platform's browser turned out to be unusable

    private val webPoTokenGenLock = Mutex()
    private var webPoTokenSessionId: String? = null
    private var webPoTokenStreamingPot: String? = null
    private var webPoTokenGenerator: PoTokenMinter? = null
    private data class TokenKey(val videoId: String, val sessionId: String, val cookie: String?)
    private data class RecentToken(val value: PoTokenResult, val until: Long)
    private val recentTokens = LinkedHashMap<TokenKey, RecentToken>()
    private class TokenFlight(val mutex: Mutex = Mutex(), var users: Int = 0)
    private val flights = HashMap<TokenKey, TokenFlight>()
    private class TokenAttempt(var minter: PoTokenMinter? = null)

    @Synchronized private fun acquireFlight(key: TokenKey): TokenFlight =
        flights.getOrPut(key) { TokenFlight() }.also { it.users++ }

    @Synchronized private fun releaseFlight(key: TokenKey, flight: TokenFlight) {
        flight.users--
        if (flight.users == 0 && flights[key] === flight) flights.remove(key)
    }

    suspend fun getWebClientPoToken(videoId: String, sessionId: String, cookie: String? = null): PoTokenResult? {
        val supported = available()
        TrackLog.d(TAG, "WebView state: supported=$supported, badImpl=$webViewBadImpl")
        if (!supported || webViewBadImpl) {
            TrackLog.d(TAG, "WebView not available: supported=$supported, badImpl=$webViewBadImpl")
            return null
        }
        val key = TokenKey(videoId, sessionId, cookie)
        val flight = acquireFlight(key)
        val attempt = TokenAttempt()
        return try {
            val result = withTimeoutOrNull(POTOKEN_TIMEOUT_MS) {
                flight.mutex.withLock {
                    getWebClientPoToken(videoId, sessionId, forceRecreate = false, cookie = cookie, attempt = attempt)
                }
            }
            if (result == null) {
                TrackLog.w(TAG, "poToken generation timed out after ${POTOKEN_TIMEOUT_MS}ms; proceeding without PoToken")
                // A waiter that never minted anything cannot invalidate a
                // shared page, and a late timeout cannot close its replacement.
                attempt.minter?.let { clearGenerator(it) }
            }
            result
        } catch (e: CancellationException) {
            throw e
        } catch (e: BadWebViewException) {
            TrackLog.e(TAG, "Could not obtain PO token because WebView is unavailable")
            webViewBadImpl = true
            null
        } catch (e: Exception) {
            TrackLog.e(TAG, "PO token generation failed type=${e::class.simpleName ?: "unknown"}")
            throw e
        } finally {
            releaseFlight(key, flight)
        }
    }

    suspend fun close() {
        clearGenerator()
    }

    private suspend fun clearGenerator(expected: PoTokenMinter? = null) {
        webPoTokenGenLock.withLock {
            if (expected != null && webPoTokenGenerator !== expected) return@withLock
            try {
                webPoTokenGenerator?.close()
            } catch (error: Exception) {
                TrackLog.e(TAG, "PO token WebView cleanup failed type=${error::class.simpleName ?: "unknown"}")
            }
            recentTokens.clear()
            webPoTokenGenerator = null
            webPoTokenStreamingPot = null
            webPoTokenSessionId = null
        }
    }

    private companion object {
        const val POTOKEN_TIMEOUT_MS = 8_000L
    }

    private suspend fun getWebClientPoToken(
        videoId: String, sessionId: String, forceRecreate: Boolean, cookie: String?, attempt: TokenAttempt,
    ): PoTokenResult {
        val key = TokenKey(videoId, sessionId, cookie)
        val (poTokenGenerator, streamingPot, hasBeenRecreated) =
            webPoTokenGenLock.withLock {
                val shouldRecreate =
                    forceRecreate || webPoTokenGenerator == null || webPoTokenGenerator!!.isExpired ||
                        webPoTokenGenerator!!.isDead ||
                        webPoTokenSessionId != sessionId
                if (!shouldRecreate) {
                    recentTokens[key]?.takeIf { it.until > MonotonicClock.nowMs() }?.let {
                        TrackLog.d(TAG, "Reused recent PO token for the same session and track")
                        return it.value
                    }
                }
                if (shouldRecreate) {
                    recentTokens.clear()
                    TrackLog.d(TAG, "Creating new PoTokenWebView (forceRecreate=$forceRecreate)")
                    webPoTokenGenerator?.close()
                    webPoTokenGenerator = null
                    webPoTokenStreamingPot = null
                    webPoTokenSessionId = null
                    val newGenerator = createMinter()
                    val newStreamingPot = try {
                        newGenerator.generatePoToken(sessionId)
                    } catch (t: Throwable) {
                        runCatching { newGenerator.close() }
                        throw t
                    }
                    webPoTokenGenerator = newGenerator
                    webPoTokenStreamingPot = newStreamingPot
                    webPoTokenSessionId = sessionId
                    TrackLog.d(TAG, "Streaming PO token generated")
                }
                Triple(webPoTokenGenerator!!, webPoTokenStreamingPot!!, shouldRecreate)
            }
        attempt.minter = poTokenGenerator
        val playerPot = try {
            poTokenGenerator.generatePoToken(videoId)
        } catch (throwable: Throwable) {
            // A superseded audio/video request must not close a healthy shared WebView.
            if (throwable is CancellationException) throw throwable
            if (hasBeenRecreated) {
                throw throwable
            } else {
                TrackLog.e(TAG, "PO-token generation failed; recreating WebView")
                attempt.minter = null
                return getWebClientPoToken(videoId = videoId, sessionId = sessionId, forceRecreate = true, cookie = cookie, attempt = attempt)
            }
        }
        attempt.minter = null
        TrackLog.d(TAG, "PO token generated successfully")
        val result = PoTokenResult(
            playerRequestPoToken = streamingPot,
            streamingDataPoToken = playerPot,
        )
        webPoTokenGenLock.withLock {
            if (webPoTokenGenerator === poTokenGenerator && webPoTokenSessionId == sessionId && !poTokenGenerator.isDead && !poTokenGenerator.isExpired) {
                recentTokens.entries.removeAll { it.value.until <= MonotonicClock.nowMs() }
                if (recentTokens.size >= 16) recentTokens.remove(recentTokens.keys.first())
                recentTokens[key] = RecentToken(result, MonotonicClock.nowMs() + 8_000L)
            }
        }
        return result
    }

    /** This generator as InnerTubeX's token provider, for WEB_REMIX and the other BotGuard clients. */
    fun asTokenProvider(): TokenProvider = object : TokenProvider {
        override val capabilities = TokenProviderCapabilities(
            providers = setOf(PoTokenProviderKind.WEB_BOTGUARD),
            usesWebView = true,
        )

        override suspend fun getPoToken(
            videoId: String,
            visitorData: String,
            cookie: String?,
        ): com.metrolist.innertubex.extraction.PoTokenResult? =
            getWebClientPoToken(videoId, visitorData, cookie)?.let { token ->
                com.metrolist.innertubex.extraction.PoTokenResult(
                    playerRequestToken = token.playerRequestPoToken,
                    streamingDataToken = token.streamingDataPoToken,
                    visitorData = visitorData,
                )
            }

        override suspend fun close() {
            this@PoTokenGenerator.close()
        }
    }
}
