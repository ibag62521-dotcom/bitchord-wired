from pathlib import Path
d=Path('app/src/main/java/com/music/bitchord')
s=Path('shared/src/jvmSharedMain/kotlin/com/music/bitchord/data')
def edit(p,x,y):
 t=p.read_text()
 assert t.count(x)==1,(p,x,t.count(x))
 p.write_text(t.replace(x,y))
p=d/'data/settings/AppSettings.kt'
edit(p,'fun setProxyConfig(config: ProxyConfig) {','fun setProxyConfig(config: ProxyConfig, selective: Boolean = false) {')
edit(p,'.putBoolean(KEY_PROXY_ENABLED, normalized.enabled)','.putBoolean("link_retry", selective && normalized.enabled)\n            .putBoolean(KEY_PROXY_ENABLED, normalized.enabled)')
for key,flag in [('normalized','selective'),('proxyConfig','prefs.getBoolean("link_retry", false)')]:
 a='com.music.bitchord.proxy.AppWireGuard.endpoint'
 edit(p,f'ProxyRouter.setGlobal({a} ?: {key})',f'ProxyRouter.setGlobal({a} ?: {key}, {a} == null && {flag})')
edit(p,'if (previous != normalized) Http.evictConnections()', 'Http.evictConnections()')
p=d/'ui/components/ProxyEditorAlert.kt'
router='com.music.bitchord.data.proxy.ProxyRouter'
edit(p,'val saved = AppSettings.proxyConfig',f'val saved = AppSettings.proxyConfig\n    var selective by remember {{ mutableStateOf({router}.selective) }}')
edit(p,'AppSettings.setProxyConfig(target)','AppSettings.setProxyConfig(target, selected == 1 && selective)')
edit(p,'} else if (selected == 1) {','''} else if (selected == 1) {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text(label("지역 제한 시 재생만 재시도", "Retry regional playback failures"), modifier = Modifier.weight(1f))
                            androidx.compose.material3.Switch(checked = selective, onCheckedChange = { selective = it }, enabled = !busy)
                        }
                        if (selective) Text(label("평소에는 직접 연결합니다. 지역 제한이 감지되면 등록한 서버로 재시도하고 최대 6시간 동안 미디어를 중계합니다. 신뢰하는 서버만 사용하세요.", "Direct first. On a regional error, retry via your trusted proxy and route media for up to 6 hours."))''')
edit(p,'1 -> saved.host + ":" + saved.port', '1 -> saved.host + ":" + saved.port + if ('+router+'.selective) " · Auto" else ""')
p=d/'proxy/LoginRoute.kt'
edit(p,'AppWireGuard.endpoint ?: AppSettings.proxyConfig.normalized()', 'AppWireGuard.endpoint ?: AppSettings.proxyConfig.normalized().let { if ('+router+'.selective) it.copy(enabled=false) else it }')
p=s/'proxy/ProxyRouter.kt'
edit(p,'fun setGlobal(config: ProxyConfig): Boolean {','''@Volatile var selective = false
        private set
    @Volatile private var mediaUntil = Long.MIN_VALUE
    fun setGlobal(config: ProxyConfig, auto: Boolean = false): Boolean {''')
edit(p,'if (global == normalized) return false','''if (global == normalized && selective == (auto && normalized.enabled)) return false
        selective = auto && normalized.enabled
        mediaUntil = Long.MIN_VALUE''')
edit(p,'?: return global.proxyOrThrow()', '?: return if (selective) Proxy.NO_PROXY else global.proxyOrThrow()')
edit(p,'ProxyMode.INHERIT -> global.proxyOrThrow()', 'ProxyMode.INHERIT -> if (selective) Proxy.NO_PROXY else global.proxyOrThrow()')
edit(p,'    val failClosedInterceptor: Interceptor',r'''    internal fun region(code: Int, body: String): Boolean {
        if (code == 451) return true
        if (!body.contains("UNPLAYABLE") || code !in listOf(200,403) || body.contains("LOGIN_REQUIRED") || body.contains("AGE_CHECK_REQUIRED")) return false
        return listOf("not available in your country", "not available in your region",
            "unavailable in your country", "해당 국가에서", "거주 국가에서", "이 지역에서는", "현재 국가에서")
            .any { body.contains(it, ignoreCase = true) }
    }

    val recovery: Interceptor = Interceptor { chain ->
        val req = chain.request()
        val host = req.url.host
        val config = global
        if (!selective || !config.enabled || !req.url.isHttps || scopedSource.get() != null ||
            synchronized(lock) { byHost.containsKey(host) }) return@Interceptor chain.proceed(req)
        val player = host in setOf("youtube.com","www.youtube.com","music.youtube.com","youtubei.googleapis.com","youtube.googleapis.com") &&
            req.url.encodedPath.trimEnd('/') == "/youtubei/v1/player" && req.method == "POST" &&
            req.body?.isOneShot() != true && req.body?.isDuplex() != true
        val media = host.endsWith(".googlevideo.com") && req.url.encodedPath == "/videoplayback" &&
            req.method in setOf("GET", "HEAD")
        if (!player && !media) return@Interceptor chain.proceed(req)
        val direct = if (media && System.nanoTime() < mediaUntil) null else chain.proceed(req)
        if (direct != null) {
            val sample = if (player && direct.code in listOf(200,403))
                try { direct.peekBody(262144L).string() } catch (_: java.io.IOException) { "" } else ""
            if (!region(direct.code, sample) || chain.call().isCanceled() || !selective || config != global)
                return@Interceptor direct
            direct.close()
        }
        val retry = com.music.bitchord.data.Http.transportClient.newBuilder()
            .proxy(config.proxyOrThrow()).followRedirects(false)
            .callTimeout(if (player) 15L else 0L, java.util.concurrent.TimeUnit.SECONDS)
            .apply { interceptors().removeAll { isRecovery(it) } }
            .build().newCall(req).execute()
        if (player && retry.isSuccessful && selective && config == global &&
            runCatching { retry.peekBody(262144L).string().contains("\"streamingData\"") }.getOrDefault(false)) {
            mediaUntil = System.nanoTime() + java.util.concurrent.TimeUnit.HOURS.toNanos(6)
        }
        retry
    }

    private fun isRecovery(item: Interceptor) = item === recovery || item === failClosedInterceptor

    val failClosedInterceptor: Interceptor''')
edit(s/'Http.kt','.addInterceptor(ProxyRouter.failClosedInterceptor)', '.addInterceptor(ProxyRouter.failClosedInterceptor)\n        .addInterceptor(ProxyRouter.recovery)')
# Launch a second extractor for ordinary playback, outside the download and upload paths.
p=s/'innertube/StreamResolver.kt'
edit(p,'import kotlinx.coroutines.runInterruptible','import kotlinx.coroutines.runInterruptible\nimport kotlinx.coroutines.ensureActive')
edit(p,'            extractor.fetchPage()\n            val candidates = extractor.audioStreams','            extractor.fetchPage()\n            kotlinx.coroutines.currentCoroutineContext().ensureActive()\n            val candidates = extractor.audioStreams')
t=p.read_text()
i=t.index('            timed("$videoId InnerTubeX") { innerTubeXStreamAllowingUploads(videoId) }')
j=t.index('        } catch (e: CancellationException)',i)
original=t[i:t.index('                ?: run {',i)]
p.write_text(t[:i]+'            linkResolve(videoId)\n'+t[j:])
edit(p,'    private suspend fun resolveUncached(videoId: String): Stream {','''
    private val linkTiming = LinkTiming()

    private suspend fun linkPrimary(videoId: String): Stream? =
'''+original+'''
    private suspend fun linkResolve(videoId: String): Stream {
        val started = MonotonicClock.nowMs()
        val timing = linkTiming
        val generation = InnerTubeXResolver.sessionGeneration.value
        if (UploadedTracks.contains(videoId)) {
            return linkPrimary(videoId) ?: newPipeStream(videoId, ::pickForQuality)
        }
        val lag = timing.lag(started)
        val premium = premiumAudio()
        val ceiling = maxKbps()
        val primary = resolverScope.async(TrackLog.about(videoId)) {
            try { linkPrimary(videoId) }
            catch (e: CancellationException) { throw e }
            catch (e: Exception) {
                TrackLog.w(TAG, "Link primary failed: " + e.javaClass.simpleName)
                null
            } catch (_: LinkageError) { null }
        }
        val pipe = resolverScope.async(TrackLog.about(videoId), start = CoroutineStart.LAZY) {
            timed("$videoId newPipeStream") { newPipeStream(videoId, ::pickForQuality) }
        }
        try {
            val winner = linkRace(primary, pipe, lag,
                { stream -> if (premium && stream.kbps < ceiling) 400L else 0L },
                { a, b -> a.kbps > b.kbps && a.kbps <= ceiling })
            val now = MonotonicClock.nowMs()
            if (generation == InnerTubeXResolver.sessionGeneration.value)
                timing.record(winner.second, now - started, now)
            val source = if (winner.second) "NewPipe" else "InnerTubeX"
            TrackLog.d(TAG, "TIMING Link $videoId winner=$source delay=$lag elapsed=" + (now - started))
            return winner.first
        } finally {
            primary.cancel()
            pipe.cancel()
        }
    }

    private suspend fun resolveUncached(videoId: String): Stream {''')
edit(p,'        InnerTubeXResolver.onSessionChanged()', '        linkTiming.reset()\n        InnerTubeXResolver.onSessionChanged()')
edit(p,'        val skip = mutableSetOf<String>()','''        val skip = mutableSetOf<String>()
        if (!uploaded && linkTiming.paused(MonotonicClock.nowMs())) skip += VISIONOS''')
edit(p,'            TrackLog.w(TAG, "InnerTubeX failed for $videoId:', '''            if (client == VISIONOS) linkTiming.vision(false, MonotonicClock.nowMs())
            TrackLog.w(TAG, "InnerTubeX failed for $videoId:''')
edit(p,'        } ?: return null\n        // Interruptible,', '''        } ?: run {
            if (client == VISIONOS) linkTiming.vision(false, MonotonicClock.nowMs())
            return null
        }
        // Interruptible,''')
edit(p,'        InnerTubeXResolver.onProbed(found.profileId, playable = verdict == Probe.OK)','''        if (isVisionOs(found.profileId)) linkTiming.vision(verdict == Probe.OK, MonotonicClock.nowMs())
        InnerTubeXResolver.onProbed(found.profileId, playable = verdict == Probe.OK)''')
edit(p,'            val visionOs = skip.none(::isVisionOs)','''            if (linkTiming.paused(MonotonicClock.nowMs())) return primary.await()
            val visionOs = skip.none(::isVisionOs)''')
# Keep a targeted request targeted. The outer race already supplies a fallback.
p=s/'innertube/InnerTubeXResolver.kt'
edit(p,'import kotlinx.coroutines.launch','''import kotlinx.coroutines.launch
import kotlinx.coroutines.async
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.Deferred''')
edit(p,'    private val tokenProvider = object : TokenProvider {','''    private class MintKey(val generation: Int, val video: String, val visitor: String, val cookie: String?) {
        override fun equals(other: Any?) = other is MintKey && generation == other.generation &&
            video == other.video && visitor == other.visitor && cookie == other.cookie
        override fun hashCode() = 31 * generation + video.hashCode()
    }
    private val minting = ConcurrentHashMap<MintKey, Deferred<PoTokenResult?>>()
    private val tokenProvider = object : TokenProvider {''')
edit(p,'''override suspend fun getPoToken(videoId: String, visitorData: String, cookie: String?): PoTokenResult? =
            poTokens?.getPoToken(videoId, visitorData, cookie)''','''override suspend fun getPoToken(videoId: String, visitorData: String, cookie: String?): PoTokenResult? {
            val provider = poTokens ?: return null
            val key = MintKey(sessionGeneration.value, videoId, visitorData, cookie)
            val task = scope.async(start = CoroutineStart.LAZY) {
                provider.getPoToken(videoId, visitorData, cookie)
            }
            val active = minting.putIfAbsent(key, task)
            if (active != null) {
                task.cancel()
                return active.await()
            }
            task.invokeOnCompletion { minting.remove(key, task) }
            task.start()
            return task.await()
        }''')
(s/'innertube/LinkTiming.kt').write_text('''package com.music.bitchord.data.innertube

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Deferred
import kotlinx.coroutines.selects.select
import kotlinx.coroutines.withTimeoutOrNull

// Bounded, process-local history. A long-idle network gets a fresh trial.
internal class LinkTiming {
    private var score = 0
    private var last = Long.MIN_VALUE
    private var misses = 0
    private var until = Long.MIN_VALUE
    @Synchronized fun reset() {
        score = 0
        last = Long.MIN_VALUE
        misses = 0
        until = Long.MIN_VALUE
    }
    @Synchronized fun lag(now: Long): Long {
        if (last == Long.MIN_VALUE || now - last >= 120000L) score = 0
        return when {
            score >= 2 -> 0L
            score <= -2 -> 950L
            else -> 220L
        }
    }
    @Synchronized fun record(pipe: Boolean, elapsed: Long, now: Long) {
        val delta = if (pipe) 2 else if (elapsed < 1000L) -2 else -1
        score = (score + delta).coerceIn(-3, 3)
        last = now
    }
    @Synchronized fun vision(ok: Boolean, now: Long) {
        if (ok) { misses = 0; until = Long.MIN_VALUE }
        else if (++misses >= 2) { until = now + 60000L; misses = 0 }
    }
    @Synchronized fun paused(now: Long) = now < until
}

// Caller owns both tasks and cancels the loser without waiting on blocking extractor I/O.
internal suspend fun <T : Any> linkRace(
    primary: Deferred<T?>, fallback: Deferred<T>, lag: Long,
    grace: (T) -> Long, prefer: (T, T) -> Boolean,
): Pair<T, Boolean> {
    if (lag > 0 && withTimeoutOrNull(lag) { primary.join() } != null) {
        primary.await()?.let { return it to false }
        return fallback.await() to true
    }
    fallback.start()
    val first = select<Boolean> {
        primary.onJoin { true }
        fallback.onJoin { false }
    }
    if (first) {
        primary.await()?.let { return it to false }
        return fallback.await() to true
    }
    val candidate = try { fallback.await() }
    catch (e: CancellationException) { throw e }
    catch (e: Exception) { return (primary.await() ?: throw e) to false }
    val wait = grace(candidate)
    if (primary.isCompleted || (wait > 0 && withTimeoutOrNull(wait) { primary.join() } != null)) {
        val other = primary.await()
        if (other != null && prefer(other, candidate)) return other to false
    }
    return candidate to true
}
''')

test=Path('shared/src/jvmTest/kotlin/com/music/bitchord/data/innertube/LinkTimingProxyRouterTest.kt')
test.parent.mkdir(parents=True,exist_ok=True)
test.write_text('''package com.music.bitchord.data.innertube

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertFalse
import kotlin.test.assertTrue
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.runBlocking

class LinkTimingProxyRouterTest {
    @Test fun timingAndExpiry() {
        val t = LinkTiming()
        assertEquals(220L,t.lag(0))
        t.record(true,1800,1800)
        assertEquals(0L,t.lag(1801))
        assertEquals(220L,t.lag(121800))
        t.record(false,300,122100)
        assertEquals(950L,t.lag(122101))
        t.reset()
        assertEquals(220L,t.lag(122102))
    }
    @Test fun cooldown() {
        val t = LinkTiming()
        t.vision(false,0)
        assertFalse(t.paused(1))
        t.vision(false,2)
        assertTrue(t.paused(500))
        assertFalse(t.paused(60002))
    }
    @Test fun noWaitForStalledPrimary() = runBlocking {
        val p = CompletableDeferred<Int?>()
        val f = CompletableDeferred(160)
        assertEquals(160 to true, linkRace(p,f,0,{0L},{a,b -> a>b}))
        p.cancel()
    }
    @Test fun missingPrimary() = runBlocking {
        val p = CompletableDeferred<Int?>()
        p.complete(null)
        assertEquals(160 to true,linkRace(p,CompletableDeferred(160),220,{0L},{a,b -> a>b}))
    }
    @Test fun qualityWindow() = runBlocking {
        val p = CompletableDeferred<Int?>()
        assertEquals(256 to false,linkRace(p,CompletableDeferred(160),0,{p.complete(256);400L},{a,b -> a>b}))
    }
    @Test fun failedFallback() = runBlocking {
        val p = CompletableDeferred<Int?>()
        val f = CompletableDeferred<Int>()
        f.completeExceptionally(IllegalStateException())
        kotlinx.coroutines.launch { p.complete(128) }
        assertEquals(128 to false,linkRace(p,f,0,{0L},{a,b -> a>b}))
    }
}
'''.replace('import kotlinx.coroutines.runBlocking','import kotlinx.coroutines.runBlocking\nimport kotlinx.coroutines.launch').replace('kotlinx.coroutines.launch {','launch {'))


# 1.11.1.103: verify progressive audio before a race winner can pin the cache.
p=s/'innertube/StreamResolver.kt'
edit(p,'import kotlinx.coroutines.ensureActive','''import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.coroutineScope''')
edit(p,'        recent[videoId]\n            ?.takeIf { MonotonicClock.nowMs() - it.at < URL_TTL_MS }','''        recent[videoId]
            ?.takeIf { MonotonicClock.nowMs() - it.at < URL_TTL_MS && !linkRejected(it.url) }''')
edit(p,'        linkTiming.reset()', '''        recent.clear()
        linkBlocks.clear()
        linkTiming.reset()''')
edit(p,'        recent.remove(videoId)','''        recent[videoId]?.takeIf { it.url == url }?.let { recent.remove(videoId, it) }''')
edit(p,'        val videoId = InnerTubeXResolver.onRefused(url)','''        if (responseCode == 403 && linkBlocks.reject(url, MonotonicClock.nowMs())) {
            if (url.toHttpUrlOrNull()?.queryParameter("c") == "VISIONOS")
                linkTiming.vision(false, MonotonicClock.nowMs())
        }
        val videoId = InnerTubeXResolver.onRefused(url)''')
edit(p,'    private fun probe(url: String): Probe {','''    private val linkBlocks = LinkRefusals()
    fun linkRejected(url: String) = linkBlocks.blocked(url, MonotonicClock.nowMs())

    // A cache entry is a single encoded file. A new signature alone is harmless.
    fun linkCompatible(old: String, fresh: String) = LinkRefusals.compatible(old, fresh)

    private suspend fun linkCheck(url: String): Probe = coroutineScope {
        if (linkRejected(url)) return@coroutineScope Probe.REFUSED
        val length = url.toHttpUrlOrNull()?.queryParameter("clen")?.toLongOrNull()
        val head = if (length != null && length > AUTH_BOUNDARY_BYTES + PROBE_READ_BYTES)
            async(Dispatchers.IO) { runInterruptible { probe(url, 0L) } } else null
        val boundary = runInterruptible(Dispatchers.IO) { probe(url) }
        val initial = head?.await() ?: Probe.OK
        when {
            boundary == Probe.REFUSED || initial == Probe.REFUSED -> Probe.REFUSED
            boundary != Probe.OK || initial != Probe.OK -> Probe.UNREACHABLE
            else -> Probe.OK
        }
    }

    private suspend fun linkPipe(videoId: String): Stream {
        val first = newPipeStream(videoId, ::pickForQuality)
        if (isLiveUrl(first.url)) return first
        if (linkCheck(first.url) == Probe.OK) return first
        TrackLog.w(TAG, "Link NewPipe validation failed; checking one alternate", about = videoId)
        val alternate = extractStream(videoId) { options ->
            pickForQuality(options.filter { it.second.content != first.url &&
                !linkRejected(it.second.content.orEmpty()) })
        }
        if (linkCheck(alternate.url) == Probe.OK) return alternate
        throw IOException("No validated NewPipe audio range")
    }

    // One outstanding look-ahead per URL. Only a real refusal triggers a refresh.
    private val linkPending = ConcurrentHashMap.newKeySet<String>()
    fun linkAhead(id: String, url: String, start: Long) {
        if (linkRejected(url) || !linkPending.add(url)) return
        val generation = InnerTubeXResolver.sessionGeneration.value
        resolverScope.launch(TrackLog.about(id)) {
            try {
                probe(url, start)
                if (linkRejected(url) && generation == InnerTubeXResolver.sessionGeneration.value) {
                    TrackLog.w(TAG, "Link ahead refused at $start; preparing fresh audio", about = id)
                    withTimeoutOrNull(8000L) { resolve(id) }
                }
            } catch (e: CancellationException) { throw e }
            catch (_: Exception) { TrackLog.w(TAG, "Link ahead refresh unavailable", about = id) }
            finally { linkPending.remove(url) }
        }
    }

    private fun probe(url: String, offset: Long? = null): Probe {''')
edit(p,'        val start = if (length != null && length > AUTH_BOUNDARY_BYTES','        val start = offset ?: if (length != null && length > AUTH_BOUNDARY_BYTES')
edit(p,'                val contentType = response.header("Content-Type")','''                if (response.code == 403) onPlaybackRefused(url, 403)
                val contentType = response.header("Content-Type")''')
edit(p,'                    response.code in REFUSAL_CODES -> Probe.REFUSED','''                    response.code in REFUSAL_CODES -> Probe.REFUSED
                    response.code == 206 && response.header("Content-Range")?.startsWith("bytes $start-") == false -> Probe.REFUSED''')
edit(p,'response.body?.source()?.request(PROBE_READ_BYTES)', 'response.body?.source()?.request(minOf(PROBE_READ_BYTES, length?.minus(start)?.coerceAtLeast(1L) ?: PROBE_READ_BYTES))')
edit(p,'runInterruptible(Dispatchers.IO) { probe(found.url) }','linkCheck(found.url)')
edit(p,'upload probe") { probe(found.url) }','upload probe") { linkCheck(found.url) }')
edit(p,'if (playRefusedUpload && uploaded && verdict == Probe.REFUSED)', 'if (playRefusedUpload && uploaded && verdict == Probe.REFUSED && !linkRejected(found.url))')
edit(p,'return linkPrimary(videoId) ?: newPipeStream(videoId, ::pickForQuality)','return linkPrimary(videoId) ?: linkPipe(videoId)')
edit(p,'timed("$videoId newPipeStream") { newPipeStream(videoId, ::pickForQuality) }','timed("$videoId newPipeStream") { linkPipe(videoId) }')
edit(p,'            return winner.first','''            if (linkRejected(winner.first.url)) throw IOException("Audio URL retired")
            return winner.first''')
(s/'innertube/LinkRefusals.kt').write_text('''package com.music.bitchord.data.innertube

import okhttp3.HttpUrl.Companion.toHttpUrlOrNull

internal class LinkRefusals {
    private val entries = LinkedHashMap<String, Long>()
    @Synchronized fun clear() = entries.clear()
    @Synchronized fun blocked(url: String, now: Long) = (entries[url] ?: Long.MIN_VALUE) > now
    @Synchronized fun reject(url: String, now: Long): Boolean {
        if (blocked(url, now)) return false
        entries[url] = now + 1200000L
        while (entries.size > 256) entries.remove(entries.keys.first())
        return true
    }
    companion object {
        fun compatible(old: String, fresh: String): Boolean {
            val a = old.toHttpUrlOrNull() ?: return false
            val b = fresh.toHttpUrlOrNull() ?: return false
            if (a == b || listOf(a,b).any { !it.isHttps || !it.host.endsWith(".googlevideo.com") ||
                it.encodedPath != "/videoplayback" || it.queryParameter("mime")?.startsWith("audio/") != true }) return false
            return listOf("itag","mime","clen","lmt").all {
                !a.queryParameter(it).isNullOrBlank() && a.queryParameter(it) == b.queryParameter(it)
            } && a.queryParameter("clen")?.toLongOrNull()?.let { it > 0L } == true
        }
    }
}
''')

p=d/'playback/PlaybackService.kt'
edit(p,'''                AudioCache.recordServed(dataSpec, resolvedUrl)
            }
        }''','''                AudioCache.recordServed(dataSpec, resolvedUrl)
            }.let { result ->
                val id = dataSpec.uri.getQueryParameter("v").takeIf { dataSpec.uri.scheme == "bitchord" && dataSpec.uri.host == "watch" }
                if (id.isNullOrBlank() || result.customData != null ||
                    result.uri.host?.endsWith(".googlevideo.com") != true ||
                    result.uri.getQueryParameter("mime")?.startsWith("audio/") != true ||
                    StreamChoice.isSubstitute(id) || QualityUpgrade.cacheTag(dataSpec.uri) != null) result
                else result.buildUpon().setCustomData(ChunkedDataSource.LinkAudio(id, !reopenManifests)).build()
            }
        }'''.replace('val id = dataSpec.uri.getQueryParameter("v").takeIf { dataSpec.uri.scheme == "bitchord" && dataSpec.uri.host == "watch" }','val id = if (dataSpec.uri.scheme == "bitchord" && dataSpec.uri.host == "watch") dataSpec.uri.getQueryParameter("v") else null'))
p=d/'playback/ChunkedDataSource.kt'
edit(p,'    private var baseSpec: DataSpec? = null','''    data class LinkAudio(val id: String, val prefetch: Boolean)
    private var recovered = false
    private var baseSpec: DataSpec? = null''')
edit(p,'        baseSpec = dataSpec','''        recovered = false
        baseSpec = dataSpec''')
edit(p,'    private fun openChunk() {','''    private fun openChunk() {
        val old = requireNotNull(baseSpec)
        val audio = old.customData as? LinkAudio
        val url = old.uri.toString()
        if (audio == null) {
            openRange()
            return
        }
        if (!StreamResolver.linkRejected(url)) {
            try {
                openRange()
                checkAhead(audio)
                return
            } catch (e: HttpDataSource.InvalidResponseCodeException) {
                if (e.responseCode != 403) throw e
            }
        }
        if (recovered) throw java.io.IOException("Audio range recovery limit")
        recovered = true
        val fresh = try {
            kotlinx.coroutines.runBlocking(TrackLog.about(audio.id)) {
                kotlinx.coroutines.withTimeoutOrNull(if (audio.prefetch) 4000L else 8500L) {
                    StreamResolver.resolve(audio.id)
                }
            }
        } catch (e: InterruptedException) {
            throw InterruptedIOException("Audio refresh interrupted")
        } catch (e: Exception) {
            throw java.io.IOException("Audio refresh unavailable", e)
        } ?: throw java.io.IOException("Audio refresh timeout")
        if (StreamResolver.linkRejected(fresh) || !StreamResolver.linkCompatible(url, fresh)) {
            TrackLog.w(TAG, "Link cannot splice changed rendition at $position", about = audio.id)
            throw java.io.IOException("Audio rendition changed; reprepare required")
        }
        baseSpec = old.buildUpon().setUri(Uri.parse(fresh))
            .setHttpRequestHeaders(StreamResolver.mediaHeadersFor(fresh)).build()
        rangeBytes = minOf(chunkBytes, PlayerClient.rangeBytesFor(fresh))
        openRange()
        TrackLog.d(TAG, "Link resumed compatible range at $position prefetch=" + audio.prefetch, about = audio.id)
        checkAhead(audio)
    }

    private fun checkAhead(audio: LinkAudio) {
        if (audio.prefetch || chunkRemaining <= 0L || bytesRemaining <= chunkRemaining) return
        val next = position + chunkRemaining
        if (next >= 1048576L) StreamResolver.linkAhead(audio.id, requireNotNull(baseSpec).uri.toString(), next)
    }

    private fun openRange() {''')
edit(p,'                TrackLog.w(\\n                    TAG,\\n                    "range $position'.replace('\\n','\n'),'''                val audio = spec.customData as? LinkAudio
                val kind = when {
                    audio?.prefetch == true -> "read-ahead"
                    audio != null -> "playback"
                    spec.uri.isHierarchical && spec.uri.getQueryParameter("mime")?.startsWith("video/") == true -> "video"
                    else -> "media"
                }
                TrackLog.w(
                    TAG,
                    "$kind range $position''')
edit(p,'                )\n                // This is the only place', '                    about = audio?.id,\n                )\n                // This is the only place')
edit(p,'                report(spec, e)\n            }\n            throw e','                report(spec, e)\n            }\n            runCatching { upstream.close() }\n            throw e')
p=d/'playback/AudioCache.kt'
edit(p,'    private suspend fun fetchWhole(videoId: String) {','''    private val linkHold = java.util.concurrent.ConcurrentHashMap<String, Long>()
    private suspend fun fetchWhole(videoId: String) {''')
edit(p,'            if (cacheWholeOnce(videoId)) return','''            if (SystemClock.elapsedRealtime() < (linkHold[videoId] ?: Long.MIN_VALUE)) return
            if (cacheWholeOnce(videoId)) return
            if (SystemClock.elapsedRealtime() < (linkHold[videoId] ?: Long.MIN_VALUE)) return''')
edit(p,'            TrackLog.d(TAG, "read-ahead stopped for $cacheKey:', '''            if (about != null && (it.message?.startsWith("Audio ") == true ||
                    (it as? androidx.media3.datasource.HttpDataSource.InvalidResponseCodeException)?.responseCode == 403)) {
                if (linkHold.size >= 128) linkHold.clear()
                linkHold[about] = SystemClock.elapsedRealtime() + 60000L
            }
            TrackLog.d(TAG, "read-ahead stopped for $cacheKey:''')

test=Path('shared/src/jvmTest/kotlin/com/music/bitchord/data/innertube/RangeProxyRouterTest.kt')
test.write_text('''package com.music.bitchord.data.innertube

import kotlin.test.Test
import kotlin.test.assertFalse
import kotlin.test.assertTrue

class RangeProxyRouterTest {
    private val original = "https://one.googlevideo.com/videoplayback?itag=251&mime=audio%2Fwebm&clen=2385861&lmt=123&sig=a"
    private val fresh = original.replace("one.", "two.").replace("sig=a","sig=b")
    @Test fun sameFileNewAddress() {
        assertTrue(LinkRefusals.compatible(original, fresh))
        assertFalse(LinkRefusals.compatible(original, original))
    }
    @Test fun changedEncodingOrLength() {
        for (key in listOf("251","2385861","123","webm"))
            assertFalse(LinkRefusals.compatible(original, fresh.replace(key,"99")))
    }
    @Test fun missingIdentity() {
        assertFalse(LinkRefusals.compatible(original.replace("lmt=","x="),fresh.replace("lmt=","x=")))
        assertFalse(LinkRefusals.compatible(original,fresh.replace("https:","http:")))
        assertFalse(LinkRefusals.compatible(original,fresh.replace(".googlevideo.com","googlevideo.com")))
    }
    @Test fun retirementIsExactAndExpires() {
        val blocked = LinkRefusals()
        assertTrue(blocked.reject(original, 10))
        assertFalse(blocked.reject(original, 11))
        assertTrue(blocked.blocked(original, 1200009))
        assertFalse(blocked.blocked(fresh, 11))
        assertFalse(blocked.blocked(original, 1200010))
    }
    @Test fun boundAndReset() {
        val blocked = LinkRefusals()
        repeat(257) { blocked.reject(it.toString(), 0) }
        assertFalse(blocked.blocked("0",1))
        assertTrue(blocked.blocked("256",1))
        blocked.clear()
        assertFalse(blocked.blocked("256",1))
    }
}
''')

# Link .104: bounded retries, login priority, network-aware prefetch.
(s/'innertube/LinkPolicy.kt').write_text('''package com.music.bitchord.data.innertube

import java.io.IOException
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.delay

class LinkVerification : IOException("YouTube verification required")
class LinkSessionReset : IOException("Playback session changed")

internal class LinkPolicy {
    private var until = Long.MIN_VALUE
    private var lastNotice: Long? = null
    private var slowSamples = 0
    private val checked = LinkedHashMap<String, Long>()
    @Synchronized fun challenge(now: Long) {
        if (!held(now)) until = now + 300000L
    }
    @Synchronized fun held(now: Long) = now < until
    @Synchronized fun notice(now: Long): Boolean {
        if (lastNotice?.let { now - it < 30000L } == true) return false
        lastNotice = now
        return true
    }
    @Synchronized fun reset(session: Boolean) {
        checked.clear()
        slowSamples = 0
        if (session) {
            until = Long.MIN_VALUE
            lastNotice = null
        }
    }
    @Synchronized fun observed(url: String, now: Long, elapsed: Long) {
        checked[url] = now
        while (checked.size > 32) checked.remove(checked.keys.first())
        slowSamples = (slowSamples + if (elapsed >= 1200) 1 else -1).coerceIn(0,3)
    }
    @Synchronized fun fresh(url: String, now: Long) = checked[url]?.let { now - it in 0L..30000L } == true
    @Synchronized fun slow() = slowSamples >= 2
    fun lag(base: Long, signed: Boolean, premium: Boolean) =
        if (signed) (if (premium) 2200L else 1500L) + base / 2 else maxOf(base, 450L)
    fun targetBytes(metered: Boolean, slow: Boolean, full: Int): Int =
        if (metered && !slow) minOf(full, 4 * 1024 * 1024) else full
}

internal suspend fun <T> linkSessionRead(generation: () -> Int, read: suspend () -> T): T {
    repeat(2) { attempt ->
        val before = generation()
        try {
            val value = read()
            if (before == generation()) return value
        } catch (e: CancellationException) {
            currentCoroutineContext().ensureActive()
            if (before == generation() && e.message?.contains("session changed", true) != true) throw e
        } catch (e: Exception) {
            if (before == generation()) throw e
        }
        if (attempt == 0) delay(250L)
    }
    throw LinkSessionReset()
}
''')
p=s/'innertube/StreamResolver.kt'
edit(p,'    private val linkTiming = LinkTiming()', '''    private val linkTiming = LinkTiming()
    private val linkPolicy = LinkPolicy()
    fun linkHold() = linkPolicy.held(MonotonicClock.nowMs())
    fun linkNotice() = linkPolicy.notice(MonotonicClock.nowMs())
    fun linkSlow() = linkPolicy.slow()
    fun linkBuffer(metered: Boolean, slow: Boolean, full: Int) = linkPolicy.targetBytes(metered,slow,full)
    fun linkNetworkChanged() {
        linkPolicy.reset(false)
        linkTiming.reset()
        recent.clear()
        Http.evictConnections()
    }
    private fun requireAnonymousAvailable() {
        if (linkHold()) throw LinkVerification()
    }
    private fun checkChallenge(e: Exception) {
        val challenge = generateSequence<Throwable>(e) { it.cause }.take(8).any {
            it is LinkVerification || it is ReCaptchaException ||
            it is org.schabi.newpipe.extractor.exceptions.SignInConfirmNotBotException ||
            it.message?.contains("confirm that you're not a bot", true) == true
        }
        if (challenge) {
            if (!linkHold()) TrackLog.w(TAG,"Link anonymous requests paused for verification")
            linkPolicy.challenge(MonotonicClock.nowMs())
            throw LinkVerification()
        }
    }''')
edit(p,'        val stream = coalescedResolve(videoId)', '''        val stream = linkSessionRead({ InnerTubeXResolver.sessionGeneration.value }) {
            coalescedResolve(videoId)
        }''')
edit(p,'        InnerTubeXResolver.onSessionChanged()', '''        InnerTubeXResolver.onSessionChanged()
        linkPolicy.reset(true)
        inFlight.entries.toList().forEach { (id, work) ->
            if (inFlight.remove(id, work)) work.cancel(CancellationException("InnerTube session changed"))
        }''')
edit(p,'        val lag = timing.lag(started)\\n        val premium = premiumAudio()'.replace('\\n','\n'),'''        val premium = premiumAudio()
        val logged = !Innertube.cookie.isNullOrBlank()
        val lag = linkPolicy.lag(timing.lag(started), logged, premium)
        if (linkHold()) {
            if (!logged) throw LinkVerification()
            return linkPrimary(videoId) ?: throw LinkVerification()
        }''')

edit(p,'        fun visionOsDue() = !uploaded &&', '        fun visionOsDue() = !linkHold() && !uploaded &&')
edit(p,'            if (linkTiming.paused(MonotonicClock.nowMs())) return primary.await()', '''            if (linkHold() || !Innertube.cookie.isNullOrBlank() || linkTiming.paused(MonotonicClock.nowMs())) return primary.await()''')
edit(p,'                if (escalateToUpload && attempt == 0 && !uploaded &&','                if (!linkHold() && escalateToUpload && attempt == 0 && !uploaded &&')
edit(p,'                val found = probed.found','''                val found = probed.found
                if (linkHold() && probed.verdict != Probe.OK) return null''')
edit(p,'                return extractStream(videoId, select)','''                requireAnonymousAvailable()
                return extractStream(videoId, select)''')
edit(p,'                // A verdict about the content, not about this minute.', '''                checkChallenge(e)
                // A verdict about the content, not about this minute.''')
edit(p,'        val first = newPipeStream(videoId, ::pickForQuality)','''        requireAnonymousAvailable()
        val first = newPipeStream(videoId, ::pickForQuality)''')
edit(p,'        val alternate = extractStream(videoId) { options ->','''        requireAnonymousAvailable()
        val alternate = extractStream(videoId) { options ->''')
edit(p,'            val requestStart = MonotonicClock.nowMs()', '''            requireAnonymousAvailable()
            val requestStart = MonotonicClock.nowMs()''')
edit(p,'                throw ReCaptchaException("reCaptcha Challenge requested", request.url())','''                linkPolicy.challenge(MonotonicClock.nowMs())
                throw ReCaptchaException("reCaptcha Challenge requested", request.url())''')
edit(p,'            extractor.fetchPage()\n            kotlinx.coroutines.currentCoroutineContext().ensureActive()', '''            requireAnonymousAvailable()
            try { extractor.fetchPage() } catch (e: CancellationException) { throw e }
            catch (e: Exception) { checkChallenge(e); throw e }
            kotlinx.coroutines.currentCoroutineContext().ensureActive()''')
# Verify the failure-prone boundary once. Media3 opens the head on real demand.
t=p.read_text()
i=t.index('    private suspend fun linkCheck(url: String)')
j=t.index('    private suspend fun linkPipe(',i)
p.write_text(t[:i]+'''    private suspend fun linkCheck(url: String): Probe {
        if (linkRejected(url)) return Probe.REFUSED
        val start = MonotonicClock.nowMs()
        if (linkPolicy.fresh(url, start)) return Probe.OK
        val verdict = runInterruptible(Dispatchers.IO) { probe(url) }
        val now = MonotonicClock.nowMs()
        if (verdict == Probe.OK) linkPolicy.observed(url, now, now - start)
        return verdict
    }

'''+t[j:])
edit(p,'        if (linkRejected(url) || !linkPending.add(url)) return','''        if (linkHold() || linkRejected(url)) return
        if (start == AUTH_BOUNDARY_BYTES && linkPolicy.fresh(url,MonotonicClock.nowMs())) return
        if (start != AUTH_BOUNDARY_BYTES && !linkPolicy.slow()) return
        if (!linkPending.add(url)) return''')
p=s/'innertube/InnerTubeXResolver.kt'
edit(p,'        if (signedInFirst(premiumOpus, uploaded, excludedClients)) {','''        if (StreamResolver.linkHold() && !uploaded) {
            if (Innertube.cookie.isNullOrBlank() || anonymousOnly || excludedClients.any(::isSignedInClient) ||
                MonotonicClock.nowMs() < signedInPausedUntil) return null
            val account = extractor.extract(
                videoId = videoId, hints = hints.copy(playbackClientOverrideId = SIGNED_IN_CLIENT),
                excludedClients = excludedClients, audioQuality = audioQuality,
                clientPlaybackNonce = generateClientPlaybackNonce(),
            ) ?: return null
            return if (account.sabrBootstrap == null) remember(videoId, account) else null
        }
        if (signedInFirst(premiumOpus, uploaded, excludedClients)) {''')

edit(p,'        if (client != null) {','''        if (client != null) {
            if (StreamResolver.linkHold() && !isSignedInClient(client)) return null''')
p=d/'playback/AudioCache.kt'
edit(p,'    fun isOffline(): Boolean {','''    internal fun linkMetered(): Boolean = runCatching {
        appContext.getSystemService(ConnectivityManager::class.java)?.isActiveNetworkMetered ?: true
    }.getOrDefault(true)

    fun isOffline(): Boolean {''')
edit(p,'''                        fetch(next, 0, PRELOAD_BYTES)
                        fetchWhole(next)''','''                        if (!StreamResolver.linkHold() && !isOffline() && !isComplete(next) &&
                            pendingQueue.firstOrNull() == next) {
                            val limited = linkMetered() || StreamResolver.linkSlow()
                            fetch(next, 0, if (limited) PRELOAD_BYTES / 4 else PRELOAD_BYTES)
                            if (!limited && !StreamResolver.linkHold()) fetchWhole(next)
                        }''')
edit(p,'''                        if (id == next && warmed != null) continue''','''                        if (StreamResolver.linkHold() || isOffline()) break
                        if (id != next && (linkMetered() || StreamResolver.linkSlow())) break
                        if (isComplete(id) || (id == next && warmed != null)) continue''')
edit(p,'            if (cacheWholeOnce(videoId)) return','''            if (StreamResolver.linkHold() || linkMetered() || StreamResolver.linkSlow()) return
            if (cacheWholeOnce(videoId)) return''')
edit(p,'            if (pendingQueue.firstOrNull() != videoId) return false','''            if (pendingQueue.firstOrNull() != videoId || StreamResolver.linkHold() ||
                linkMetered() || StreamResolver.linkSlow()) return false''')
p=d/'playback/PlaybackService.kt'
edit(p,'    override fun onCreate() {\n        super.onCreate()', '''    private fun linkRouteStatus(): String = when {
        com.music.bitchord.proxy.AppWireGuard.isBlocked -> "WireGuard blocked"
        com.music.bitchord.proxy.AppWireGuard.isReady -> "WireGuard ready"
        com.music.bitchord.data.proxy.ProxyRouter.selective -> "selective"
        else -> "standard"
    }

    private val linkNetwork = object : android.net.ConnectivityManager.NetworkCallback() {
        private var network: android.net.Network? = null
        private var seen = false
        override fun onAvailable(next: android.net.Network) {
            if (seen && network != next) StreamResolver.linkNetworkChanged()
            network = next
            seen = true
            TrackLog.d("BitChord", "Link network available, route=" + linkRouteStatus())
        }
        override fun onLost(lost: android.net.Network) {
            if (lost == network) {
                network = null
                TrackLog.w("BitChord", "Link network lost, route=" + linkRouteStatus())
            }
        }
    }

    override fun onCreate() {
        super.onCreate()
        if (android.os.Build.VERSION.SDK_INT >= 24) runCatching {
            getSystemService(android.net.ConnectivityManager::class.java)?.registerDefaultNetworkCallback(linkNetwork)
        }''')
edit(p,'    override fun onDestroy() {','''    override fun onDestroy() {
        if (android.os.Build.VERSION.SDK_INT >= 24) runCatching {
            getSystemService(android.net.ConnectivityManager::class.java)?.unregisterNetworkCallback(linkNetwork)
        }''')
edit(p,'        .setTargetBufferBytes(FAR_BUFFER_BYTES)','''        .setTargetBufferBytes(StreamResolver.linkBuffer(AudioCache.linkMetered(), StreamResolver.linkSlow(), FAR_BUFFER_BYTES))''')
edit(p,'/* bufferForPlaybackAfterRebufferMs = */ RESUME_PLAYBACK_MS,','''/* bufferForPlaybackAfterRebufferMs = */ if (StreamResolver.linkSlow()) 3500 else RESUME_PLAYBACK_MS,''')
edit(p,'        val uri = item.localConfiguration?.uri\n        val position = player.currentPosition.coerceAtLeast(0L)\n        if (error.cause is ManifestSourceRequired', '''        val uri = item.localConfiguration?.uri
        val position = player.currentPosition.coerceAtLeast(0L)
        val causes = generateSequence<Throwable>(error) { it.cause }.take(12).toList()
        val verification = causes.any { it is com.music.bitchord.data.innertube.LinkVerification }
        val reset = causes.any { it is com.music.bitchord.data.innertube.LinkSessionReset }
        if (verification || reset) {
            player.pause()
            TrackLog.w("BitChord", "Link paused verification=$verification sessionReset=$reset route=" + linkRouteStatus(), about = mediaId)
            if (StreamResolver.linkNotice()) {
                val message = if (verification)
                    "YouTube 본인 확인이 필요합니다. 공식 앱에서 계정을 확인한 뒤 다시 재생해 주세요."
                else "로그인 세션이 변경됐습니다. 계정을 확인하고 다시 재생해 주세요."
                Toast.makeText(applicationContext, message, Toast.LENGTH_LONG).show()
            }
            return
        }
        if (error.cause is ManifestSourceRequired''')

test=Path('shared/src/jvmTest/kotlin/com/music/bitchord/data/innertube/SessionProxyRouterTest.kt')
test.write_text('''package com.music.bitchord.data.innertube

import kotlin.test.*
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.runBlocking

class SessionProxyRouterTest {
    @Test fun noAnonymousRetry() {
        val p = LinkPolicy()
        p.challenge(1)
        p.challenge(20000)
        assertTrue(p.held(300000))
        assertFalse(p.held(300001))
    }
    @Test fun routeChangeKeepsChallenge() {
        val p = LinkPolicy()
        p.challenge(3)
        p.reset(false)
        assertTrue(p.held(4))
        p.reset(true)
        assertFalse(p.held(5))
    }
    @Test fun promptLimit() {
        val p = LinkPolicy()
        assertTrue(p.notice(1))
        assertFalse(p.notice(5000))
        assertTrue(p.notice(30001))
    }
    @Test fun accountPriority() {
        val p = LinkPolicy()
        assertTrue(p.lag(0,true,false) > p.lag(0,false,false))
        assertTrue(p.lag(0,true,true) > p.lag(0,true,false))
        assertTrue(p.lag(950,true,false) > p.lag(0,true,false))
    }
    @Test fun probeBoundToAddress() {
        val p = LinkPolicy()
        p.observed("a",100,500)
        assertTrue(p.fresh("a",101))
        assertFalse(p.fresh("b",101))
        assertFalse(p.fresh("a",30101))
        p.reset(false)
        assertFalse(p.fresh("a",200))
    }
    @Test fun bufferSizing() {
        val p = LinkPolicy()
        val full = 8388608
        assertEquals(full / 2,p.targetBytes(true,false,full))
        p.observed("a",1201,1201)
        assertFalse(p.slow())
        p.observed("b",2500,1299)
        assertTrue(p.slow())
        assertEquals(full,p.targetBytes(true,p.slow(),full))
        assertEquals(full,p.targetBytes(false,false,full))
    }
    @Test fun retryOnlyChangedSession() = runBlocking {
        var runs = 0
        val answer = linkSessionRead({0}) {
            if (++runs == 1) throw CancellationException("InnerTube session changed")
            42
        }
        assertEquals(42,answer)
        assertEquals(2,runs)
    }
    @Test fun staleResultDropped() = runBlocking {
        var epoch = 0
        val answer = linkSessionRead({epoch}) {
            if (epoch == 0) { epoch++; "stale" } else "fresh"
        }
        assertEquals("fresh",answer)
    }
    @Test fun stopAfterOneRestart() {
        var calls = 0
        assertFailsWith<LinkSessionReset> {
            runBlocking {
                linkSessionRead<Int>({0}) {
                    calls++
                    throw CancellationException("InnerTube session changed")
                }
            }
        }
        assertEquals(2,calls)
    }
    @Test fun skipIsNotSessionChange() {
        var calls = 0
        assertFailsWith<CancellationException> {
            runBlocking {
                linkSessionRead<Int>({0}) {
                    calls++
                    throw CancellationException("user skipped")
                }
            }
        }
        assertEquals(1,calls)
    }
}
''')

# 105: keep NewPipe exclusive, but schedule selected audio first.
(s/'innertube/LinkQueue.kt').write_text('''package com.music.bitchord.data.innertube

import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive

internal class LinkQueue {
    private class Ticket(val id: String, val audio: Boolean) {
        val ready = CompletableDeferred<Unit>()
    }
    private val waiting = mutableListOf<Ticket>()
    private var owner: Ticket? = null
    private var selected: String? = null
    private var promotions = 0

    @Synchronized fun select(id: String?) { selected = id }
    @Synchronized fun current(id: String) = id == selected

    @Synchronized private fun enter(ticket: Ticket): Boolean {
        if (owner == null) {
            owner = ticket
            return true
        }
        waiting.add(ticket)
        return false
    }

    @Synchronized private fun leave(ticket: Ticket): Ticket? {
        if (owner !== ticket) {
            waiting.remove(ticket)
            return null
        }
        val priority = waiting.indexOfFirst { it.audio && it.id == selected }
        val index = if (priority > 0 && promotions < 3) priority else 0
        promotions = if (index > 0) promotions + 1 else 0
        owner = if (waiting.isEmpty()) null else waiting.removeAt(index)
        return owner
    }

    suspend fun <T> runTurn(id: String, audio: Boolean, block: suspend () -> T): T {
        val ticket = Ticket(id,audio)
        try {
            if (!enter(ticket)) ticket.ready.await()
            currentCoroutineContext().ensureActive()
            return block()
        } finally {
            leave(ticket)?.ready?.complete(Unit)
        }
    }
}

internal class LinkRouteHistory {
    private var missedAt: Long? = null
    @Synchronized fun reset() { missedAt = null }
    @Synchronized fun refused(now: Long) { missedAt = now }
    @Synchronized fun delayMs(base: Long, now: Long, foreground: Boolean, premium: Boolean): Long {
        if (!foreground) return base
        val recent = missedAt?.let { now - it in 0L..59999L } == true
        if (recent) return if (premium) 450L else 80L
        return minOf(base, if (premium) 1250L else 550L)
    }
}
''')
p=s/'innertube/LinkTiming.kt'
edit(p,'    grace: (T) -> Long, prefer: (T, T) -> Boolean,','''    grace: (T) -> Long, prefer: (T, T) -> Boolean,
    early: Deferred<Unit>? = null,''')
edit(p,'    if (lag > 0 && withTimeoutOrNull(lag) { primary.join() } != null) {','''    if (lag > 0 && withTimeoutOrNull(lag) {
            select<Boolean> {
                primary.onJoin { true }
                if (early != null) early.onJoin { false }
            }
        } == true) {''')
p=s/'innertube/StreamResolver.kt'
edit(p,'    private val extractionGate = Mutex()', '''    private val extractionGate = LinkQueue()
    private val linkHistory = LinkRouteHistory()
    private val linkSignals = ConcurrentHashMap<String, kotlinx.coroutines.CompletableDeferred<Unit>>()
    fun selectLinkAudio(id: String?) = extractionGate.select(id)

    private suspend fun <T> linkTurn(id: String, audio: Boolean, block: suspend () -> T): T {
        val queued = MonotonicClock.nowMs()
        return extractionGate.runTurn(id, audio) {
            val entered = MonotonicClock.nowMs()
            try {
                block()
            } finally {
                val finished = MonotonicClock.nowMs()
                TrackLog.d(TAG, "TIMING Link queueMs=" + (entered - queued) +
                    " extractMs=" + (finished - entered) + " audio=" + audio +
                    " selected=" + extractionGate.current(id), about = id)
            }
        }
    }''')
edit(p,'    ): Stream = extractionGate.withLock {','    ): Stream = linkTurn(videoId, true) {')
t=p.read_text()
assert t.count('extractionGate.withLock {') == 2
assert t.count('        linkTiming.reset()') == 2
p.write_text(t.replace('extractionGate.withLock {','linkTurn(videoId, false) {').replace('        linkTiming.reset()', '        linkTiming.reset()\n        linkHistory.reset()'))
edit(p,'        val lag = linkPolicy.lag(timing.lag(started), logged, premium)','''        val lag = linkHistory.delayMs(linkPolicy.lag(timing.lag(started), logged, premium),
            started, extractionGate.current(videoId), premium)''')
edit(p,'        val ceiling = maxKbps()\n        val primary = resolverScope.async', '''        val ceiling = maxKbps()
        val early = kotlinx.coroutines.CompletableDeferred<Unit>()
        linkSignals[videoId] = early
        val primary = resolverScope.async''')
edit(p,'            timed("$videoId newPipeStream") { linkPipe(videoId) }','''            TrackLog.d(TAG, "TIMING Link pipeStartMs=" + (MonotonicClock.nowMs() - started) +
                " refusal=" + early.isCompleted, about = videoId)
            timed("$videoId newPipeStream") { linkPipe(videoId) }''')
edit(p,'                { a, b -> a.kbps > b.kbps && a.kbps <= ceiling })','''                { a, b -> a.kbps > b.kbps && a.kbps <= ceiling }, early)''')
edit(p,'            if (linkRejected(winner.first.url)) throw IOException("Audio URL retired")','''            if (linkRejected(winner.first.url)) throw IOException("Audio URL retired")
            if (!winner.second && extractionGate.current(videoId)) linkHistory.reset()''')
edit(p,'            primary.cancel()\n            pipe.cancel()', '''            linkSignals.remove(videoId, early)
            primary.cancel()
            pipe.cancel()''')
edit(p,'                val found = probed.found','''                val found = probed.found
                if (!uploaded && probed.verdict == Probe.REFUSED && !linkHold()) {
                    linkSignals[videoId]?.complete(Unit)
                    if (extractionGate.current(videoId)) linkHistory.refused(MonotonicClock.nowMs())
                }''')
edit(p,'        if (linkCheck(first.url) == Probe.OK) return first','''        if (timed("$videoId Link NewPipe probe") { linkCheck(first.url) } == Probe.OK) return first''')
edit(p,'        if (linkCheck(alternate.url) == Probe.OK) return alternate','''        if (timed("$videoId Link alternate probe") { linkCheck(alternate.url) } == Probe.OK) return alternate''')
# Avoid back-to-back retries for a single unusable client while a second path is running.
edit(p,'        fun visionOsDue() = !linkHold() && !uploaded &&', '        fun visionOsDue() = !linkHold() && !linkTiming.paused(MonotonicClock.nowMs()) && !uploaded &&')
edit(p,'            if (linkHold() || !Innertube.cookie.isNullOrBlank() || linkTiming.paused(MonotonicClock.nowMs())) return primary.await()', '''            if (linkHold() || linkSignals.containsKey(videoId) || !Innertube.cookie.isNullOrBlank() ||
                linkTiming.paused(MonotonicClock.nowMs())) return primary.await()''')
p=d/'playback/PlaybackService.kt'
edit(p,'        val becameCurrent = mediaItem?.mediaId','''        val becameCurrent = mediaItem?.mediaId
        StreamResolver.selectLinkAudio(mediaItem?.localConfiguration?.uri?.let {
            if (it.isHierarchical) it.getQueryParameter("v") else null
        } ?: becameCurrent)''')
edit(p,'        val nextIndex = player.nextMediaItemIndex\n        val upcomingSongs', '''        if (!player.isPlaying) {
            if (preferredPrefetchRequest != null) cancelPrefetch()
            return
        }
        val nextIndex = player.nextMediaItemIndex
        val upcomingSongs''')
edit(p,'    override fun onDestroy() {','''    override fun onDestroy() {
        StreamResolver.selectLinkAudio(null)''')
p=d/'playback/AudioCache.kt'
# Warm only the next track; skip the redundant second job when the byte warmer already owns it.
t=p.read_text()
i=t.index('                launch {\n                    delay(PREFETCH_DELAY_MS)\n                    for (id in videoIds.take(')
j=t.index('\n            }\n        }\n    }',i)
p.write_text(t[:i]+'''                if (!cacheBytes && warmed == null) {
                    delay(PREFETCH_DELAY_MS)
                    if (pendingQueue.firstOrNull() == next && !StreamResolver.linkHold() &&
                        !isOffline() && !isComplete(next)) {
                        runCatching { StreamResolver.resolve(next) }
                            .onFailure { TrackLog.d(TAG, "queue warm-up skipped $next", about = next) }
                    }
                }'''+t[j:])

# Share only in-flight token work. Keep session bindings exact; never log secrets or reuse a completed token.
p=s/'innertube/InnerTubeXResolver.kt'
edit(p,'import kotlinx.coroutines.async','import kotlinx.coroutines.async\nimport kotlinx.coroutines.ensureActive')
edit(p,'            val provider = poTokens ?: return null','''            kotlinx.coroutines.currentCoroutineContext().ensureActive()
            val provider = poTokens ?: return null''')
edit(p,'            val task = scope.async(start = CoroutineStart.LAZY) {','''            minting[key]?.let {
                TrackLog.d(TAG, "Link token joined existing request", about = videoId)
                return it.await()
            }
            val task = scope.async(start = CoroutineStart.LAZY) {
                if (sessionGeneration.value != key.generation) throw CancellationException("InnerTube session changed")
                TrackLog.d(TAG, "Link token started signed=" + !cookie.isNullOrBlank(), about = videoId)''')
edit(p,'                task.cancel()\n                return active.await()', '''                task.cancel()
                TrackLog.d(TAG, "Link token joined concurrent request", about = videoId)
                return active.await()''')
edit(p,'        _sessionGeneration.update { it + 1 }','''        _sessionGeneration.update { it + 1 }
        minting.forEach { (key, task) ->
            if (key.generation != sessionGeneration.value && minting.remove(key, task))
                task.cancel(CancellationException("InnerTube session changed"))
        }''')
test=Path('shared/src/jvmTest/kotlin/com/music/bitchord/data/innertube/QueueProxyRouterTest.kt')
test.write_text('''package com.music.bitchord.data.innertube

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue
import kotlin.test.assertFalse
import kotlinx.coroutines.*

class QueueProxyRouterTest {
    @Test fun selectedAudioMovesAhead() = runBlocking {
        val q = LinkQueue()
        val seen = mutableListOf<String>()
        q.runTurn("holder", false) {
            launch(start=CoroutineStart.UNDISPATCHED) { q.runTurn("old",true) { seen.add("old") } }
            launch(start=CoroutineStart.UNDISPATCHED) { q.runTurn("new",false) { seen.add("picture") } }
            launch(start=CoroutineStart.UNDISPATCHED) { q.runTurn("new",true) { seen.add("audio") } }
            q.select("new")
            assertTrue(seen.isEmpty())
        }
        coroutineContext.job.children.toList().joinAll()
        assertEquals(listOf("audio","old","picture"),seen)
    }

    @Test fun cancellationReleasesHandoff() = runBlocking {
        val q = LinkQueue()
        val seen = mutableListOf<Int>()
        lateinit var head: Job
        q.runTurn("holder",true) {
            head = launch(start=CoroutineStart.UNDISPATCHED) { q.runTurn("1",true) { seen.add(1) } }
            launch(start=CoroutineStart.UNDISPATCHED) { q.runTurn("2",true) { seen.add(2) } }
        }
        head.cancel()
        withTimeout(2000) { q.runTurn("3",true) { seen.add(3) } }
        assertEquals(listOf(2,3),seen)
    }

    @Test fun boundedPriority() = runBlocking {
        val q = LinkQueue()
        val seen = mutableListOf<Int>()
        q.select("current")
        q.runTurn("holder",true) {
            for (i in 0..4) launch(start=CoroutineStart.UNDISPATCHED) {
                q.runTurn(if (i == 0) "old" else "current",true) { seen.add(i) }
            }
        }
        coroutineContext.job.children.toList().joinAll()
        assertEquals(listOf(1,2,3,0,4),seen)
    }

    @Test fun fallbackWakesOnRefusal() = runBlocking {
        val wake = CompletableDeferred<Unit>()
        val primary = CompletableDeferred<Int?>()
        val pipe = async(start=CoroutineStart.LAZY) { 160 }
        val result = async(start=CoroutineStart.UNDISPATCHED) {
            linkRace(primary,pipe,60000L,{0L},{a,b -> a>b},wake)
        }
        assertFalse(pipe.isActive)
        wake.complete(Unit)
        assertEquals(160 to true,withTimeout(2000) { result.await() })
        primary.cancel()
    }

    @Test fun fastAccountDoesNotStartFallback() = runBlocking {
        val primary = CompletableDeferred<Int?>()
        primary.complete(256)
        val pipe = async(start=CoroutineStart.LAZY) { 160 }
        try {
            assertEquals(256 to false,linkRace(primary,pipe,1000,{0L},{a,b -> a>b},CompletableDeferred<Unit>()))
            assertFalse(pipe.isActive)
            assertFalse(pipe.isCompleted)
        } finally { pipe.cancel() }
    }

    @Test fun priorityExpires() {
        val r = LinkRouteHistory()
        assertEquals(550L,r.delayMs(1500,100,true,false))
        r.refused(100)
        assertEquals(80L,r.delayMs(1500,101,true,false))
        assertEquals(450L,r.delayMs(2200,101,true,true))
        assertEquals(1500L,r.delayMs(1500,101,false,false))
        assertEquals(550L,r.delayMs(1500,60100,true,false))
        r.refused(70000)
        r.reset()
        assertEquals(550L,r.delayMs(1500,70001,true,false))
    }
}
''')
