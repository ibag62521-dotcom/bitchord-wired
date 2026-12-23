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
p=s/'innertube/InnerTubeXResolver.kt'
edit(p,'if (client != null) {\n            val named = extractor.extract(','''if (client != null) {
            val named = try { extractor.extract(''')
edit(p,') ?: return null\n            return remember(videoId, named)', ''') } catch (e: java.io.IOException) {
                if (client != VISIONOS_CLIENT) throw e
                null
            }
            if (named != null) return remember(videoId, named)
            if (client != VISIONOS_CLIENT || uploaded || premium) return null
            return extract(videoId, maxKbps, skipClients + client, requireM4a, anonymousOnly = true)''')

