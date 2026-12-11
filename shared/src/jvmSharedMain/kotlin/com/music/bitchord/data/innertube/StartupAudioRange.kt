package com.music.bitchord.data.innertube

import com.music.bitchord.data.Http
import com.music.bitchord.data.MonotonicClock
import com.music.bitchord.data.TrackLog
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withTimeoutOrNull
import kotlin.coroutines.resume
import okhttp3.Call
import okhttp3.Callback
import okhttp3.HttpUrl
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import okhttp3.Request
import okhttp3.Response
import java.io.IOException
import java.io.InterruptedIOException
import java.util.concurrent.CompletableFuture
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.TimeUnit
import java.util.concurrent.TimeoutException

/**
 * Starts the opening audio range while the resolver checks a later range.
 * The resolver approves the opening response before Media3 can read it.
 * Media3 reads its original body and still owns closing it.
 */
object StartupAudioRange {
    private const val MAX_OPENINGS = 2
    private const val EXPIRY_MS = 4_000L
    private const val HANDOFF_WAIT_MS = 350L
    private const val VERIFY_WAIT_MS = 2_250L
    private const val HEAD_BYTES = 4L * 1024

    private val scope = CoroutineScope(Dispatchers.IO)
    private val openings = ConcurrentHashMap<HttpUrl, Opening>()

    val playbackClient by lazy {
        Http.client.newBuilder().addInterceptor { chain ->
            val request = chain.request()
            take(request, chain.call()) ?: chain.proceed(request)
        }.build()
    }

    internal fun prepare(videoId: String, url: String, headers: Map<String, String>): Opening? {
        val parsed = url.toHttpUrlOrNull() ?: return null
        if (!parsed.isHttps || !(parsed.host == "googlevideo.com" || parsed.host.endsWith(".googlevideo.com"))) {
            return null
        }
        val length = parsed.queryParameter("clen")?.toLongOrNull() ?: return null
        val chunk = PlayerClient.rangeBytesFor(url)
        if (chunk == Long.MAX_VALUE || length < HEAD_BYTES) return null
        val end = minOf(length, chunk) - 1
        val request = Request.Builder().url(parsed).apply {
            headers.forEach { (name, value) -> header(name, value) }
            header("Range", "bytes=0-$end")
            header("Accept-Encoding", "identity")
        }.build()
        val opening = synchronized(openings) {
            if (openings.size >= MAX_OPENINGS || openings.containsKey(parsed)) return null
            Opening(videoId, Http.client.newCall(request)).also { openings[parsed] = it }
        }
        scope.launch {
            delay(EXPIRY_MS)
            discard(opening)
        }
        opening.call.enqueue(object : Callback {
            override fun onFailure(call: Call, e: IOException) {
                opening.ready.complete(null)
            }

            override fun onResponse(call: Call, response: Response) {
                val usable = try {
                    response.code == 206 &&
                        response.header("Content-Range") == "bytes 0-$end/$length" &&
                        response.header("Content-Type")?.startsWith("audio/", ignoreCase = true) == true &&
                        response.body?.source()?.request(HEAD_BYTES) == true
                } catch (_: IOException) {
                    false
                }
                if (!usable || !opening.ready.complete(response)) {
                    opening.ready.complete(null)
                    response.close()
                }
            }
        })
        return opening
    }

    internal suspend fun verify(videoId: String, url: String, headers: Map<String, String>): Boolean {
        val opening = prepare(videoId, url, headers) ?: return false
        try {
            opening.approved = hasVerifiedBytes(opening)
            return opening.approved
        } finally {
            if (!opening.approved) discard(opening)
        }
    }

    internal suspend fun hasVerifiedBytes(opening: Opening): Boolean =
        withTimeoutOrNull(VERIFY_WAIT_MS) {
            suspendCancellableCoroutine { waiter ->
                opening.ready.whenComplete { response, _ -> waiter.resume(response != null) }
            }
        } == true

    internal fun discard(opening: Opening) {
        if (openings.remove(opening.request.url, opening)) opening.cancel()
    }

    private fun take(request: Request, playbackCall: Call): Response? {
        val opening = openings[request.url] ?: return null
        if (!opening.approved || request.method != "GET" ||
            request.headers.toMultimap() != opening.request.headers.toMultimap() ||
            !openings.remove(request.url, opening)
        ) return null

        var handedOff = false
        try {
            val started = MonotonicClock.nowMs()
            val response = opening.ready.get(HANDOFF_WAIT_MS, TimeUnit.MILLISECONDS)
            if (response == null || playbackCall.isCanceled()) return null
            TrackLog.d(
                "BitChord",
                "TIMING opening audio range reused (wait ${MonotonicClock.nowMs() - started}ms)",
                about = opening.videoId,
            )
            handedOff = true
            return response
        } catch (_: TimeoutException) {
            return null
        } catch (_: InterruptedException) {
            Thread.currentThread().interrupt()
            throw InterruptedIOException()
        } finally {
            if (!handedOff) opening.cancel()
        }
    }

    internal class Opening(val videoId: String, val call: Call) {
        val request: Request get() = call.request()
        val ready = CompletableFuture<Response?>()
        @Volatile var approved = false

        fun cancel() {
            call.cancel()
            if (!ready.complete(null)) ready.getNow(null)?.close()
        }
    }
}
