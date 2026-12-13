package com.music.bitchord.data

import com.music.bitchord.data.innertube.ShortClientBackoff

import okhttp3.ConnectionPool
import okhttp3.Call
import okhttp3.Connection
import okhttp3.EventListener
import okhttp3.Handshake
import okhttp3.Protocol
import okhttp3.Response
import okhttp3.Dispatcher
import okhttp3.OkHttpClient
import okhttp3.ResponseBody
import okio.Buffer
import okio.BufferedSource
import okio.ForwardingSource
import okio.Source
import okio.buffer
import java.io.IOException
import java.net.InetAddress
import java.net.InetSocketAddress
import java.net.Proxy
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicLong

/**
 * One OkHttp client for the whole app.
 *
 * This matters: googlevideo binds a stream URL to the connection context of
 * the `player` request that minted it. If Innertube and ExoPlayer used
 * separate HTTP stacks they could resolve to different addresses (v4 vs v6)
 * and the media fetch would come back 403. Sharing the client keeps DNS,
 * address family and connection pooling identical for both.
 *
 * That sharing has a cost the defaults don't budget for. Every request the
 * app makes — [Innertube]'s player/browse calls, NewPipe's own signature and
 * `next`-endpoint fetches, [ChunkedDataSource][com.music.bitchord.playback.ChunkedDataSource]
 * and [AudioCache][com.music.bitchord.playback.AudioCache]'s multi-megabyte
 * chunk downloads, and every [StreamResolver] probe — funnels through this
 * one client, and OkHttp's stock [Dispatcher] allows only 5 requests in
 * flight to a single host at a time. A track streaming while its successor
 * pre-caches is two or three of those requests already; a resolve running
 * alongside them queues behind whichever is occupying the rest — invisibly,
 * since a request stuck in OkHttp's queue and a slow server both just look
 * like a request that took several extra seconds. Sized well past anything
 * this app actually drives concurrently, so the queue is never the reason a
 * request was slow.
 */
object Http {

    // ---- Temporary data-usage instrumentation --------------------------
    //
    // Added to answer, with real numbers instead of code-reading, which of
    // this app's network callers actually account for the reported data
    // usage (issue #48): every request funnels through this one client, so
    // a network interceptor here sees every byte the app receives,
    // regardless of which subsystem asked for it. Categorised by host —
    // googlevideo.com is YouTube's own audio bytes (and StreamResolver's
    // probes, distinguishable by their small actual read against a 2MB
    // Range ask), a canvas provider's CDN is motion artwork, youtube.com /
    // youtubei is API/extraction traffic. Grep logcat for "BCDataUsage"
    // during a play session; each line is one response with its actual
    // transferred bytes and the running total for its host.
    //
    // Left in place rather than deleted — the investigation this served is
    // not the last one this app will need — but off by default: flip to
    // true only while actively measuring. Wrapping every response body in a
    // counting source and writing a log line per request is not free, and
    // paying that on every install for a question already answered is the
    // wrong trade.
    private const val USAGE_LOGGING_ENABLED = false
    private const val USAGE_TAG = "BCDataUsage"
    private val usageTotals = ConcurrentHashMap<String, AtomicLong>()

    private class CountingSource(source: Source, private val onClose: (Long) -> Unit) :
        ForwardingSource(source) {
        private var bytes = 0L
        override fun read(sink: Buffer, byteCount: Long): Long {
            val read = super.read(sink, byteCount)
            if (read > 0) bytes += read
            return read
        }
        override fun close() {
            super.close()
            onClose(bytes)
        }
    }

    private class CountedBody(
        private val delegate: ResponseBody,
        private val counted: BufferedSource,
    ) : ResponseBody() {
        override fun contentType() = delegate.contentType()
        override fun contentLength() = delegate.contentLength()
        override fun source() = counted
    }

    private val usageInterceptor = okhttp3.Interceptor { chain ->
        val request = chain.request()
        val response = chain.proceed(request)
        val body = response.body
        if (body == null) {
            response
        } else {
            val host = request.url.host
            val range = request.header("Range")
            val counting = CountingSource(body.source()) { bytes ->
                val total = usageTotals.computeIfAbsent(host) { AtomicLong() }.addAndGet(bytes)
                DebugLog.d(
                    USAGE_TAG,
                    "$host ${request.method} ${request.url.encodedPath} " +
                        "range=$range status=${response.code} bytes=$bytes total[$host]=$total",
                )
            }.buffer()
            response.newBuilder().body(CountedBody(body, counting)).build()
        }
    }
    // ---- End temporary instrumentation ----------------------------------

    /**
     * Adds the WebDAV Basic credential to requests aimed at the configured
     * server, so both PROPFIND listings and ExoPlayer's media fetches (which
     * share this client via OkHttpDataSource) authenticate the same way.
     *
     * Read off [com.music.bitchord.data.webdav.WebDavAuth] rather than prefs
     * so the network layer never touches storage: AppSettings publishes here.
     */
    private val webDavInterceptor = okhttp3.Interceptor { chain ->
        val request = chain.request()
        if (request.header("Authorization") == null &&
            com.music.bitchord.data.webdav.WebDavAuth.shouldAuthorize(request.url.host)
        ) {
            val header = com.music.bitchord.data.webdav.WebDavAuth.authHeader
            if (!header.isNullOrBlank()) {
                return@Interceptor chain.proceed(
                    request.newBuilder().header("Authorization", header).build(),
                )
            }
        }
        chain.proceed(request)
    }

    /** Frozen at process startup: API, Media3 playback and downloads share the route. */
    @Volatile private var startupRoute: AppProxyRoute = AppProxyRoute.DIRECT
    @Volatile private var preparedClient: OkHttpClient? = null
    @Volatile private var startupProxyAuthorization: String? = null

    val configuredRoute: AppProxyRoute
        get() = startupRoute

    internal val visionPlayerHealth = ShortClientBackoff { MonotonicClock.nowMs() }

    /**
     * Observe the real player response, including background extraction and
     * both legacy/current visionOS profiles (client 101). Never manufacture
     * an HTTP response, block a request, or treat a caption 400 as a player failure.
     */
    private val visionHealthInterceptor = okhttp3.Interceptor { chain ->
        val request = chain.request()
        val host = request.url.host
        val isVisionPlayer = request.url.encodedPath == "/youtubei/v1/player" &&
            request.header("X-YouTube-Client-Name") == "101" &&
            (host == "youtube.com" || host.endsWith(".youtube.com") || host == "youtubei.googleapis.com")
        val generation = if (isVisionPlayer) visionPlayerHealth.generation() else null
        val response = chain.proceed(request)
        if (generation != null && response.code == 400) {
            visionPlayerHealth.recordHttpFailure(startupRoute.kind.toString(), generation)
        }
        response
    }

    @Synchronized
    fun configureAtStartup(route: AppProxyRoute, proxyAuthorization: String? = null) {
        check(preparedClient == null) { "Proxy changes require restarting BitChord" }
        val validated = route.validated()
        require(validated.kind != AppProxyKind.WIREGUARD_LOCAL || !proxyAuthorization.isNullOrBlank()) {
            "An authenticated local WireGuard proxy requires a startup credential"
        }
        startupRoute = validated
        startupProxyAuthorization = proxyAuthorization
    }

    val client: OkHttpClient
        get() = preparedClient ?: synchronized(this) {
            preparedClient ?: newClient().also { preparedClient = it }
        }

    /**
     * Only observe the actual selected route. Do not change DNS, TLS, proxy
     * authentication or retry policy based on timing alone. Never log a full
     * signed media URL, address, header, credential, or exception message.
     */
    private class WireGuardTiming(private val category: String, private val endpoint: String, private val client: String) : EventListener() {
        private val startedAt = MonotonicClock.nowMs()
        private var dnsAt = 0L
        private var dnsMs = 0L
        private var connectAt = 0L
        private var connectMs = 0L
        private var tlsAt = 0L
        private var tlsMs = 0L
        private var connects = 0
        private var acquisitions = 0
        private var requestAt = 0L
        private var reported = false

        override fun dnsStart(call: Call, domainName: String) {
            dnsAt = MonotonicClock.nowMs()
        }

        override fun dnsEnd(call: Call, domainName: String, inetAddressList: List<InetAddress>) {
            if (dnsAt != 0L) dnsMs += MonotonicClock.nowMs() - dnsAt
            dnsAt = 0L
        }

        override fun connectStart(call: Call, inetSocketAddress: InetSocketAddress, proxy: Proxy) {
            connects++
            connectAt = MonotonicClock.nowMs()
        }

        private fun finishConnect() {
            if (connectAt != 0L) connectMs += MonotonicClock.nowMs() - connectAt
            connectAt = 0L
        }

        override fun connectEnd(call: Call, inetSocketAddress: InetSocketAddress, proxy: Proxy, protocol: Protocol?) {
            finishConnect()
        }

        override fun connectFailed(
            call: Call, inetSocketAddress: InetSocketAddress, proxy: Proxy,
            protocol: Protocol?, ioe: IOException,
        ) {
            finishConnect()
        }

        override fun secureConnectStart(call: Call) {
            tlsAt = MonotonicClock.nowMs()
        }

        override fun secureConnectEnd(call: Call, handshake: Handshake?) {
            if (tlsAt != 0L) tlsMs += MonotonicClock.nowMs() - tlsAt
            tlsAt = 0L
        }

        override fun connectionAcquired(call: Call, connection: Connection) {
            acquisitions++
        }

        override fun requestHeadersStart(call: Call) {
            requestAt = MonotonicClock.nowMs()
        }

        override fun responseHeadersEnd(call: Call, response: Response) {
            val elapsed = MonotonicClock.nowMs() - startedAt
            if (reported || (elapsed < 750L && response.isSuccessful)) return
            reported = true
            log(elapsed, "HTTP ${response.code}")
        }

        override fun callFailed(call: Call, ioe: IOException) {
            if (!reported && !call.isCanceled()) log(MonotonicClock.nowMs() - startedAt, ioe.javaClass.simpleName)
        }

        private fun log(elapsed: Long, status: String) {
            val responseMs = if (requestAt != 0L) MonotonicClock.nowMs() - requestAt else 0L
            // connectMs includes CONNECT/TLS on a new proxy connection; TLS
            // is a nested measurement, not a number to add to connectMs.
            TrackLog.d("BitChord", "WG HTTP $category endpoint=$endpoint client=$client total=${elapsed}ms dns=${dnsMs}ms connect=${connectMs}ms tls=${tlsMs}ms requestToHeaders=${responseMs}ms connects=$connects acquired=$acquisitions $status")
        }
    }

    private fun newClient(): OkHttpClient = OkHttpClient.Builder()
        .apply {
            if (startupRoute.kind != AppProxyKind.DIRECT) proxy(startupRoute.javaProxy())
            // WireGuard's loopback listener requires per-process Basic auth.
            // OkHttp answers *proxy* 407 challenges, never sends the credential
            // as an Authorization header to Google/YouTube origins.
            if (startupRoute.kind == AppProxyKind.WIREGUARD_LOCAL) {
                eventListenerFactory { call ->
                    val request = call.request()
                    val host = request.url.host
                    val endpoint = request.url.encodedPath.takeIf { it in setOf(
                        "/youtubei/v1/player", "/youtubei/v1/browse", "/youtubei/v1/next",
                        "/youtubei/v1/search", "/youtubei/v1/visitor_id", "/youtubei/v1/reel/reel_item_watch",
                        "/youtubei/v1/get_transcript", "/youtubei/v1/log_event",
                        "/api/stats/playback", "/api/stats/watchtime", "/videoplayback",
                    ) } ?: "other"
                    val client = request.header("X-YouTube-Client-Name")
                        ?.takeIf { it.length in 1..8 && it.all(Char::isDigit) } ?: "unknown"
                    when {
                        host == "googlevideo.com" || host.endsWith(".googlevideo.com") -> WireGuardTiming("media", endpoint, client)
                        host == "youtube.com" || host.endsWith(".youtube.com") ||
                            host == "youtubei.googleapis.com" -> WireGuardTiming("api", endpoint, client)
                        else -> EventListener.NONE
                    }
                }
                proxyAuthenticator(okhttp3.Authenticator { _, response ->
                    val secret = startupProxyAuthorization ?: return@Authenticator null
                    if (response.request.header("Proxy-Authorization") == secret) {
                        null
                    } else {
                        response.request.newBuilder()
                            .header("Proxy-Authorization", secret)
                            .build()
                    }
                })
            }
        }
        .connectTimeout(20, TimeUnit.SECONDS)
        .readTimeout(30, TimeUnit.SECONDS)
        .retryOnConnectionFailure(true)
        .dispatcher(Dispatcher().apply { maxRequestsPerHost = 16 })
        .connectionPool(ConnectionPool(16, 5, TimeUnit.MINUTES))
        .addInterceptor(visionHealthInterceptor)
        .addInterceptor(webDavInterceptor)
        .apply { if (USAGE_LOGGING_ENABLED) addNetworkInterceptor(usageInterceptor) }
        .build()
}
