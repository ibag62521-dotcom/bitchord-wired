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
