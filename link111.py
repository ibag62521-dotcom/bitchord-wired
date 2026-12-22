from pathlib import Path as P
import shutil, re, os
old=P(__file__).resolve().parent
a=P('app/src/main')
d=a/'java/com/music/bitchord'
s=P('shared/src/jvmSharedMain/kotlin/com/music/bitchord/data')
def edit(p,x,y,n=1):
 t=p.read_text()
 assert x in t,(p,x)
 p.write_text(t.replace(x,y,n))
def copy(p):
 p.parent.mkdir(exist_ok=True,parents=True)
 shutil.copyfile(old/p,p)
for name in ['AppWireGuard','AppProxyRelaunchActivity','WireGuardPerformance','WireGuardImportFlow','WireGuardProfileStore','AppProxyStore']:
 copy(d/f'proxy/{name}.kt')
copy(a/'java/app/morphe/extension/shared/wireguard/NativeTunnel.java')
copy(s/'AppProxyRoute.kt')
p=d/'proxy/WireGuardPerformance.kt'
edit(p,'Http.configuredRoute.kind != AppProxyKind.WIREGUARD_LOCAL','AppWireGuard.endpoint == null')
edit(p,'Http.client.newBuilder()', 'Http.transportClient.newBuilder().proxy(AppWireGuard.endpoint!!.toJavaProxy())')
p=d/'proxy/AppProxyStore.kt'
edit(p,'previous == null || (','(previous == null && WireGuardProfileStore.hasProfile(context)) || (')
edit(p,'?: AppProxyKind.WIREGUARD_LOCAL.name','?: AppProxyKind.DIRECT.name')
edit(p,'/** The new default is app-local WireGuard, never unauthenticated direct traffic. */','/** Preserve the previous Link selection on upgrade. */')
for loc,labels in [('values',['Import WireGuard .conf','WireGuard · Local proxy ready','WireGuard · Blocked','Turn off WireGuard and restart']),('values-ko',['WireGuard .conf 불러오기','WireGuard · 로컬 프록시 준비됨','WireGuard · 연결 차단됨','WireGuard 끄고 다시 시작'])]:
 p=a/f'res/{loc}/strings_4pril.xml'
 lines=[l for l in (old/p).read_text().splitlines() if 'name="fourpril_conf_' in l or 'name="fourpril_proxy_restart_' in l]
 lines.extend(f'<string name="link_{k}">{v}</string>' for k,v in zip(['import','ready','blocked','disable'],labels))
 p.parent.mkdir(exist_ok=True)
 p.write_text('<resources>\n'+'\n'.join(lines)+'\n</resources>')
edit(a/'AndroidManifest.xml','</application>','''    <activity android:name=".proxy.AppProxyRelaunchActivity" android:exported="false"
            android:process=":proxy_relaunch" android:taskAffinity=""
            android:excludeFromRecents="true" android:theme="@style/Theme.BitChord" />
    </application>''')
with open('app/proguard-rules.pro','a') as f:f.write('\n-keep class app.morphe.extension.shared.wireguard.** { *; }\n')
p=d/'proxy/AppWireGuard.kt'
edit(p,'    val isReady:', '''    var endpoint: com.music.bitchord.data.proxy.ProxyConfig? = null
        private set

    fun install(context: Context) {
        val selected = AppProxyStore.read(context)
        if (selected.kind == AppProxyKind.DIRECT) return
        val result = startAtProcessLaunch(context, selected)
        val c = credentials
        // An invalid enabled endpoint makes the router reject all inherited requests.
        val config = com.music.bitchord.data.proxy.ProxyConfig(
            enabled = true, host = LOCAL, port = if (c == null) 0 else result.route.port,
            username = c?.username.orEmpty(), password = c?.password.orEmpty())
        endpoint = config
        com.music.bitchord.data.proxy.ProxyRouter.setGlobal(config)
    }

    val isReady:''')
edit(d/'BitChordApplication.kt','        super.onCreate()', '''        super.onCreate()
        if (com.music.bitchord.proxy.AppProxyRelaunchActivity.isRelaunchProcess(this)) return
        com.music.bitchord.proxy.AppWireGuard.install(this)''')
p=d/'data/settings/AppSettings.kt'
for arg in ['normalized','proxyConfig']:
 edit(p,f'ProxyRouter.setGlobal({arg})',f'ProxyRouter.setGlobal(com.music.bitchord.proxy.AppWireGuard.endpoint ?: {arg})')
p=d/'ui/screens/SettingsSheet.kt'
edit(p,'!proxyEnabled -> stringResource(R.string.proxy_off)','''com.music.bitchord.proxy.AppWireGuard.isReady -> stringResource(R.string.link_ready)
                        com.music.bitchord.proxy.AppWireGuard.endpoint != null -> stringResource(R.string.link_blocked)
                        !proxyEnabled -> stringResource(R.string.proxy_off)''')
edit(p,'if (proxyEnabled) R.string.proxy_on','if (proxyEnabled || com.music.bitchord.proxy.AppWireGuard.endpoint != null) R.string.proxy_on')
edit(d/'playback/PlaybackService.kt','/* bufferForPlaybackMs = */ START_PLAYBACK_MS,\n            /* bufferForPlaybackAfterRebufferMs = */ RESUME_PLAYBACK_MS,','''/* bufferForPlaybackMs = */ 300,
            /* bufferForPlaybackAfterRebufferMs = */ RESUME_PLAYBACK_MS,''')
edit(d/'playback/AudioCache.kt','PREFETCH_DELAY_MS = 8_000L','PREFETCH_DELAY_MS = 2_000L')
edit(d/'playback/AudioCache.kt','fetch(next, 0, PRELOAD_BYTES)\n                        fetchWhole(next)','''fetch(next, 0, PRELOAD_BYTES)
                        delay(6_000L) // Give the current track priority before filling the rest.
                        fetchWhole(next)''')
edit(P('app/build.gradle.kts'),'"BitChord Dev"','"Bitchord Link"')
run=int(os.environ.get('GITHUB_RUN_NUMBER','1'))
edit(P('build.gradle.kts'),'bitchordVersionCode"] = 47',f'bitchordVersionCode"] = {1010000+run}')
edit(P('build.gradle.kts'),'bitchordVersionName"] = "1.11.1"',f'bitchordVersionName"] = "1.11.1.{run}"')
copy(s/'innertube/PlaybackRouteMemory.kt')
copy(P('shared/src/jvmTest/kotlin/com/music/bitchord/data/innertube/PlaybackRouteMemoryTest.kt'))
p=s/'innertube/StreamResolver.kt'
edit(p,'    private const val HEDGE_DELAY_MS = 1_500L','    private val routeMemory = PlaybackRouteMemory { MonotonicClock.nowMs() }')
edit(p,'[HEDGE_DELAY_MS]', 'the adaptive start delay')
edit(p,'        var hedge: Deferred<Probed?>? = null','''        // Keep the original head start for quality-sensitive requests.
        val hedgeDelay = if (premiumAudio() || requireM4a) 1_500L else routeMemory.hedgeDelayMs(videoId)
        var hedge: Deferred<Probed?>? = null''')
edit(p,'HEDGE_DELAY_MS','hedgeDelay',2)
edit(p,'        recent.clear()', '        recent.clear()\n        routeMemory.clear()')
edit(p,'        recent.remove(videoId)','        routeMemory.forgetInnerTube(videoId)\n        recent.remove(videoId)')
edit(p,'        InnerTubeXResolver.onProbed(found.profileId, playable = verdict == Probe.OK)','''        if (!uploaded && !requireM4a && !premiumAudio()) {
            if (verdict == Probe.OK) routeMemory.confirmInnerTube(videoId, found.profileId)
            if (verdict == Probe.REFUSED) routeMemory.rejectProfile(videoId, found.profileId)
        }
        InnerTubeXResolver.onProbed(found.profileId, playable = verdict == Probe.OK)''')
# Keep the Link launcher identity across every locale and icon alias.
edit(a/'AndroidManifest.xml','android:label="@string/app_name"','android:label="Bitchord Link"',-1)
edit(P('app/src/dev/AndroidManifest.xml'),'BitChord Dev','Bitchord Link')
# A fresh install needs no proxy state migration or native engine preload.
p=d/'proxy/AppProxyStore.kt'
edit(p,'        val previous = prefs.getString("mode", null)', '''        if (!prefs.contains("mode") && !WireGuardProfileStore.hasProfile(context)) {
            return AppProxyRoute.DIRECT
        }
        val previous = prefs.all["mode"] as? String ?: if (prefs.contains("mode")) {
            return AppProxyRoute.FAIL_CLOSED
        } else null''')
p=d/'BitChordApplication.kt'
edit(p,'        com.music.bitchord.proxy.AppWireGuard.install(this)','''        if (LinkStartup.begin(this)) return
        LinkStartup.stage = "proxy"
        com.music.bitchord.proxy.AppWireGuard.install(this)
        LinkStartup.stage = "platform"''')
edit(p,'        authStore = AuthStore(this)','''        LinkStartup.stage = "storage"
        authStore = AuthStore(this)''')
edit(p,'        AppSettings.init(this, authStore)','''        LinkStartup.stage = "preferences"
        AppSettings.init(this, authStore)
        LinkStartup.stage = "services"''')
edit(p,'        backgroundInit.join()', '''        backgroundInit.join()
        LinkStartup.stage = "activity"''')
p=d/'MainActivity.kt'
edit(p,'        super.onCreate(savedInstanceState)','''        super.onCreate(savedInstanceState)
        if (LinkStartup.showIfNeeded(this)) return
        LinkStartup.stage = "first screen"''')
edit(p,'                applyPerformanceMode(highPerformance, performanceRefreshRate, composeView)','''                if (composeView.isAttachedToWindow) {
                    try {
                        applyPerformanceMode(highPerformance, performanceRefreshRate, composeView)
                    } catch (_: IllegalArgumentException) {
                        // Some displays reject a requested frame rate. Leave the system default.
                    } catch (_: UnsupportedOperationException) {
                        // Optional manufacturer display controls.
                    }
                }''')
edit(p,'        setContent {','''        LinkStartup.watchFirstDraw(this)
        setContent {''')
(d/'LinkStartup.kt').write_text('''package com.music.bitchord

import android.app.Activity
import android.content.Context
import android.widget.*
import java.io.File

/** One-shot, app-private startup report. No exception messages, arguments, URLs or settings. */
internal object LinkStartup {
    @Volatile var stage = "launch"
    @Volatile private var watching = true
    private var previous: String? = null

    fun begin(context: Context): Boolean {
        val report = File(context.noBackupFilesDir, "link-start-v1.txt")
        if (report.isFile) {
            previous = runCatching { report.bufferedReader().use { it.readText().take(3000) } }.getOrNull()
            report.delete()
            if (!previous.isNullOrBlank()) return true
        }
        val system = Thread.getDefaultUncaughtExceptionHandler() ?: return false
        Thread.setDefaultUncaughtExceptionHandler { thread, error ->
            try {
                if (watching) runCatching {
                    val detail = buildString {
                        appendLine(BuildConfig.VERSION_NAME + " / " + stage)
                        var issue: Throwable? = error
                        repeat(4) {
                            val current = issue ?: return@repeat
                            appendLine(current.javaClass.name)
                            current.stackTrace.take(7).forEach {
                                appendLine(it.className + "." + it.methodName + " " + it.lineNumber)
                            }
                            issue = current.cause
                        }
                    }
                    report.writeText(detail.take(3000))
                }
            } finally { system.uncaughtException(thread, error) }
        }
        android.os.Handler(android.os.Looper.getMainLooper()).postDelayed({ watching = false }, 60000)
        return false
    }

    fun watchFirstDraw(activity: Activity) {
        activity.window.decorView.postDelayed({ watching = false }, 15000)
    }

    fun showIfNeeded(activity: Activity): Boolean {
        val diagnostic = previous ?: return false
        val layout = LinearLayout(activity).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(48, 140, 48, 80)
            addView(TextView(activity).apply {
                textSize = 19f
                setText("Bitchord Link 시작 오류")
            })
            addView(Button(activity).apply {
                setText("앱 다시 시작")
                setOnClickListener { com.music.bitchord.proxy.AppProxyRelaunchActivity.restartFrom(activity) }
            })
            addView(TextView(activity).apply {
                setText(diagnostic)
                setTextIsSelectable(true)
            })
        }
        activity.setContentView(ScrollView(activity).apply { addView(layout) })
        return true
    }
}
''')
edit(d/'MainActivity.kt','class MainActivity : AppCompatActivity() {','''class MainActivity : AppCompatActivity() {
    private var performanceOverrideApplied = false''')
edit(d/'MainActivity.kt','if (composeView.isAttachedToWindow) {','if (composeView.isAttachedToWindow && (highPerformance || performanceOverrideApplied)) {')
edit(d/'MainActivity.kt','applyPerformanceMode(highPerformance, performanceRefreshRate, composeView)','''applyPerformanceMode(highPerformance, performanceRefreshRate, composeView)
                        performanceOverrideApplied = highPerformance''')
edit(d/'BitChordApplication.kt','if (LinkStartup.begin(this)) return','''if (LinkStartup.begin(this)) {
            com.music.bitchord.data.proxy.ProxyRouter.setGlobal(
                com.music.bitchord.data.proxy.ProxyConfig(enabled = true))
            return
        }''')

# Android Connect: isolate CIO's asynchronous rethrow from the launch coroutine.
# Keep the normal desktop port when available and advertise the resolved fallback.
p=d/'connect/LanConnect.kt'
t=p.read_text()
start=t.index('    private fun start() {')
end=t.index('    private fun registerNsd()',start)
module=t[t.index('                        install(WebSockets)',start):t.index('                    }.also { it.start',start)]
p.write_text(t[:start]+'''    // Main-thread state. Discard late completions after a stop or restart.
    private var listenerGeneration = 0L

    private fun start() {
        if (_enabled.value) return
        val token = ++listenerGeneration
        _enabled.value = true
        scope.launch {
            for (candidate in listOf(ConnectProtocol.DEFAULT_PORT, 0)) {
                if (!_enabled.value) return@launch
                var pending: EmbeddedServer<*, *>? = null
                try {
                    // CIO completes its startup deferred AND rethrows on its server job.
                    // Use the supervised listener scope, not this launch's child job.
                    val errors = kotlinx.coroutines.CoroutineExceptionHandler { _, cause ->
                        if (cause is Error) throw cause
                        Log.w(TAG, "CIO listener $candidate: ${cause.javaClass.simpleName}")
                    }
                    val listener = scope.embeddedServer(
                        CIO, port = candidate, host = "0.0.0.0", parentCoroutineContext = errors
                    ) {
'''+module+'''                    }
                    pending = listener
                    listener.start(wait = false)
                    val bound = listener.engine.resolvedConnectors().first().port
                    check(bound in 1..65535)
                    withContext(Dispatchers.Main) {
                        if (token == listenerGeneration && _enabled.value) {
                            server = listener
                            pending = null
                            port = bound
                            Log.i(TAG, "listening on $bound")
                            try { registerNsd() } catch (e: Exception) {
                                Log.w(TAG, "Discovery unavailable: ${e.javaClass.simpleName}")
                            }
                        }
                    }
                    return@launch
                } catch (e: Exception) {
                    if (!isActive) throw e
                    Log.w(TAG, "Connect port $candidate unavailable: ${e.javaClass.simpleName}")
                } finally {
                    pending?.let { closeListener(it) }
                }
            }
            withContext(Dispatchers.Main) {
                if (token == listenerGeneration) _enabled.value = false
            }
        }
    }

    private fun closeListener(listener: EmbeddedServer<*, *>) {
        try { listener.stop(500, 1500) } catch (e: Exception) {
            Log.w(TAG, "Connect cleanup: ${e.javaClass.simpleName}")
        }
    }

    private fun stop() {
        ++listenerGeneration
        _enabled.value = false
        unregisterNsd()
        sessions.values.forEach { it.close("off") }
        val s = server
        server = null
        port = 0
        if (s != null) scope.launch { closeListener(s) }
        main.post { leavePeer(resumeHere = false) }
    }

'''+t[end:])
# A crash recorded by a previous version must not bypass initialization on upgrade.
edit(d/'LinkStartup.kt','if (!previous.isNullOrBlank()) return true','''if (previous?.startsWith(BuildConfig.VERSION_NAME + " / ") == true) return true
            previous = null''')
# Keep the upstream per-source editor intact. The global screen has three independent modes.
p=d/'ui/components/ProxyEditorAlert.kt'
edit(p,'import androidx.compose.foundation.layout.Arrangement','''import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.systemBarsPadding
import androidx.compose.foundation.layout.imePadding
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Switch
import androidx.compose.material3.Surface
import androidx.compose.material3.TextButton
import com.music.bitchord.proxy.*
import com.music.bitchord.data.AppProxyKind
import com.music.bitchord.data.AppProxyRoute
import androidx.compose.foundation.layout.Arrangement''')
t=p.read_text()
i=t.index('    val context = LocalContext.current', t.index('fun GlobalProxyEditorAlert'))
j=t.index('/**\n * One addon',i)
p.write_text(t[:i]+'''    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val ko = androidx.compose.ui.platform.LocalConfiguration.current.locales[0].language == "ko"
    fun label(k: String, e: String) = if (ko) k else e
    val wg = rememberWireGuardImportUiState()
    val endpoint = AppWireGuard.endpoint
    val saved = AppSettings.proxyConfig
    val hasProfile = remember { WireGuardProfileStore.hasProfile(context) }
    val modes = listOf(label("직접 연결","Direct"), label("수동 설정","Manual"), "WireGuard")
    val active = when { endpoint != null -> 2; saved.enabled -> 1; else -> 0 }
    var selected by remember { mutableStateOf(active) }
    var draft by remember { mutableStateOf(GlobalProxyDraft.from(saved).copy(enabled = true)) }
    var testing by remember { mutableStateOf(false) }
    var status by remember { mutableStateOf<ProxyStatus?>(null) }
    var tuning by remember { mutableStateOf(WireGuardPerformance.read(context)) }
    val initial = remember { tuning }
    var advanced by remember { mutableStateOf(false) }
    val busy = testing || wg.importing || wg.restartRequired
    val validation = draft.validationError()
    val restart = (selected == 2) != (active == 2) ||
        (selected == 2 && (tuning != initial || !AppWireGuard.isReady))
    val canApply = !busy && when (selected) {
        2 -> hasProfile && restart
        1 -> validation == null
        else -> active != 0
    }
    fun applyRoute() {
        testing = true
        scope.launch {
            try {
                if (selected == 2) {
                    kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.IO) {
                        if (tuning != initial) tuning.save(context)
                        AppProxyStore.save(context, AppProxyRoute(AppProxyKind.WIREGUARD_LOCAL, "127.0.0.1", 9))
                    }
                } else {
                    val target = if (selected == 1) draft.toConfig() else saved.copy(enabled = false)
                    AppSettings.setProxyConfig(target)
                    if (endpoint != null) kotlinx.coroutines.withContext(kotlinx.coroutines.Dispatchers.IO) {
                        AppSettings.flushLinkProxy()
                        AppProxyStore.save(context, AppProxyRoute.DIRECT)
                    }
                }
                if (restart) wg.confirmRestart() else onDismiss()
            } catch (_: Exception) {
                status = ProxyStatus(label("설정을 저장하지 못했습니다.", "Could not save settings."), false)
            } finally { testing = false }
        }
    }
    val colors = MaterialTheme.colorScheme
    val shape = androidx.compose.foundation.shape.RoundedCornerShape(22.dp)
    androidx.compose.ui.window.Dialog(
        onDismissRequest = { if (!busy) onDismiss() },
        properties = androidx.compose.ui.window.DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = false)
    ) {
        Surface(modifier = Modifier.fillMaxSize(), color = colors.background) {
            Column(Modifier.fillMaxSize().systemBarsPadding().imePadding().padding(horizontal = 20.dp)) {
                Row(Modifier.fillMaxWidth().padding(vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
                    Text(stringResource(R.string.proxy), style = MaterialTheme.typography.headlineMedium,
                        fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f))
                    TextButton(onClick = onDismiss, enabled = !busy) { Text(stringResource(R.string.cancel)) }
                }
                Column(Modifier.weight(1f).verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(16.dp)) {
                    Surface(shape = shape, color = colors.surfaceVariant.copy(alpha = 0.45f), modifier = Modifier.fillMaxWidth()) {
                        Column(Modifier.padding(18.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Text(label("현재 연결 방식", "Active route"), color = colors.onSurfaceVariant, fontSize = 13.sp)
                            Text(if (active == 1) saved.protocol.name else modes[active],
                                style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                            Text(when(active) {
                                2 -> stringResource(if (AppWireGuard.isReady) R.string.link_ready else R.string.link_blocked)
                                1 -> saved.host + ":" + saved.port
                                else -> label("앱 프록시 꺼짐", "App proxy off")
                            }, color = if (AppWireGuard.isBlocked) colors.error else colors.onSurfaceVariant, fontSize = 14.sp)
                        }
                    }
                    PillSegmentedControl(options = modes, selectedIndex = selected, onSelect = {
                        if (!busy) { selected = it; status = null }
                    })
                    if (selected == 0) {
                        Text(label("저장된 프록시와 WireGuard 프로필은 유지됩니다.", "Your proxy and WireGuard profile stay saved."))
                    } else if (selected == 1) {
                        Column {
                        ProxyEndpointFields(
                            protocol = draft.protocol,
                            onProtocol = { draft = draft.copy(protocol = it); status = null },
                            host = draft.host,
                            onHost = { draft = draft.copy(host = it); status = null },
                            port = draft.port,
                            onPort = { draft = draft.copy(port = it.filter(Char::isDigit)); status = null },
                            username = draft.username,
                            onUsername = { draft = draft.copy(username = it); status = null },
                            password = draft.password,
                            onPassword = { draft = draft.copy(password = it); status = null },
                            enabled = !testing,
                        )
                        if (draft.protocol == ProxyProtocol.HTTPS) {
                            Spacer(Modifier.height(10.dp))
                            Text(
                                text = stringResource(R.string.proxy_https_note),
                                style = MaterialTheme.typography.bodyMedium.copy(fontSize = 12.sp, lineHeight = 16.sp),
                                color = MaterialTheme.colorScheme.onSurfaceVariant,
                            )
                        }
                        validation?.let {
                            Spacer(Modifier.height(10.dp))
                            Text(
                                text = validationText(it),
                                style = MaterialTheme.typography.bodyMedium.copy(fontSize = 12.sp),
                                color = MaterialTheme.colorScheme.error,
                            )
                        }
                            if (draft.username.isNotBlank()) {
                                Text(label("일부 인증 프록시는 로그인 브라우저에서 지원되지 않습니다.", "The login browser may not support authenticated proxies."),
                                    style = MaterialTheme.typography.bodySmall, color = colors.onSurfaceVariant)
                            }
                            TextButton(enabled = !busy, onClick = {
                                draft = GlobalProxyDraft(enabled = true)
                                status = null
                            }) { Text(stringResource(R.string.proxy_reset)) }
                        }
                    } else {
                        Surface(shape = shape, color = colors.surfaceVariant.copy(alpha = 0.30f), modifier = Modifier.fillMaxWidth()) {
                            Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                                Text(label("WireGuard 프로필","WireGuard profile"), fontWeight = FontWeight.Bold)
                                Text(if (!hasProfile) label("등록된 프로필 없음","No profile saved") else
                                    context.getSharedPreferences("link_profile_label", 0).getString("name", null)
                                        ?: label("저장된 프로필","Saved profile"), color = colors.onSurfaceVariant)
                                OutlinedButton(onClick = wg.openConf, enabled = !busy, modifier = Modifier.fillMaxWidth()) {
                                    Text(if (wg.importing) stringResource(R.string.fourpril_conf_importing)
                                        else if (hasProfile) label("다른 .conf 파일 불러오기","Replace .conf file")
                                        else stringResource(R.string.link_import))
                                }
                                Text(label("가져오면 프로필을 저장하고 앱을 다시 시작합니다.", "Import saves the profile and requires an app restart."),
                                    style = MaterialTheme.typography.bodySmall, color = colors.onSurfaceVariant)
                            }
                        }
                        if (hasProfile) {
                            TextButton(onClick = { advanced = !advanced }, enabled = !busy) {
                                Text(if (advanced) label("고급 설정 접기","Hide advanced") else label("고급 설정","Advanced settings"))
                            }
                            if (advanced) {
                                val defaults = label("기본값","Default")
                                Text("MTU", fontWeight = FontWeight.SemiBold)
                                val sizes = WireGuardPerformance.MTU_OPTIONS
                                PillSegmentedControl(options = sizes.map { if (it == 0) defaults else it.toString() },
                                    selectedIndex = sizes.indexOf(tuning.mtu).coerceAtLeast(0),
                                    onSelect = { if (!busy) tuning = tuning.copy(mtu = sizes[it]) })
                                Text("DNS", fontWeight = FontWeight.SemiBold)
                                PillSegmentedControl(options = listOf(defaults,"Cloudflare","Google"), selectedIndex = tuning.dns.ordinal,
                                    onSelect = { if (!busy) tuning = tuning.copy(dns = TunnelDns.entries[it]) })
                                Row(verticalAlignment = Alignment.CenterVertically) {
                                    Text(label("연결 유지 · 25초", "Keepalive · 25 s"), Modifier.weight(1f))
                                    Switch(checked = tuning.keepalive, enabled = !busy,
                                        onCheckedChange = { tuning = tuning.copy(keepalive = it) })
                                }
                            }
                        }
                    }
                    if (selected == 1 || (selected == 2 && AppWireGuard.isReady)) {
                        OutlinedButton(modifier = Modifier.fillMaxWidth(), enabled = !busy && (selected == 2 || validation == null),
                            onClick = {
                                val target = if (selected == 2) endpoint!! else draft.toConfig()
                                testing = true
                                status = null
                                scope.launch {
                                    try {
                                        val result = runCatching { ProxyTester.test(target, "https://accounts.google.com/").getOrThrow() }
                                        val music = result.isSuccess && runCatching { ProxyTester.test(target, "https://music.youtube.com/").getOrThrow() }.isSuccess
                                        status = ProxyStatus(when {
                                            music -> label("Google 및 YouTube Music 서버 응답 확인", "Google and YouTube Music responded")
                                            result.isFailure -> label("Google 서버 연결 실패", "Google connection failed")
                                            else -> label("YouTube Music 서버 연결 실패", "YouTube Music connection failed")
                                        }, music)
                                    } finally { testing = false }
                                }
                            }) { Text(stringResource(if (testing) R.string.proxy_testing else R.string.proxy_test)) }
                        if (selected == 2) {
                            TextButton(enabled = !busy, onClick = {
                                testing = true
                                status = null
                                scope.launch {
                                    try {
                                        val sample = runCatching { measureWireGuardSpeed() }.getOrNull()
                                        status = if (sample == null) ProxyStatus(label("속도 측정 실패","Speed test failed"), false)
                                            else ProxyStatus("%.1f Mbps  ·  %d ms".format(sample.megabitsPerSecond, sample.responseMs), true)
                                    } finally { testing = false }
                                }
                            }) { Text(label("속도 측정 · 2 MB", "Speed test · 2 MB")) }
                        }
                    }
                    Spacer(Modifier.height(6.dp))
                }
                (if (selected == 2) wg.error?.let { ProxyStatus(it,false) } else null).let { err ->
                    (err ?: status)?.let { Text(it.message, color = if (it.good) colors.primary else colors.error, modifier = Modifier.padding(vertical = 6.dp)) }
                }
                Button(modifier = Modifier.fillMaxWidth().padding(vertical = 12.dp).heightIn(min = 52.dp),
                    enabled = canApply, onClick = { applyRoute() }) {
                    Text(when {
                        selected == 2 && !hasProfile -> label("프로필을 먼저 불러오세요", "Import a profile first")
                        restart -> label("적용 후 앱 다시 시작", "Apply and restart")
                        selected == 2 || (selected == 0 && active == 0) -> label("사용 중","Active")
                        else -> stringResource(R.string.proxy_save)
                    }, fontWeight = FontWeight.SemiBold)
                }
            }
        }
    }
    WireGuardImportRestartDialog(wg)
}

'''+t[j:])
edit(d/'proxy/WireGuardImportFlow.kt','        WireGuardPerformance.reset(context)','''        context.getSharedPreferences("link_profile_label", Context.MODE_PRIVATE).edit()
            .putString("name", displayName.filterNot { it.isISOControl() }.take(100)).apply()
        WireGuardPerformance.reset(context)''')
edit(d/'auth/AuthStore.kt','    fun hasSettingSecret(','''    internal fun flushLinkSecrets() { check(prefs.edit().commit()) }

    fun hasSettingSecret(''')
edit(d/'data/settings/AppSettings.kt','    fun setProxyConfig(','''    internal fun flushLinkProxy() {
        authStore.flushLinkSecrets()
        check(prefs.edit().commit())
    }

    fun setProxyConfig(''')

(d/'proxy/LoginRoute.kt').write_text('''package com.music.bitchord.proxy

import android.content.Context
import androidx.core.content.ContextCompat
import androidx.webkit.ProxyController
import androidx.webkit.WebViewFeature
import com.music.bitchord.data.AppProxyKind
import com.music.bitchord.data.proxy.ProxyConfig
import com.music.bitchord.data.proxy.ProxyProtocol
import com.music.bitchord.data.settings.AppSettings
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.withTimeoutOrNull
import kotlin.coroutines.resume

internal object LoginRoute {
    fun current(): ProxyConfig = AppWireGuard.endpoint ?: AppSettings.proxyConfig.normalized()

    fun rule(route: ProxyConfig): String? {
        if (!route.isUsable) return null
        val scheme = if (route.protocol == ProxyProtocol.SOCKS5) "socks" else "http"
        val host = if (":" in route.host) "[${route.host}]" else route.host
        return "$scheme://$host:${route.port}"
    }

    fun trustedPage(raw: String?): Boolean {
        val uri = runCatching { java.net.URI(raw ?: return false) }.getOrNull() ?: return false
        return uri.scheme == "https" && uri.userInfo == null && uri.port in listOf(-1,443) &&
            uri.host in setOf("music.youtube.com", "www.youtube.com", "m.youtube.com", "youtube.com")
    }

    // Chromium does not inherit OkHttp routes. Await the provider before creating the view.
    suspend fun prepare(context: Context, route: ProxyConfig): Boolean {
        return try {
            val tunnel = AppProxyStore.read(context).kind == AppProxyKind.WIREGUARD_LOCAL
            if (tunnel != (AppWireGuard.endpoint != null) || AppWireGuard.isBlocked) return false
            if (!WebViewFeature.isFeatureSupported(WebViewFeature.PROXY_OVERRIDE)) return !route.enabled
            val proxy = rule(route)
            if (route.enabled && proxy == null) return false
            val executor = ContextCompat.getMainExecutor(context)
            val controller = ProxyController.getInstance()
            withTimeoutOrNull(8000L) {
                suspendCancellableCoroutine<Boolean> { pending ->
                    val done = Runnable { if (pending.isActive) pending.resume(true) }
                    if (proxy == null) controller.clearProxyOverride(executor, done)
                    else controller.setProxyOverride(
                        androidx.webkit.ProxyConfig.Builder().addProxyRule(proxy).removeImplicitRules().build(),
                        executor, done
                    )
                }
            } == true && route == current()
        } catch (_: Exception) { false } catch (_: LinkageError) { false }
    }
}
''')

p=d/'auth/YtMusicLoginScreen.kt'
edit(p,'import android.webkit.CookieManager','''import android.webkit.CookieManager
import com.music.bitchord.proxy.LoginRoute
import com.music.bitchord.proxy.AppWireGuard
import androidx.compose.runtime.DisposableEffect
import androidx.compose.ui.unit.dp
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.material3.Button''')
edit(p,'    AndroidView(','''    val context = androidx.compose.ui.platform.LocalContext.current
    val ko = androidx.compose.ui.platform.LocalConfiguration.current.locales[0].language == "ko"
    val route = remember { LoginRoute.current() }
    var attempt by remember { mutableStateOf(0) }
    var ready by remember { mutableStateOf<Boolean?>(null) }
    var failed by remember { mutableStateOf(false) }
    LaunchedEffect(attempt) {
        currentOnPageReady(false)
        ready = LoginRoute.prepare(context, route)
    }
    if (ready != true || failed) {
        androidx.compose.foundation.layout.Column(modifier.fillMaxSize().padding(24.dp),
            verticalArrangement = androidx.compose.foundation.layout.Arrangement.Center,
            horizontalAlignment = androidx.compose.ui.Alignment.CenterHorizontally) {
            if (ready == null && !failed) androidx.compose.material3.CircularProgressIndicator()
            else {
                Text(if (ko) "로그인 페이지에 연결할 수 없습니다. 네트워크와 프록시 인증 설정을 확인하세요."
                     else "Login page unavailable. Check your network and proxy authentication.")
                Button(onClick = { failed = false; ready = null; attempt++ }) {
                    Text(if (ko) "다시 시도" else "Retry")
                }
            }
        }
        return
    }
    DisposableEffect(attempt) {
        onDispose {
            webView?.let { w -> w.stopLoading(); w.webViewClient = WebViewClient(); w.destroy() }
            webView = null
            if (route.enabled) runCatching {
                androidx.webkit.ProxyController.getInstance().clearProxyOverride(
                    androidx.core.content.ContextCompat.getMainExecutor(context), Runnable {})
            }
        }
    }
    AndroidView(''')
edit(p,'                    override fun onPageFinished', '''                    private var authAttempts = 0
                    override fun onReceivedHttpAuthRequest(
                        view: WebView, handler: android.webkit.HttpAuthHandler, host: String, realm: String?
                    ) {
                        val pair = AppWireGuard.credentialForWebView(host, realm)
                        if (pair != null && authAttempts++ < 6) handler.proceed(pair.first, pair.second)
                        else { handler.cancel(); failed = true; currentOnPageReady(false) }
                    }
                    override fun onReceivedError(view: WebView, request: android.webkit.WebResourceRequest,
                        error: android.webkit.WebResourceError) {
                        if (request.isForMainFrame) {
                            failed = true
                            currentOnPageReady(false)
                        }
                    }
                    override fun onPageStarted(view: WebView, url: String?, icon: android.graphics.Bitmap?) {
                        currentOnPageReady(false)
                    }
                    override fun onPageFinished''')
edit(p,'                        currentOnPageReady(url?.startsWith(MUSIC_ORIGIN) == true)','''                        if (view == null || !LoginRoute.trustedPage(url) || view.url != url) {
                            currentOnPageReady(false)
                            return
                        }
                        fun checkPage(remaining: Int) {
                            if (view !== webView || view.url != url || failed) return
                            view.evaluateJavascript(YTCFG_PROBE) { raw ->
                                if (view === webView && view.url == url && !failed) {
                                    val signed = raw.parseConfig()?.string("loggedIn") == "true" &&
                                        AuthStore.hasApiSid(CookieManager.getInstance().getCookie(MUSIC_ORIGIN).orEmpty())
                                    currentOnPageReady(signed)
                                    if (!signed && remaining > 0) view.postDelayed({ checkPage(remaining - 1) }, 600L)
                                }
                            }
                        }
                        checkPage(8)''')
edit(p,'    val cookies = CookieManager.getInstance().getCookie(MUSIC_ORIGIN)','''    val origin = view.url
    if (!LoginRoute.trustedPage(origin)) { onUnavailable(); return }
    val cookies = CookieManager.getInstance().getCookie(MUSIC_ORIGIN)''')
edit(p,'if (config == null || !loggedIn)', 'if (view.url != origin || config == null || !loggedIn)')

p=P('app/src/test/java/com/music/bitchord/proxy/LoginRouteTest.kt')
p.parent.mkdir(exist_ok=True,parents=True)
p.write_text('''package com.music.bitchord.proxy

import com.music.bitchord.data.proxy.ProxyConfig
import com.music.bitchord.data.proxy.ProxyProtocol
import org.junit.Assert.*
import org.junit.Test

class LoginRouteTest {
    private val local = ProxyConfig(enabled=true, host="127.0.0.1", port=34567, username="sample", password="fixture")
    @Test fun tunnelDoesNotEmbedSecrets() {
        assertEquals("http://127.0.0.1:34567", LoginRoute.rule(local))
    }
    @Test fun invalidOrDisabledHasNoRule() {
        assertNull(LoginRoute.rule(local.copy(port=0)))
        assertNull(LoginRoute.rule(local.copy(enabled=false)))
    }
    @Test fun manualSocketProxy() {
        assertEquals("socks://example.org:34567", LoginRoute.rule(local.copy(host="example.org",protocol=ProxyProtocol.SOCKS5)))
    }
    @Test fun requiresExactYoutubeOrigin() {
        assertTrue(LoginRoute.trustedPage("https://music.youtube.com/"))
        assertTrue(LoginRoute.trustedPage("https://m.youtube.com/musicpremium"))
        for (url in listOf(null,"https://accounts.google.com/","http://music.youtube.com/",
            "https://music.youtube.com.example.org/","https://music.youtube.com@invalid.org/",
            "https://www.youtube.com:8080/")) assertFalse(LoginRoute.trustedPage(url))
    }
}
''')

# Local, bounded listening model. Do not personalize shared queues.
radio=d/'playback/Autoplay.kt'
service=d/'playback/PlaybackService.kt'
edit(service,'super.onCreate()', '''super.onCreate()
        LinkTaste.start(java.io.File(noBackupFilesDir, "link-radio-v2"))''')
edit(service,'override fun onIsPlayingChanged(isPlaying: Boolean) {','''private var listenStart = 0L
        private var listened = 0L
        private fun linkClock(active: Boolean, reset: Boolean = false): Long {
            val now = SystemClock.elapsedRealtime()
            if (listenStart > 0L) listened += now - listenStart
            listenStart = if (active) now else 0L
            val elapsed = listened
            if (reset) listened = 0L
            return elapsed
        }
        override fun onIsPlayingChanged(isPlaying: Boolean) {
            linkClock(isPlaying)''')
edit(service,'''            if (reason == Player.DISCONTINUITY_REASON_SEEK) {
                invalidateQueueUndo()''','''            val auto = reason == Player.DISCONTINUITY_REASON_AUTO_TRANSITION
            if (oldPosition.mediaItemIndex != newPosition.mediaItemIndex || auto ||
                oldPosition.mediaItem?.mediaId != newPosition.mediaItem?.mediaId) {
                val heard = linkClock(exoPlayer.isPlaying, true)
                val sample = LinkTaste.pulse
                LinkTaste.pulse = LinkPulse()
                val next = reason == Player.DISCONTINUITY_REASON_SEEK &&
                    newPosition.mediaItemIndex == oldPosition.mediaItemIndex + 1 && exoPlayer.playWhenReady
                if (!ListenTogether.state.value.inParty && (auto || next)) oldPosition.mediaItem?.let {
                    val completed = auto && heard >= oldPosition.positionMs * 0.60
                    LinkTaste.observe(it.toSong(), completed, heard, trackAnalyzer.analysisFor(it.mediaId).bpm, sample)
                }
            }
            if (reason == Player.DISCONTINUITY_REASON_SEEK) {
                invalidateQueueUndo()''')
edit(d/'playback/audio/PrecisionAudioSink.kt','if (decodedFrames <= 0) break','''if (decodedFrames <= 0) break
            if (isAudible()) com.music.bitchord.playback.LinkTaste.pulse.feed(
                audioBlock.samples, decodedFrames, channelCount, configuredSampleRate)''')
edit(radio,'val extra = QueueBuilder.extend(existing, related, limit, preferVideos = videos)',
'''val shared = ListenTogether.state.value.inParty
    val pool = QueueBuilder.extend(existing, related, if (shared) limit else limit + 24, preferVideos = videos)
    val extra = if (shared) pool else LinkAccount.rank(pool, seedSong, limit)''')
(d/'playback/LinkTaste.kt').write_text(r'''package com.music.bitchord.playback

import com.music.bitchord.data.model.Song
import java.io.File
import kotlin.math.*

// Single producer per audible sink. No sample is retained, transformed or written.
internal class LinkPulse {
    private val envelope = DoubleArray(1500)
    @Volatile private var size = 0
    private var phase = 0
    private var power = 0.0
    private var diff = 0.0
    private var total = 0.0
    private var prev = 0.0
    fun feed(samples: FloatArray, frames: Int, ch: Int, rate: Int) {
        if (size >= envelope.size || ch < 1 || rate < 8000) return
        var i = 0
        while (i < frames*ch && size < envelope.size) {
            val x = samples[i].toDouble()
            power += x*x
            diff += (x-prev)*(x-prev)
            prev = x
            if (++phase >= rate/50) {
                total += power
                envelope[size] = sqrt(power/phase)
                phase = 0
                power = 0.0
                size++
            }
            i += ch
        }
    }
    fun features(bpm: Double): List<Int> {
        val n = size
        val tempo = bpm.takeIf { it in 40.0..240.0 }?.roundToInt() ?: 0
        if (n < 150 || !(total > 0.001) || !diff.isFinite()) return listOf(tempo,0,0)
        val flux = DoubleArray(n) { if (it==0) 0.0 else max(0.0,envelope[it]-envelope[it-1]) }
        val norm = flux.sumOf { it*it }
        var beat = tempo
        if (beat==0 && n>=400 && norm>1e-8) {
            var best = 0.20
            for (lag in 16..46) {
                var dot = 0.0
                for (i in lag until n) dot += flux[i]*flux[i-lag]
                if (dot/norm>best) { best=dot/norm; beat=(3000.0/lag).roundToInt() }
            }
        }
        return listOf(beat,(sqrt(diff/total)*100).toInt().coerceIn(1,200),
            (sqrt(total/n)*100).toInt().coerceIn(1,999))
    }
}

internal object LinkTaste {
    @Volatile var pulse = LinkPulse()
    private val io = java.util.concurrent.Executors.newSingleThreadExecutor { r ->
        Thread(r,"Link profile").apply { isDaemon=true }
    }
    private var file: File? = null
    private data class Event(val at:Long,val hour:Int,val id:Int,val artist:Int,val genre:Int,
        val like:Int,val bpm:Int,val color:Int,val energy:Int) {
        fun encode() = listOf(at,hour,id,artist,genre,like,bpm,color,energy).joinToString(",")
    }
    private val log = mutableListOf<Event>()
    private const val DAY = 86400000L
    private fun hour() = java.util.Calendar.getInstance().get(java.util.Calendar.HOUR_OF_DAY)
    private fun key(s:Song) = s.artist.substringBefore(", ").trim().lowercase().hashCode()
    private val styles = listOf("lo-fi","lofi","jazz","metal","rock","hip hop","house","edm","classical","ballad","acoustic","piano","ambient","r&b","k-pop","j-pop","rap","techno","발라드","힙합","재즈","クラシック")
    private fun genre(s:Song):Int {
        val text = (s.title+" "+s.albumName.orEmpty()).lowercase()
        return styles.firstOrNull { text.contains(it) }?.replace("-","")?.hashCode() ?: 0
    }
    @Synchronized fun start(path:File) {
        if (file!=null) return
        file=path
        io.execute {
            runCatching {
                val rows=path.useLines { lines -> lines.take(512).mapNotNull { line ->
                    runCatching {
                        val p=line.split(",").map { it.toLong() }
                        Event(p[0],p[1].toInt(),p[2].toInt(),p[3].toInt(),p[4].toInt(),
                            p[5].toInt(),p[6].toInt(),p[7].toInt(),p[8].toInt())
                    }.getOrNull()
                }.filter { System.currentTimeMillis()-it.at in 0L..90*DAY }.toList() }
                synchronized(this) { log.addAll(rows.take(512-log.size)) }
            }
        }
    }
    @Synchronized fun observe(s:Song,finished:Boolean,ms:Long,bpm:Double,window:LinkPulse) {
        if(s.videoId.isBlank() || s.isPodcast || ms<1000) return
        val len=s.durationText?.split(":")?.fold(0L) { n,v -> n*60+(v.toLongOrNull()?:0L) } ?: 0L
        val ratio=if(len>0) ms/(1000.0*len) else 0.0
        val like=when { finished || ratio>=0.9 -> 4; ms<15000 -> -5; ratio>=0.65 -> 2; ms<35000 -> -2; else -> 0 }
        val f=window.features(bpm)
        log.add(0,Event(System.currentTimeMillis(),hour(),s.videoId.hashCode(),key(s),genre(s),like,f[0],f[1],f[2]))
        if(log.size>512) log.removeAt(512)
        save()
    }
    private fun save() {
        file?.let { path -> io.execute {
            runCatching {
                val copy=synchronized(this) { log.toList() }
                val tmp=File(path.path+".tmp")
                tmp.writeText(copy.joinToString("\n") { it.encode() })
                check(tmp.renameTo(path))
            }
        } }
    }
    // A snapshot contains only bounded numeric playback summaries. The Connect
    // session provides authentication and encryption. The revision detects change.
    fun exchange(rows:String): Pair<String,String> {
        val now=System.currentTimeMillis()
        require(rows.length<=65536)
        val incoming=if(rows.isEmpty()) emptyList() else rows.lines().also { require(it.size<=512) }.map { line ->
            require(line.length<=120)
            val p=line.split(",")
            require(p.size==9)
            val e=Event(p[0].toLong(),p[1].toInt(),p[2].toInt(),p[3].toInt(),p[4].toInt(),
                p[5].toInt(),p[6].toInt(),p[7].toInt(),p[8].toInt())
            require(e.hour in 0..23 && e.like in -5..4 && e.bpm in 0..240 &&
                e.color in 0..200 && e.energy in 0..999 && e.at>0 && e.at<=now+300000)
            e
        }
        val merged=synchronized(this) {
            val all=(log+incoming).filter { it.at>=now-90*DAY }.distinct()
                .sortedWith(compareByDescending<Event> { it.at }.thenBy { it.encode() }).take(512)
            if(all!=log) {
                log.clear()
                log.addAll(all)
                save()
            }
            all
        }
        val payload=merged.joinToString("\n") { it.encode() }
        return payload.hashCode().toString() to payload
    }
    fun rank(pool:List<Song>,seed:Song,limit:Int,recent:List<Song> = emptyList(),saved:List<Song> = emptyList()):List<Song> {
        val now=System.currentTimeMillis()
        val h=hour()
        val history=synchronized(this){ log.filter { now-it.at in 0L..90*DAY } }
        val seedKey=key(seed)
        val artists=mutableMapOf<Int,Double>()
        val genres=mutableMapOf<Int,Double>()
        val seen=mutableMapOf<Int,Event>()
        val plays=mutableMapOf<Int,Int>()
        val sound=mutableMapOf<Int,Event>()
        val links=mutableMapOf<Int,Double>()
        for ((i,e) in history.withIndex()) {
            seen.putIfAbsent(e.id,e)
            if(e.like>0) plays[e.id]=(plays[e.id]?:0)+1
            if(e.color>0 || e.bpm>0) sound.putIfAbsent(e.artist,e)
            val age=(now-e.at).toDouble()/DAY
            val delta=abs(h-e.hour)
            val weight=0.24/(1+age/21)+(if(i<24 && age<0.125) 1.0/(1+i/6.0) else 0.0)+
                (if(min(delta,24-delta)<=2) 0.36/(1+age/14) else 0.0)
            val benefit=max(-0.22,e.like/4.0)*weight
            if(e.artist!=0) artists[e.artist]=(artists[e.artist]?:0.0)+benefit
            if(e.genre!=0) genres[e.genre]=(genres[e.genre]?:0.0)+benefit
            val prior=history.getOrNull(i+1)
            if(prior!=null && prior.artist==seedKey && seedKey!=0 && prior.like>0 && e.like>0 &&
                e.at-prior.at in 0..1800000L) links[e.artist]=(links[e.artist]?:0.0)+1.5
        }
        val recentIds=mutableMapOf<Int,Int>()
        val savedIds=mutableSetOf<Int>()
        fun accountSignal(song:Song,w:Double) {
            val a=key(song)
            if(a!=0) artists[a]=(artists[a]?:0.0)+w
            val g=genre(song)
            if(g!=0) genres[g]=(genres[g]?:0.0)+w*0.5
        }
        recent.take(100).forEachIndexed { i,song ->
            val id=song.videoId.hashCode()
            if(recentIds.putIfAbsent(id,i)==null) accountSignal(song,0.85/(1+i/16.0))
        }
        saved.take(100).forEachIndexed { i,song ->
            if(savedIds.add(song.videoId.hashCode())) accountSignal(song,1.3/(1+i/45.0))
        }
        val ref=seen[seed.videoId.hashCode()] ?: sound[seedKey]
        val style=genre(seed)
        data class Pick(val song:Song,val artist:Int,val score:Double,val fresh:Boolean)
        val pending=pool.mapIndexed { i,s ->
            val a=key(s)
            val id=s.videoId.hashCode()
            val last=seen[id]
            val g=genre(s)
            val f=last ?: sound[a]
            var sim=0.0
            if(ref!=null && f!=null) {
                if(ref.bpm*f.bpm>0) sim+=1.6-abs(ref.bpm-f.bpm).coerceAtMost(50)*0.05
                if(ref.color*f.color>0) sim+=1.0-min(1.7,abs(ref.color-f.color)/20.0)
                if(ref.energy*f.energy>0) sim+=0.8-min(1.4,abs(ln(ref.energy.toDouble()/f.energy)))
            }
            val penalty=if(last==null) 0.0 else (if(last.like<0) 18.0 else 7.0)/(1+(now-last.at)/21600000.0)
            val account=(if(id in savedIds) 1.5 else 0.0) -
                (if(last==null) recentIds[id]?.let { 5.0/(1+it/5.0) } ?: 0.0 else 0.0)
            val score=account -i*0.82 + ((artists[a]?:0.0)*2.3).coerceIn(-2.0,6.5) +
                (genres[g]?:0.0).coerceIn(-1.0,2.0)+(if(g!=0 && g==style) 2 else 0)+
                min(3.0,links[a]?:0.0)+min(2,(plays[id]?:0)/2)+sim-penalty
            Pick(s,a,score,last==null && a!=0 && a !in artists)
        }.toMutableList()
        val out=mutableListOf<Song>()
        var last=seedKey
        val count=mutableMapOf<Int,Int>()
        while(out.size<limit && pending.isNotEmpty()) {
            val pick=pending.maxByOrNull {
                val n=count[it.artist]?:0
                it.score-6.5*n-(if(it.artist!=0 && last==it.artist) 6 else 0)+
                    (if(it.fresh && n==0 && out.size%5==3) 4 else 0)
            } ?: break
            pending.remove(pick)
            out+=pick.song
            last=pick.artist
            if(last!=0) count[last]=(count[last]?:0)+1
        }
        return out
    }
}
''')
# Reuse only authenticated Connect sessions. Consent belongs to this pairing.
edit(d/'BitChordApplication.kt','        com.music.bitchord.connect.LanConnect.init(this)','''        com.music.bitchord.playback.LinkTaste.start(java.io.File(noBackupFilesDir, "link-radio-v2"))
        com.music.bitchord.connect.LanConnect.init(this)''')
with (d/'connect/ConnectProtocol.kt').open('a') as f:
 f.write('''
@Serializable
@kotlinx.serialization.SerialName("linkTasteV2")
internal data class LinkTasteFrame(
    val phase:String,
    val revision:String = "",
    val rows:String = ""
): ConnectMessage
''')
lan=d/'connect/LanConnect.kt'
edit(lan,'    fun forget(id: String) {','''    private val tastePrefs get() = app.getSharedPreferences("link-radio-peers-v2", Context.MODE_PRIVATE)
    private val _tasteTimes = MutableStateFlow<Map<String, Long>>(emptyMap())
    val tasteTimes = _tasteTimes.asStateFlow()
    fun sharesTaste(device: PairedDevice): Boolean =
        tastePrefs.getLong(device.id, -1L) == device.pairedAt
    fun setSharesTaste(device: PairedDevice, on: Boolean) {
        val edit = tastePrefs.edit()
        if (on) edit.putLong(device.id,device.pairedAt) else edit.remove(device.id)
        edit.apply()
        _tasteTimes.update { it - device.id }
    }
    private fun syncTaste(from:String, msg:LinkTasteFrame) {
        val peer = _paired.value.firstOrNull { it.id == from } ?: return
        val session = sessions[from] ?: return
        if (!sharesTaste(peer) || msg.phase !in listOf("probe","merge") || msg.rows.length>65536) return
        scope.launch {
            runCatching {
                if (sessions[from] !== session || !sharesTaste(peer)) return@launch
                val (rev,rows) = com.music.bitchord.playback.LinkTaste.exchange(
                    if (msg.phase=="merge") msg.rows else "")
                if (sessions[from] !== session || !sharesTaste(peer)) return@launch
                if (rev == msg.revision) {
                    session.send(LinkTasteFrame("ok",rev))
                    _tasteTimes.update { it + (from to System.currentTimeMillis()) }
                } else session.send(LinkTasteFrame("snapshot",rev,rows))
            }
        }
    }
    fun forget(id: String) {
        tastePrefs.edit().remove(id).apply()
        _tasteTimes.update { it - id }''')
edit(lan,'            is Ping -> sessions[from]?.send(Pong(message.at))','''            is LinkTasteFrame -> syncTaste(from, message)
            is Ping -> sessions[from]?.send(Pong(message.at))''')
edit(d/'ui/screens/ConnectSettings.kt',"    // The PC's addons",'''    var syncRadio by remember(device.id,device.pairedAt) { mutableStateOf(LanConnect.sharesTaste(device)) }
    val syncTimes by LanConnect.tasteTimes.collectAsStateWithLifecycle()
    val lastSync = syncTimes[device.id]
    fun setRadio(on:Boolean) {
        LanConnect.setSharesTaste(device,on)
        syncRadio=on
    }
    SettingsRow(
        icon = SfIcons.Wifi,
        title = "추천 취향 동기화",
        subtitle = when {
            !syncRadio -> "이 PC와 청취 기록 요약 공유 · 최근 90일, 최대 512건"
            lastSync==null -> "PC에서도 동기화를 켜세요 · 연결 대기 중"
            else -> "마지막 동기화 " + java.text.DateFormat.getDateTimeInstance(3,3).format(java.util.Date(lastSync))
        },
        trailing = { IosSwitch(checked = syncRadio, onCheckedChange = { setRadio(it) }) },
        onClick = { setRadio(!syncRadio) },
    )
    // The PC's addons''')
(d/'playback/LinkAccount.kt').write_text(r'''package com.music.bitchord.playback

import com.music.bitchord.data.YtMusicRepository
import com.music.bitchord.data.innertube.Innertube
import com.music.bitchord.data.model.Song
import com.music.bitchord.data.settings.AppSettings
import com.music.bitchord.data.webdav.WebDavConfig
import com.music.bitchord.data.Http
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.MutableStateFlow
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.MediaType.Companion.toMediaType
import java.util.concurrent.TimeUnit

internal object LinkAccount {
    private val scope=CoroutineScope(SupervisorJob()+Dispatchers.IO)
    private data class Snapshot(val identity:String, val at:Long, val recent:List<Song>, val saved:List<Song>)
    @Volatile private var cache:Snapshot?=null
    private var loading:Job?=null
    @Synchronized private fun refresh(id:String):Job {
        loading?.takeIf { it.isActive }?.let { return it }
        val job=scope.launch {
            runCatching {
                withTimeout(12000L) {
                    val saved=async { YtMusicRepository.browseSongs("FEmusic_liked_videos").getOrNull()?.songs }
                    val recent=YtMusicRepository.history().getOrNull()
                    val library=saved.await()
                    if(id==Innertube.identity && (recent!=null || library!=null))
                        cache=Snapshot(id,System.currentTimeMillis(),recent.orEmpty().take(100),library.orEmpty().take(100))
                }
            }
        }
        loading=job
        return job
    }
    suspend fun rank(pool:List<Song>,seed:Song,limit:Int):List<Song> {
        val id=Innertube.identity
        if(id==null) { cache=null; return LinkTaste.rank(pool,seed,limit) }
        val previous=cache?.takeIf { it.identity==id }
        if(previous==null || System.currentTimeMillis()-previous.at>120000L) {
            val job=refresh(id)
            if(previous==null) withTimeoutOrNull(450L) { job.join() }
        }
        val current=cache?.takeIf { it.identity==Innertube.identity && System.currentTimeMillis()-it.at in 0L..900000L }
        return LinkTaste.rank(pool,seed,limit,current?.recent.orEmpty(),current?.saved.orEmpty())
    }

    // Optional exact event sync. Reuse the user's existing HTTPS WebDAV folder
    // only after explicit opt-in to that folder and account. Never follow redirects.
    private lateinit var prefs:android.content.SharedPreferences
    val status=MutableStateFlow("사용 안 함")
    val enabled=MutableStateFlow(false)
    private var loop:Job?=null
    private fun target():String {
        val base=WebDavConfig.normalizeUrl(AppSettings.webdavUrl.value)
        val user=AppSettings.webdavUsername.value
        if(user.isBlank() || AppSettings.webdavPassword.value.isBlank() || !base.startsWith("https://")) return ""
        val uri=runCatching { java.net.URI(base) }.getOrNull() ?: return ""
        if(uri.host.isNullOrBlank() || uri.userInfo!=null || uri.query!=null || uri.fragment!=null) return ""
        return user+"\n"+base
    }
    fun start(context:android.content.Context){
        prefs=context.getSharedPreferences("link-cloud-profile",android.content.Context.MODE_PRIVATE)
        if(target().isNotEmpty() && prefs.getString("target","")==target()) setEnabled(true)
    }
    @Synchronized fun setEnabled(on:Boolean){
        val key=target()
        loop?.cancel()
        val ok=on && key.isNotEmpty()
        enabled.value=ok
        prefs.edit().putString("target",if(ok) key else "").apply()
        status.value=if(ok) "연결 중" else if(on) "먼저 HTTPS WebDAV 계정을 설정하세요" else "사용 안 함"
        if(!ok)return
        loop=scope.launch {
            while(isActive && key==target()){
                val result=runCatching { sync(key) }
                ensureActive()
                status.value=if(result.isSuccess) "동기화 완료 · "+java.text.DateFormat.getTimeInstance(3).format(java.util.Date())
                    else "연결·권한·ETag 확인 필요 · 자동 재시도"
                delay(60000L)
            }
            if(isActive) setEnabled(false)
        }
    }
    private val client by lazy { Http.transportClient.newBuilder()
        .followRedirects(false).followSslRedirects(false).callTimeout(15,TimeUnit.SECONDS).build() }
    private fun sync(key:String){
        val url=key.substringAfter("\n")+"/bitchord-link-taste-v2.txt"
        val auth=WebDavConfig.basicAuthHeader(key.substringBefore("\n"),AppSettings.webdavPassword.value) ?: error("auth")
        fun request()=Request.Builder().url(url).header("Authorization",auth).header("Cache-Control","no-cache")
        val magic="BitChord-Link-2\n"
        var tag:String?=null
        check(key==target() && enabled.value)
        val remote=client.newCall(request().build()).execute().use { r ->
            if(r.code==404) "" else {
                check(r.code==200)
                tag=r.header("ETag")?.takeIf { it.startsWith('"') && it.endsWith('"') } ?: error("etag")
                val body=r.body ?: error("empty")
                check(!body.source().request(65537L))
                val text=body.string()
                require(text.startsWith(magic))
                text.removePrefix(magic)
            }
        }
        check(key==target() && enabled.value)
        val merged=LinkTaste.exchange(remote).second
        if(merged==remote)return
        val put=request().put((magic+merged).toRequestBody("text/plain; charset=utf-8".toMediaType()))
        if(tag==null) put.header("If-None-Match","*") else put.header("If-Match",tag!!)
        check(key==target() && enabled.value)
        client.newCall(put.build()).execute().use { check(it.code in listOf(200,201,204)) }
    }
}
''')

edit(d/'BitChordApplication.kt','        AppSettings.init(this, authStore)','''        AppSettings.init(this, authStore)
        com.music.bitchord.playback.LinkAccount.start(this)''')
edit(d/'ui/screens/ConnectSettings.kt','        SettingsPageTitle(stringResource(R.string.connect_to_pc))','''        SettingsPageTitle(stringResource(R.string.connect_to_pc))
        val cloud=com.music.bitchord.playback.LinkAccount
        val cloudOn by cloud.enabled.collectAsStateWithLifecycle()
        val cloudStatus by cloud.status.collectAsStateWithLifecycle()
        SettingsGroup {
            SettingsRow(icon=SfIcons.Wifi, title="YouTube Music 계정 추천",
                subtitle="같은 계정의 최근 재생과 보관함을 라디오에 자동 반영합니다.")
            RowDivider()
            SettingsRow(icon=SfIcons.Wifi, title="상세 기록 동기화 · WebDAV",
                subtitle=cloudStatus+" · 선택 사항. 설정한 비공개 음악 폴더에 최근 512건의 청취 요약을 저장합니다.",
                trailing={ IosSwitch(checked=cloudOn,onCheckedChange={cloud.setEnabled(it)}) },
                onClick={cloud.setEnabled(!cloudOn)})
        }''')

# Playback startup: keep the original quality, transport and media validation.
policy=s/'innertube/StartupBackoff.kt'
policy.write_text('''package com.music.bitchord.data.innertube

/** Only speculative work is paused. A tap always takes the normal playback path. */
internal class StartupBackoff(private val now: () -> Long) {
    private val blocked = linkedMapOf<String, Long>()
    @Synchronized fun pause(id: String) {
        blocked.remove(id)
        if (blocked.size >= 64) blocked.remove(blocked.keys.first())
        blocked[id] = now() + 30_000L
    }
    @Synchronized fun allowed(id: String): Boolean {
        val until = blocked[id] ?: return true
        if (now() < until) return false
        blocked.remove(id)
        return true
    }
    @Synchronized fun success(id: String) { blocked.remove(id) }
    @Synchronized fun clear() { blocked.clear() }
    fun challenge(error: Throwable, matches: (Throwable) -> Boolean): Boolean =
        generateSequence(error) { it.cause }.take(8).any(matches)
}
''')
p=s/'innertube/StreamResolver.kt'
edit(p,'    fun forgetResolved() {','''    private val startupBackoff = StartupBackoff { MonotonicClock.nowMs() }
    fun canPreload(id: String) = startupBackoff.allowed(id)
    fun resolvingOther(id: String) = inFlight.keys.any { it != id }

    fun forgetResolved() {
        startupBackoff.clear()''')
edit(p,'        InnerTubeXResolver.onSessionChanged()', '''        InnerTubeXResolver.onSessionChanged()
        forgetResolved()''')
edit(p,'                // A verdict about the content, not about this minute.', '''                if (startupBackoff.challenge(e) {
                    it is org.schabi.newpipe.extractor.exceptions.SignInConfirmNotBotException ||
                        it is ReCaptchaException
                }) {
                    startupBackoff.pause(videoId)
                    TrackLog.w(TAG, "Authentication required, ending extractor retries for $videoId")
                    throw e
                }
                // A verdict about the content, not about this minute.''')
edit(p,'        remember(videoId, stream.url)\n','')
edit(p,'            resolveUncached(videoId)\n','''            val session = InnerTubeXResolver.sessionGeneration.value
            resolveUncached(videoId).also { resolved ->
                // Publish before releasing the shared deferred, once per walk.
                if (session == InnerTubeXResolver.sessionGeneration.value) {
                    startupBackoff.success(videoId)
                    remember(videoId, resolved.url)
                }
            }
''')
edit(p,'        routeMemory.forgetInnerTube(videoId)\n        recent.remove(videoId)','''        val entry = recent[videoId]
        if (entry == null || (entry.url == url && recent.remove(videoId, entry))) {
            routeMemory.forgetInnerTube(videoId)
        }''')
edit(p,'                    TrackLog.w(\n                        TAG,\n                        "probe $verdict:', '''                    val routeType = runCatching {
                        com.music.bitchord.data.proxy.ProxyRouter.proxyFor(response.request.url.toUri()).type().name
                    }.getOrDefault("UNKNOWN")
                    TrackLog.w(
                        TAG,
                        "configuredRoute=$routeType sessionPresent=${!Innertube.cookie.isNullOrBlank()} probe $verdict:''')
p=d/'playback/AudioCache.kt'
edit(p,'                        fetch(next, 0, PRELOAD_BYTES)','''                        if (warmed == null && !StreamResolver.canPreload(next)) return@launch
                        fetch(next, 0, PRELOAD_BYTES)''')
edit(p,'                        fetchWhole(next)','''                        if (warmed != null || StreamResolver.canPreload(next)) fetchWhole(next)''')
edit(p,'                    for (id in videoIds.take(QUEUE_LOOKAHEAD + 1).let { if (cacheBytes) it.drop(1) else it }) {','''                    val candidates = videoIds.take(QUEUE_LOOKAHEAD + 1).distinct()
                    for (id in if (cacheBytes) candidates.drop(1) else candidates) {
                        if (!StreamResolver.canPreload(id)) continue
                        // Give the immediate next track priority over distant lookahead.
                        if (id != next && StreamResolver.resolvingOther(id)) {
                            delay(QUEUE_RESOLVE_STAGGER_MS)
                            if (StreamResolver.resolvingOther(id) || !StreamResolver.canPreload(id)) continue
                        }''')
p=P('shared/src/jvmTest/kotlin/com/music/bitchord/data/innertube/PlaybackRouteMemoryTest.kt')
edit(p,'class PlaybackRouteMemoryTest {','''class PlaybackRouteMemoryTest {
    @Test fun boundedSpeculationPause() {
        var t = 0L
        val b = StartupBackoff { t }
        b.pause("x")
        assertTrue(b.allowed("y"))
        t = 29999L
        assertFalse(b.allowed("x"))
        t++
        assertTrue(b.allowed("x"))
        b.pause("x")
        b.success("x")
        assertTrue(b.allowed("x"))
        repeat(65) { b.pause(it.toString()) }
        assertTrue(b.allowed("0"))
        assertFalse(b.allowed("64"))
        b.clear()
        assertTrue(b.allowed("64"))
    }

    @Test fun wrappedChallengeIsDistinctFromTransientIo() {
        val b = StartupBackoff { 0L }
        val challenge = Exception()
        assertTrue(b.challenge(java.io.IOException(challenge)) { it === challenge })
        assertFalse(b.challenge(java.net.SocketTimeoutException()) { it === challenge })
    }
''')

# Bound the scheduling window for simultaneous lossless candidates.
edit(d/'data/sources/SourceResolver.kt','                // Anything that crossed the line while that one was being waited\n                // on is already sitting there. Folding those in costs no time at\n                // all and is what lets rank break a tie between two sources that\n                // both answered quickly.\n','''                // Give near-simultaneous Lossless candidates a single short
                // scheduling window. No wait on a miss, a sole source or a
                // deadline-bound call.
                if (request == StreamRequest.Lossless && !waitForAll && until == null &&
                    running.size > 1 && first.await().second != null &&
                    running.none { it !== first && it.isCompleted }
                ) {
                    withTimeoutOrNull(8L) {
                        select<Unit> {
                            running.filter { it !== first }.forEach { other ->
                                other.onAwait { Unit }
                            }
                        }
                    }
                }
''')

# Validate fallback media, overlap work only after a refused current-track probe.
p=s/'innertube/StreamResolver.kt'
edit(p,'    fun canPreload(id: String) = startupBackoff.allowed(id)', '''    @Volatile private var playingId: String? = null
    fun selectPlayback(id: String?) { playingId = id }
    private val racing = java.util.concurrent.atomic.AtomicBoolean()
    fun canPreload(id: String): Boolean {
        val active = playingId
        return startupBackoff.allowed(id) &&
            (active == null || active == id || !inFlight.containsKey(active))
    }''')
edit(p,'        playRefusedUpload: Boolean = false,','''        playRefusedUpload: Boolean = false,
        refused: (() -> Unit)? = null,''')
edit(p,'                skip += found.profileId','''                if (verdict == Probe.REFUSED) refused?.invoke()
                skip += found.profileId''')
edit(p,'    ): Stream? {\n        val known = UploadedTracks.contains(videoId)','''        refused: (() -> Unit)? = null,
    ): Stream? {
        val known = UploadedTracks.contains(videoId)''')
edit(p,'        return innerTubeXStream(videoId, maxKbps, requireM4a)\n','''        return innerTubeXStream(videoId, maxKbps, requireM4a, refused = refused)
''')
t=p.read_text()
i=t.index('            timed("$videoId InnerTubeX")')
j=t.index('        } catch (e: CancellationException)',i)
p.write_text(t[:i]+'''            playbackStream(videoId)
'''+t[j:])
edit(p,'    private suspend fun resolveUncached(videoId: String): Stream {','''    private class RangeDenied : IOException("Media range refused")
    private suspend fun checkedFallback(id: String): Stream {
        val stream = timed("$id newPipeStream") { newPipeStream(id, ::pickForQuality) }
        val uri = stream.url.toHttpUrlOrNull() ?: return stream
        if (!uri.host.endsWith(".googlevideo.com") || isLiveUrl(stream.url)) return stream
        val check = timed("$id fallback range") {
            runInterruptible(Dispatchers.IO) { probe(stream.url) }
        }
        if (check == Probe.REFUSED) {
            startupBackoff.pause(id)
            throw RangeDenied()
        }
        // Keep existing handling for transient probe failure and small files.
        return stream
    }

    private suspend fun playbackStream(id: String): Stream {
        val refusal = kotlinx.coroutines.CompletableDeferred<Unit>()
        suspend fun primary(): Stream? {
            val found = timed("$id InnerTubeX") {
                innerTubeXStreamAllowingUploads(id, refused = { refusal.complete(Unit) })
            } ?: return null
            return if (isLiveUrl(found.url)) liveHlsStream(id) ?: found else found
        }
        suspend fun fallback(): Stream = try {
            checkedFallback(id)
        } catch (e: RangeDenied) {
            // One new, probed primary candidate before returning to service recovery.
            if (playingId != id) throw e
            innerTubeXStream(id, escalateToUpload = false) ?: throw e
        }
        if (playingId != id || premiumAudio() || UploadedTracks.contains(id)) {
            primary()?.let { return it }
            if (playingId != id && !canPreload(id)) throw IOException("Deferred background resolution")
            return fallback()
        }
        val first = resolverScope.async(TrackLog.about(id)) { primary() }
        var second: Deferred<Result<Stream>>? = null
        try {
            val refused = select<Boolean> {
                first.onJoin { false }
                refusal.onAwait { true }
            }
            if (!refused || first.isCompleted || playingId != id || extractionGate.isLocked ||
                !racing.compareAndSet(false, true)) return first.await() ?: fallback()
            val other = resolverScope.async(TrackLog.about(id)) {
                try { Result.success(checkedFallback(id)) }
                catch (e: CancellationException) { throw e }
                catch (e: Exception) { Result.failure<Stream>(e) }
            }
            other.invokeOnCompletion { racing.set(false) }
            second = other
            val primaryFirst = select<Boolean> {
                first.onJoin { true }
                other.onJoin { false }
            }
            if (primaryFirst) first.await()?.let { return it }
            val result = other.await()
            result.getOrNull()?.let { return it }
            first.await()?.let { return it }
            if (result.exceptionOrNull() is RangeDenied && playingId == id) {
                innerTubeXStream(id, escalateToUpload = false)?.let { return it }
            }
            return result.getOrThrow()
        } finally {
            first.cancel()
            second?.cancel()
        }
    }

    fun ownerOf(url: String): String? = recent.entries.firstOrNull { it.value.url == url }?.key

    suspend fun renewRange(id: String, old: String): String? {
        if (playingId != id || UploadedTracks.contains(id)) return null
        val generation = InnerTubeXResolver.sessionGeneration.value
        val fresh = innerTubeXStream(id, escalateToUpload = false)?.url ?: return null
        if (generation != InnerTubeXResolver.sessionGeneration.value || playingId != id ||
            !RangeIdentity.same(old, fresh)) return null
        return fresh
    }

    private suspend fun resolveUncached(videoId: String): Stream {''')
(s/'innertube/RangeIdentity.kt').write_text('''package com.music.bitchord.data.innertube

import okhttp3.HttpUrl.Companion.toHttpUrlOrNull

internal object RangeIdentity {
    fun same(old: String, fresh: String): Boolean {
        if (old == fresh) return false
        val a = old.toHttpUrlOrNull() ?: return false
        val b = fresh.toHttpUrlOrNull() ?: return false
        if (listOf(a, b).any { !it.isHttps || !it.host.endsWith(".googlevideo.com") ||
                it.encodedPath != "/videoplayback" }) return false
        return a.queryParameter("mime")?.startsWith("audio/") == true &&
            listOf("id", "itag", "clen", "lmt", "mime").all { key ->
                val v = a.queryParameterValues(key)
                v.size == 1 && !v.first().isNullOrBlank() && v == b.queryParameterValues(key)
            }
    }
}
''')
p=d/'playback/PlaybackService.kt'
edit(p,'        TrackLog.d(\n            "BitChord",\n            "TIMING track selected:', '''        StreamResolver.selectPlayback(mediaItem?.localConfiguration?.uri?.getQueryParameter("v") ?: mediaItem?.mediaId)
        TrackLog.d(
            "BitChord",
            "TIMING track selected:'''.replace('mediaItem?.localConfiguration?.uri?.getQueryParameter("v")','mediaItem?.localConfiguration?.uri?.takeIf { it.isHierarchical }?.getQueryParameter("v")'))
edit(p,'            if (loadErrorInfo.exception is ManifestSourceRequired', '''            if (generateSequence<Throwable>(loadErrorInfo.exception) { it.cause }.take(8)
                    .any { it is ChunkedDataSource.RefusedRange }) return C.TIME_UNSET
            if (loadErrorInfo.exception is ManifestSourceRequired''')
p=d/'playback/ChunkedDataSource.kt'
edit(p,'    private var baseSpec: DataSpec? = null','''    class RefusedRange(cause: Throwable) : java.io.IOException("Audio range refused", cause)
    private var renewed = false
    private var baseSpec: DataSpec? = null''')
edit(p,'        baseSpec = dataSpec','''        renewed = false
        baseSpec = dataSpec''')
edit(p,'            upstream.open(spec)\n        } catch (e: Exception) {','''            upstream.open(spec)
        } catch (e: Exception) {
            if (e is HttpDataSource.InvalidResponseCodeException && e.responseCode == 403 &&
                position > 0 && spec.uri.host?.endsWith(".googlevideo.com") == true &&
                spec.uri.getQueryParameter("mime")?.startsWith("audio/") == true) {
                val old = spec.uri.toString()
                val owner = StreamResolver.ownerOf(old)
                report(spec, e)
                try { upstream.close() } catch (_: java.io.IOException) {}
                if (!renewed && owner != null) {
                    renewed = true
                    val replacement = try {
                        kotlinx.coroutines.runBlocking {
                            kotlinx.coroutines.withTimeoutOrNull(3500L) {
                                StreamResolver.renewRange(owner, old)
                            }
                        }
                    } catch (_: InterruptedException) {
                        Thread.currentThread().interrupt()
                        throw InterruptedIOException()
                    } catch (_: Exception) { null }
                    if (replacement != null) {
                        baseSpec = requireNotNull(baseSpec).buildUpon().setUri(Uri.parse(replacement))
                            .setHttpRequestHeaders(StreamResolver.mediaHeadersFor(replacement)).build()
                        rangeBytes = minOf(chunkBytes, PlayerClient.rangeBytesFor(replacement))
                        TrackLog.d(TAG, "Retrying verified audio range at $position")
                        return openChunk()
                    }
                }
                throw RefusedRange(e)
            }''')
p=P('shared/src/jvmTest/kotlin/com/music/bitchord/data/innertube/PlaybackRouteMemoryTest.kt')
edit(p,'class PlaybackRouteMemoryTest {','''class PlaybackRouteMemoryTest {
    @Test fun rangeRenewalRequiresTheSameRendition() {
        val old = "https://a.googlevideo.com/videoplayback?id=AB&itag=251&clen=2563997&lmt=10&mime=audio%2Fwebm&sig=old"
        val fresh = old.replace("sig=old", "sig=new")
        assertTrue(RangeIdentity.same(old, fresh))
        assertFalse(RangeIdentity.same(old, old))
        assertFalse(RangeIdentity.same(old, fresh + "&id=AB"))
        for (field in listOf("id=AB","itag=251","clen=2563997","lmt=10","mime=audio","https","googlevideo.com")) {
            assertFalse(RangeIdentity.same(old, fresh.replace(field, "changed")))
        }
    }
''')

# Route- and account-scoped playback, bounded prefetch, privacy.
p=s/'innertube/StreamResolver.kt'
edit(p,'    private val inFlight = ConcurrentHashMap<String, Deferred<Stream>>()','''    private data class ScopeStamp(val session: Int, val route: String, val ceiling: Int, val premium: Boolean, val epoch: Long)
    private data class Flight(val id: String, val stamp: ScopeStamp)
    private val epoch = java.util.concurrent.atomic.AtomicLong()
    private fun stamp() = ScopeStamp(InnerTubeXResolver.sessionGeneration.value,
        YouTubeAddressFamily.networkKey(), maxKbps(), premiumAudio(), epoch.get())
    private val inFlight = ConcurrentHashMap<Flight, Deferred<Stream>>()''')
edit(p,'!inFlight.containsKey(active)','inFlight.keys.none { it.id == active }')
edit(p,'inFlight.keys.any { it != id }','inFlight.keys.any { it.id != id }')
edit(p,'    fun forgetResolved() {','''    fun forgetResolved() {
        epoch.incrementAndGet()''')
edit(p,'private class Resolved(val url: String, val at: Long)','private class Resolved(val url: String, val at: Long, val scope: ScopeStamp)')
edit(p,'?.takeIf { MonotonicClock.nowMs() - it.at < URL_TTL_MS }','?.takeIf { it.scope == stamp() && MonotonicClock.nowMs() - it.at < URL_TTL_MS }')
edit(p,'        inFlight[videoId]?.let { return it.await() }','''        val key = Flight(videoId, stamp())
        inFlight[key]?.let { return it.await() }''')
edit(p,'            val session = InnerTubeXResolver.sessionGeneration.value\n            resolveUncached','            resolveUncached')
edit(p,'if (session == InnerTubeXResolver.sessionGeneration.value) {','if (key.stamp == stamp()) {')
edit(p,'remember(videoId, resolved.url)','remember(videoId, resolved.url, key.stamp)')
edit(p,'inFlight.putIfAbsent(videoId, walk)','inFlight.putIfAbsent(key, walk)')
edit(p,'walk.invokeOnCompletion { inFlight.remove(videoId, walk) }','walk.invokeOnCompletion { inFlight.remove(key, walk) }')
edit(p,'private fun remember(videoId: String, url: String)','private fun remember(videoId: String, url: String, scope: ScopeStamp)')
edit(p,'Resolved(url, MonotonicClock.nowMs())','Resolved(url, MonotonicClock.nowMs(), scope)')
edit(p,'fun ownerOf(url: String): String? = recent.entries.firstOrNull { it.value.url == url }?.key','''fun ownerOf(url: String): String? = recent.entries.firstOrNull { it.value.url == url && it.value.scope == stamp() }?.key

    class Renewal internal constructor(val url: String, private val onOpened: () -> Unit) { fun commit() = onOpened() }
    private val recovering = java.util.concurrent.atomic.AtomicInteger()
    fun recoveringAudio(): Boolean = recovering.get() > 0''')
edit(p,'suspend fun renewRange(id: String, old: String): String? {','suspend fun renewRange(id: String, old: String): Renewal? {')
edit(p,'''        val generation = InnerTubeXResolver.sessionGeneration.value
        val fresh = innerTubeXStream(id, escalateToUpload = false)?.url ?: return null
        if (generation != InnerTubeXResolver.sessionGeneration.value || playingId != id ||
            !RangeIdentity.same(old, fresh)) return null
        return fresh''','''        val generation = stamp()
        recovering.incrementAndGet()
        val fresh = try {
            timed("$id range renewal") { innerTubeXStream(id, escalateToUpload = false) }?.url ?: return null
        } finally { recovering.decrementAndGet() }
        if (generation != stamp() || playingId != id || !RangeIdentity.same(old, fresh)) return null
        return Renewal(fresh) {
            if (generation == stamp() && playingId == id) {
                recent.putIfAbsent(id, Resolved(fresh, MonotonicClock.nowMs(), generation))
            }
        }''')
edit(p,'return startupBackoff.allowed(id) &&','return !recoveringAudio() && startupBackoff.allowed(id) &&')
edit(p,'    ): Stream = extractionGate.withLock {\n        withContext(Dispatchers.IO) {\n            val waited','''    ): Stream {
        val queued = MonotonicClock.nowMs()
        if (videoId != playingId) {
            for (i in 0 until 12) {
                if (playingId == videoId || (!recoveringAudio() && inFlight.keys.none { it.id == playingId })) break
                delay(100L)
            }
        }
        return extractionGate.withLock {
        withContext(Dispatchers.IO) {
            TrackLog.d(TAG, "TIMING $videoId extractor wait: ${MonotonicClock.nowMs()-queued}ms")
            val waited''')
edit(p,'    /** What a picture NewPipe found','    }\n\n    /** What a picture NewPipe found')
edit(p,'            extractor.fetchPage()\n            val candidates = extractor.audioStreams','''            runInterruptible { extractor.fetchPage() }
            val candidates = extractor.audioStreams''')
edit(p,'                    response.code in REFUSAL_CODES -> Probe.REFUSED','''                    response.code in REFUSAL_CODES || response.code == 416 -> Probe.REFUSED
                    response.code == 206 && !RangeIdentity.validRange(response.header("Content-Range"),start,length) -> Probe.REFUSED''')
edit(p,'response.code !in 200..299 && response.code != 416','response.code !in 200..299')
edit(p,'${request.httpMethod()} ${request.url()}','${request.httpMethod()} ${request.url().substringBefore(\'?\')}',-1)
edit(s/'innertube/RangeIdentity.kt','internal object RangeIdentity {','''internal object RangeIdentity {
    // Missing headers are inconclusive. Reject contradictory offsets and lengths.
    fun validRange(header: String?, start: Long, size: Long?): Boolean {
        if (header == null) return true
        val value = header.trim()
        if (!value.startsWith("bytes ", ignoreCase=true)) return false
        val first = value.substringAfter(' ').substringBefore('-').toLongOrNull() ?: return false
        val last = value.substringAfter('-').substringBefore('/').toLongOrNull() ?: return false
        val total = value.substringAfter('/', "")
        if (first != start || last < first || (size != null && last >= size)) return false
        if (total == "*") return true
        val count = total.toLongOrNull() ?: return false
        return count > last && (size == null || count == size)
    }
''')
p=d/'playback/ChunkedDataSource.kt'
edit(p,'Uri.parse(replacement)','Uri.parse(replacement.url)')
edit(p,'mediaHeadersFor(replacement)','mediaHeadersFor(replacement.url)')
edit(p,'rangeBytesFor(replacement)','rangeBytesFor(replacement.url)')
edit(p,'                        return openChunk()','''                        openChunk()
                        replacement.commit()
                        return''')
p=d/'playback/AudioCache.kt'
edit(p,'    fun prefetchQueue(upcoming: List<Upcoming>) {','''    private suspend fun awaitPreload(id: String): Boolean {
        // Queue changes cancel this coroutine. Recheck after a tap or a temporary refusal.
        var wait = 200L
        repeat(22) {
            if (StreamResolver.canPreload(id)) return true
            delay(wait)
            wait = (wait * 2).coerceAtMost(2000L)
        }
        return StreamResolver.canPreload(id)
    }
    fun prefetchQueue(upcoming: List<Upcoming>) {''')
edit(p,'if (warmed == null && !StreamResolver.canPreload(next)) return@launch\n                        fetch(next, 0, PRELOAD_BYTES)','''if (!awaitPreload(next)) return@launch
                        val limited = AppSettings.meteredConnection.value != false
                        fetch(next, 0, if (limited) PRELOAD_BYTES / 4 else PRELOAD_BYTES)''')
edit(p,'if (warmed != null || StreamResolver.canPreload(next)) fetchWhole(next)','''if (AppSettings.meteredConnection.value == false && awaitPreload(next)) fetchWhole(next)''')
edit(p,'if (!StreamResolver.canPreload(id)) continue','if (!awaitPreload(id)) continue')
edit(p,'            if (pendingQueue.firstOrNull() != videoId) {','''            if (AppSettings.meteredConnection.value != false || !awaitPreload(videoId)) return
            if (pendingQueue.firstOrNull() != videoId) {''')
edit(p,'        while (position < total) {\n            // Checked per chunk','''        while (position < total) {
            if (AppSettings.meteredConnection.value != false || !StreamResolver.canPreload(videoId)) return false
            // Checked per chunk''')
edit(d/'data/innertube/potoken/PoTokenWebView.kt','"botguardResponse: $botguardResponse"','"Botguard response received"')
edit(s/'TrackLog.kt','private val REDACTIONS = listOf(',r'''private val REDACTIONS = listOf(
    Regex("""(?i)((?:botguardResponse|integrityToken|poToken|proxy-authorization|x-goog-visitor-id)\s*[:=]\s*)[^\r\n]+"""),
    Regex("""(?i)([?&](?:expire|ip|ei|spc|sparams|visitorData|cpn|t)=)[^&\s]+"""),''')
edit(d/'proxy/AppWireGuard.kt','            NativeTunnel.validate(profile)','''            // Native Start parses and validates this exact profile before opening a tunnel.
            // Import-time validation is retained.''')
p=d/'playback/LinkAccount.kt'
edit(p,'    private var loading:Job?=null','''    private var loading:Job?=null
    private var owner:String?=null
    @Synchronized fun sessionChanged(store:com.music.bitchord.auth.AuthStore) {
        loading?.cancel()
        loading=null
        owner=null
        cache=null
        selectProfile(store)
    }
    private lateinit var folder:java.io.File
    private fun selectProfile(store:com.music.bitchord.auth.AuthStore) {
        val name=listOf(store.activeAccountId.orEmpty(),store.activeProfileId.orEmpty()).joinToString("|")
        val key=java.security.MessageDigest.getInstance("SHA-256").digest(name.toByteArray())
            .joinToString("") { "%02x".format(it) }
        val legacy=prefs.getString("radioOwner",null)
        if(legacy==null) prefs.edit().putString("radioOwner",key).apply()
        val fileName=if(legacy==null || legacy==key) "link-radio-v2" else "link-radio-v2-"+key
        LinkTaste.start(java.io.File(folder,fileName))
    }''')
edit(p,'        loading?.takeIf { it.isActive }?.let { return it }','''        if(owner==id) loading?.takeIf { it.isActive }?.let { return it }
        loading?.cancel()
        owner=id''')
edit(p,'        val current=cache?.takeIf { it.identity==Innertube.identity','''        if (id != Innertube.identity) return pool.take(limit)
        val current=cache?.takeIf { it.identity==id''')
edit(p,'fun start(context:android.content.Context){','fun start(context:android.content.Context,store:com.music.bitchord.auth.AuthStore){')
edit(p,'        if(target().isNotEmpty()', '''        folder=context.noBackupFilesDir
        selectProfile(store)
        if(target().isNotEmpty()''')
edit(p,'            while(isActive && key==target()){','''            var failures=0
            while(isActive && key==target()){''')
edit(p,'                delay(60000L)','''                failures=if(result.isSuccess) 0 else (failures+1).coerceAtMost(4)
                delay(60_000L * (1L shl failures))''')
edit(p,'        val url=key.substringAfter','''        val profile=LinkTaste.profile()
        val url=key.substringAfter''')
edit(p,'        val merged=LinkTaste.exchange(remote).second','        val merged=LinkTaste.exchange(remote,profile).second')
edit(p,'        client.newCall(put.build())','        check(profile==LinkTaste.profile())\n        client.newCall(put.build())')
edit(d/'BitChordApplication.kt','        com.music.bitchord.playback.LinkTaste.start(java.io.File(noBackupFilesDir, "link-radio-v2"))','')
edit(d/'BitChordApplication.kt','LinkAccount.start(this)','LinkAccount.start(this,authStore)')
edit(d/'ui/MainViewModel.kt','StreamResolver.onSessionChanged()','StreamResolver.onSessionChanged()\n        com.music.bitchord.playback.LinkAccount.sessionChanged(authStore)',-1)
p=d/'playback/LinkTaste.kt'
edit(p,'private val log = mutableListOf<Event>()','private var log = mutableListOf<Event>()')
edit(p,'        if (file!=null) return\n        file=path','''        if (file==path) return
        file=path
        pulse=LinkPulse()
        val destination=mutableListOf<Event>()
        log=destination''')
edit(p,'log.addAll(rows.take(512-log.size))','destination.addAll(rows.take(512-destination.size))')
edit(p,'        file?.let { path -> io.execute {','''        val source=log
        file?.let { path -> io.execute {''')
edit(p,'val copy=synchronized(this) { log.toList() }','val copy=synchronized(this) { source.toList() }')
edit(p,'    fun exchange(rows:String): Pair<String,String> {','''    @Synchronized fun profile(): File? = file
    fun exchange(rows:String, expected:File?=profile()): Pair<String,String> {''')
edit(p,'        val merged=synchronized(this) {','''        val merged=synchronized(this) {
            check(file==expected)''')
edit(p,'"クラシック")','"クラシック","ボカロ","ボーカロイド","アニソン","シティポップ","ジャズ","ロック","バラード","ピアノ","アコースティック")')
edit(p,'        return styles.firstOrNull { text.contains(it) }?.replace("-","")?.hashCode() ?: 0','''        val style=styles.firstOrNull { text.contains(it) } ?: return 0
        return when(style) {
            "ボカロ","ボーカロイド" -> "vocaloid"
            "ジャズ","재즈" -> "jazz"
            "ロック" -> "rock"
            "バラード","발라드" -> "ballad"
            "ピアノ" -> "piano"
            "アコースティック" -> "acoustic"
            else -> style.replace("-","")
        }.hashCode()''')
p=d/'playback/PlaybackService.kt'
edit(p,'        LinkTaste.start(java.io.File(noBackupFilesDir, "link-radio-v2"))','')
edit(p,'        private fun linkClock(','''        private var failedListen:String?=null
        private fun linkClock(''')
edit(p,'        override fun onPlayerError(error: PlaybackException) {','''        override fun onPlayerError(error: PlaybackException) {
            failedListen=player?.currentMediaItem?.mediaId''')
edit(p,'                    LinkTaste.observe(it.toSong(), completed, heard, trackAnalyzer.analysisFor(it.mediaId).bpm, sample)','''                    if (failedListen != it.mediaId || completed) {
                        LinkTaste.observe(it.toSong(), completed, heard, trackAnalyzer.analysisFor(it.mediaId).bpm, sample)
                    }
                    failedListen=null''')
p=P('shared/src/jvmTest/kotlin/com/music/bitchord/data/innertube/PlaybackRouteMemoryTest.kt')
edit(p,'class PlaybackRouteMemoryTest {','''class PlaybackRouteMemoryTest {
    @Test fun verifyOffsetAndLength() {
        assertTrue(RangeIdentity.validRange("bytes 1048576-2097151/2563997",1048576L,2563997L))
        assertFalse(RangeIdentity.validRange("bytes 0-1048575/2563997",1048576L,2563997L))
        assertFalse(RangeIdentity.validRange("bytes 1048576-2097151/2563998",1048576L,2563997L))
        assertFalse(RangeIdentity.validRange("bytes 100-10/200",100L,200L))
    }
    @Test fun hideIntegrityMaterial() {
        for (key in listOf("botguardResponse","integrityToken","poToken","Proxy-Authorization")) {
            assertFalse(com.music.bitchord.data.redactSensitive("$key: synthetic-value").contains("synthetic-value"))
        }
    }
''')
# Keep the existing WebDAV file for the original owner. Other profiles must
# never merge device-local training into the owner's pre-existing WebDAV file.
p=d/'playback/LinkAccount.kt'
edit(p,'        val url=key.substringAfter("\\n")+"/bitchord-link-taste-v2.txt"','''        val suffix=profile?.name?.removePrefix("link-radio-v2").orEmpty()
        val url=key.substringAfter("\\n")+"/bitchord-link-taste-v2"+suffix+".txt"''')
p=s/'innertube/StreamResolver.kt'
edit(p,'                recent.putIfAbsent(id, Resolved(fresh, MonotonicClock.nowMs(), generation))','''                val cached=recent[id]
                if (cached != null && cached.scope != generation) recent.remove(id,cached)
                if (recent.size < MAX_REMEMBERED) recent.putIfAbsent(id, Resolved(fresh, MonotonicClock.nowMs(), generation))''')
t=p.read_text()
start=t.index('        withContext(Dispatchers.IO) {', t.index('        return extractionGate.withLock {', t.index('    private suspend fun extractStream(')))
end=t.index('    /** What a picture NewPipe found',start)
block=t[start:end].rstrip()
assert block.endswith('    }\n\n    }')
block=block[:-len('    }\n\n    }')].rstrip()
p.write_text(t[:start]+'\n'.join('    '+line for line in block.splitlines())+'\n        }\n    }\n\n'+t[end:])

# Apply the multi-profile patch after the upstream Link integration.
import subprocess
subprocess.run(['git', 'apply', str(old / 'multi-server.patch')], check=True)

# Adaptive routing and playback latency improvements.
patch="diff --git a/app/src/main/java/com/music/bitchord/playback/AudioCache.kt b/app/src/main/java/com/music/bitchord/playback/AudioCache.kt\nindex 38dc9b2..e56e695 100644\n--- a/app/src/main/java/com/music/bitchord/playback/AudioCache.kt\n+++ b/app/src/main/java/com/music/bitchord/playback/AudioCache.kt\n@@ -163,7 +163,8 @@ object AudioCache {\n      * skips into a single fetch of wherever the listener lands, and leaves the\n      * player's opening burst holding the cache entry alone — see [fetchWhole].\n      */\n-    private const val PREFETCH_DELAY_MS = 2_000L\n+    private val PREFETCH_DELAY_MS: Long get() =\n+        if(com.music.bitchord.proxy.AppWireGuard.isReady && AppSettings.meteredConnection.value==false) 800L else 2000L\n \n     /** How long to leave the player alone with an entry before trying again. */\n     private const val RETRY_DELAY_MS = 5_000L\n@@ -1477,6 +1478,25 @@ object AudioCache {\n                 // and the pin would then stream the substitute after it. That\n                 // track's way up is the second look — see [heldByYouTube].\n                 val youTubeFilled = heldByYouTube(cacheKeyOf(Uri.parse(\"bitchord://watch?v=$next\")))\n+                // Give the preferred source first chance. Overlap a slow lookup\n+                // with URL-only work. Never write competing bytes into the cache.\n+                val linkWarm = com.music.bitchord.proxy.AppWireGuard.isReady &&\n+                    AppSettings.meteredConnection.value == false\n+                val earlyUrl = if (linkWarm && !com.music.bitchord.proxy.ServerPool.conserve()) launch(TrackLog.about(next)) early@{\n+                    delay(350L)\n+                    if (AppSettings.meteredConnection.value != false ||\n+                        StreamResolver.foreground(next) || !StreamResolver.canPreload(next) ||\n+                        StreamResolver.prepared(next)) return@early\n+                    val started = android.os.SystemClock.elapsedRealtime()\n+                    try {\n+                        StreamResolver.resolve(next)\n+                        TrackLog.d(TAG,\"TIMING WG next URL ready=${android.os.SystemClock.elapsedRealtime()-started}ms\",about=next)\n+                    } catch (cancel: kotlinx.coroutines.CancellationException) {\n+                        throw cancel\n+                    } catch (_: Exception) {\n+                        TrackLog.d(TAG,\"TIMING WG next URL missed\",about=next)\n+                    }\n+                } else null\n                 val warmed = if (substitutable && target != null && !pinnedToYouTube && !youTubeFilled) {\n                     runCatching { SourceResolver.prefetchSubstitute(target) }\n                         .onFailure { TrackLog.d(TAG, \"warm-up substitute failed for $next: ${it.message}\", about = next) }\n@@ -1488,21 +1508,23 @@ object AudioCache {\n                 // Safe to fill for the same reason in both cases: either nothing\n                 // outranks YouTube and read-ahead is the only writer, or a\n                 // source has been pinned and every writer now resolves to it.\n+                if (warmed != null) earlyUrl?.cancel()\n                 val cacheBytes = (!substitutable || warmed != null) && !pinnedToYouTube\n                 if (cacheBytes) {\n                     launch(TrackLog.about(next)) {\n                         delay(PREFETCH_DELAY_MS)\n                         if (!awaitPreload(next)) return@launch\n-                        val limited = AppSettings.meteredConnection.value != false\n+                        val limited = AppSettings.meteredConnection.value != false || com.music.bitchord.proxy.ServerPool.conserve()\n                         fetch(next, 0, if (limited) PRELOAD_BYTES / 4 else PRELOAD_BYTES)\n                         delay(6_000L) // Give the current track priority before filling the rest.\n-                        if (AppSettings.meteredConnection.value == false && awaitPreload(next)) fetchWhole(next)\n+                        if (AppSettings.meteredConnection.value == false && awaitPreload(next) && !com.music.bitchord.proxy.ServerPool.conserve()) fetchWhole(next)\n                     }\n                 }\n                 launch {\n                     delay(PREFETCH_DELAY_MS)\n                     val candidates = videoIds.take(QUEUE_LOOKAHEAD + 1).distinct()\n                     for (id in if (cacheBytes) candidates.drop(1) else candidates) {\n+                        if (id!=next && com.music.bitchord.proxy.ServerPool.conserve()) continue\n                         if (!awaitPreload(id)) continue\n                         // Give the immediate next track priority over distant lookahead.\n                         if (id != next && StreamResolver.resolvingOther(id)) {\n@@ -1514,6 +1536,11 @@ object AudioCache {\n                         // minting it spends a client walk to fill a cache entry\n                         // that is never read.\n                         if (id == next && warmed != null) continue\n+                        if (linkWarm && StreamResolver.prepared(id)) {\n+                            if(id==next) earlyUrl?.join()\n+                            delay(QUEUE_RESOLVE_STAGGER_MS)\n+                            continue\n+                        }\n                         runCatching { StreamResolver.resolve(id) }\n                             .onFailure { TrackLog.d(TAG, \"queue warm-up skipped $id: ${it.message}\", about = id) }\n                         delay(QUEUE_RESOLVE_STAGGER_MS)\ndiff --git a/app/src/main/java/com/music/bitchord/playback/ChunkedDataSource.kt b/app/src/main/java/com/music/bitchord/playback/ChunkedDataSource.kt\nindex 05a3242..85d9673 100644\n--- a/app/src/main/java/com/music/bitchord/playback/ChunkedDataSource.kt\n+++ b/app/src/main/java/com/music/bitchord/playback/ChunkedDataSource.kt\n@@ -110,6 +110,7 @@ class ChunkedDataSource(\n         return bytesRemaining\n     }\n \n+    private var firstReadAt=0L\n     private fun openChunk() {\n         val length = minOf(rangeBytes, bytesRemaining)\n         val spec = requireNotNull(baseSpec).buildUpon()\n@@ -117,8 +118,24 @@ class ChunkedDataSource(\n             .setLength(length)\n             .build()\n         try {\n+            val began=android.os.SystemClock.elapsedRealtime()\n+            firstReadAt=if(position==0L && StreamResolver.tunnelId.isNotEmpty()) began else 0L\n             upstream.open(spec)\n+            if(position==0L && StreamResolver.tunnelId.isNotEmpty() &&\n+                spec.uri.host?.endsWith(\".googlevideo.com\")==true &&\n+                spec.uri.getQueryParameter(\"mime\")?.startsWith(\"audio/\")==true) {\n+                val headers=upstream.responseHeaders\n+                val type=headers.entries.firstOrNull { it.key.equals(\"Content-Type\",true) }?.value?.firstOrNull()\n+                if(type!=null && !type.startsWith(\"audio/\",ignoreCase=true) &&\n+                    !type.startsWith(\"application/octet-stream\",ignoreCase=true)) {\n+                    StreamResolver.requireProbe()\n+                    try { upstream.close() } catch (_:java.io.IOException) {}\n+                    throw java.io.IOException(\"Unexpected audio response type\")\n+                }\n+                TrackLog.d(TAG,\"TIMING WG media open=${android.os.SystemClock.elapsedRealtime()-began}ms\")\n+            }\n         } catch (e: Exception) {\n+            if(position==0L && e !is InterruptedIOException) StreamResolver.requireProbe()\n             if (e is HttpDataSource.InvalidResponseCodeException && e.responseCode == 403 &&\n                 position > 0 && spec.uri.host?.endsWith(\".googlevideo.com\") == true &&\n                 spec.uri.getQueryParameter(\"mime\")?.startsWith(\"audio/\") == true) {\n@@ -199,6 +216,10 @@ class ChunkedDataSource(\n             }\n             val read = upstream.read(buffer, offset, minOf(length.toLong(), chunkRemaining).toInt())\n             if (read != C.RESULT_END_OF_INPUT) {\n+                if(read>0 && firstReadAt!=0L) {\n+                    TrackLog.d(TAG,\"TIMING WG first bytes=${android.os.SystemClock.elapsedRealtime()-firstReadAt}ms\")\n+                    firstReadAt=0L\n+                }\n                 position += read\n                 chunkRemaining -= read\n                 bytesRemaining -= read\ndiff --git a/app/src/main/java/com/music/bitchord/playback/PlaybackService.kt b/app/src/main/java/com/music/bitchord/playback/PlaybackService.kt\nindex 0e4d213..d04e1d3 100644\n--- a/app/src/main/java/com/music/bitchord/playback/PlaybackService.kt\n+++ b/app/src/main/java/com/music/bitchord/playback/PlaybackService.kt\n@@ -8190,7 +8190,7 @@ class PlaybackService : MediaLibraryService() {\n         .setBufferDurationsMs(\n             DefaultLoadControl.DEFAULT_MIN_BUFFER_MS,\n             /* maxBufferMs = */ FAR_BUFFER_MS,\n-            /* bufferForPlaybackMs = */ 300,\n+            /* bufferForPlaybackMs = */ com.music.bitchord.proxy.ServerPool.initialBufferMs(),\n             /* bufferForPlaybackAfterRebufferMs = */ RESUME_PLAYBACK_MS,\n         )\n         .setTargetBufferBytes(FAR_BUFFER_BYTES)\ndiff --git a/app/src/main/java/com/music/bitchord/proxy/AppWireGuard.kt b/app/src/main/java/com/music/bitchord/proxy/AppWireGuard.kt\nindex 77831f4..d435fc9 100644\n--- a/app/src/main/java/com/music/bitchord/proxy/AppWireGuard.kt\n+++ b/app/src/main/java/com/music/bitchord/proxy/AppWireGuard.kt\n@@ -62,7 +62,9 @@ object AppWireGuard {\n         val profile=try {\n             WireGuardPerformance.read(c).applyTo(WireGuardProfileStore.load(c,id))\n         } catch(_:Exception) { return false }\n+        com.music.bitchord.data.innertube.StreamResolver.tunnelId=\"\"\n         NativeTunnel.stop()\n+        com.music.bitchord.data.Http.evictConnections()\n         ServerPool.current=\"\"\n         blocked=true\n         started=false\n@@ -70,6 +72,7 @@ object AppWireGuard {\n         return try {\n             check(NativeTunnel.start(profile,USER,auth.password,port)==port)\n             ServerPool.current=id\n+            com.music.bitchord.data.innertube.StreamResolver.tunnelId=id\n             started=true\n             blocked=false\n             true\ndiff --git a/app/src/main/java/com/music/bitchord/proxy/ServerPool.kt b/app/src/main/java/com/music/bitchord/proxy/ServerPool.kt\nindex 920ee2b..1e49ec7 100644\n--- a/app/src/main/java/com/music/bitchord/proxy/ServerPool.kt\n+++ b/app/src/main/java/com/music/bitchord/proxy/ServerPool.kt\n@@ -40,50 +40,155 @@ internal object ServerPool {\n         check(edit.putString(\"ids\",all.joinToString(\",\")).commit())\n         retired.forEach { WireGuardProfileStore.discard(c,it) }\n     }\n-    val rank=ServerRank()\n+    @Volatile var rank=ServerRank()\n+        private set\n     @Volatile var current=\"base\"\n     private val gate=Mutex()\n-    @Volatile private var pending:Pair<String,String>?=null\n-    fun failed(id:String?) {\n-        if(id!=null && StreamResolver.foreground(id) && current.isNotEmpty()) {\n-            rank.failure(id,current)\n-            pending=null\n+    private var stats:android.content.SharedPreferences?=null\n+    @Volatile private var network=\"\"\n+    private fun key()=com.music.bitchord.data.YouTubeAddressFamily.networkKey()\n+    private fun clock()=android.os.SystemClock.elapsedRealtime()\n+    private fun trace(message:String)=com.music.bitchord.data.TrackLog.d(\"BitChord\",\"TIMING WG $message\")\n+    fun initialBufferMs()=if(AppWireGuard.isReady && network==key() && rank.stable(current)) 250 else 300\n+    private data class Attempt(val song:String,val server:String,val net:String,val start:Long,val cached:Boolean)\n+    private val pending=java.util.concurrent.atomic.AtomicReference<Attempt?>(null)\n+    private val audible=java.util.concurrent.atomic.AtomicReference<Attempt?>(null)\n+    private val running=java.util.concurrent.atomic.AtomicReference<Pair<String,Job>?>(null)\n+    private var selectedAt=0L\n+    @Volatile private var conserveUntil=0L\n+    fun conserve()=clock()<conserveUntil\n+    private fun selected(id:String?) {\n+        val now=clock()\n+        if(id!=null && selectedAt>0 && now-selectedAt<3000) conserveUntil=now+12000\n+        selectedAt=if(id==null) 0L else now\n+        audible.set(null)\n+        pending.get()?.let { if(it.song!=id) pending.compareAndSet(it,null) }\n+        running.get()?.let { if(it.first!=id) it.second.cancel() }\n+    }\n+    @Synchronized private fun refresh(c:Context,net:String) {\n+        if(network==net) return\n+        val next=ServerRank()\n+        val now=System.currentTimeMillis()\n+        for(id in active(c)) {\n+            val row=stats?.getString(\"v2.$net.$id\",null)?.split(\",\")?.mapNotNull { it.toLongOrNull() } ?: continue\n+            if(row.size!=6) continue\n+            val age=now-row[0]\n+            if(age in 0L..86400000L) next.restore(id,row[1],row[2].toInt(),row[3]-age,row[4],row[5].toInt())\n         }\n+        audible.set(null)\n+        pending.set(null)\n+        rank=next\n+        network=net\n+    }\n+    @Synchronized private fun persist(net:String,id:String) {\n+        if(net!=network || net!=key() || net==\"unknown\") return\n+        val store=stats ?: return\n+        val now=System.currentTimeMillis()\n+        val edit=store.edit()\n+        val rows=store.all.filterKeys { it.startsWith(\"v2.\") }\n+        if(rows.size>=128) rows.entries.sortedBy { (it.value as? String)?.substringBefore(\",\")?.toLongOrNull() ?: 0L }\n+            .take(rows.size-127).forEach { edit.remove(it.key) }\n+        edit.putString(\"v2.$net.$id\",\"$now,\"+rank.snapshot(id)).apply()\n+    }\n+    fun failed(id:String?) {\n+        val source=if(pending.get()!=null) pending else audible\n+        val p=source.get() ?: return\n+        if(p.song!=id || p.server!=current || p.net!=key() || !source.compareAndSet(p,null)) return\n+        StreamResolver.requireProbe()\n+        rank.failure(p.song,p.server)\n+        persist(p.net,p.server)\n     }\n     fun heard(id:String?,time:Long) {\n-        val p=pending ?: return\n-        if(p.first==id && p.second==current) {\n-            rank.success(p.first,current,time)\n-            pending=null\n+        val p=pending.get() ?: return\n+        if(p.song!=id || p.server!=current || p.net!=key() || !pending.compareAndSet(p,null)) return\n+        audible.set(p)\n+        val attempt=(clock()-p.start).coerceIn(1L,time.coerceAtLeast(1L))\n+        trace(\"audio total=${time}ms attempt=${attempt}ms cached=${p.cached}\")\n+        if(!p.cached) {\n+            rank.success(p.song,p.server,attempt)\n+            persist(p.net,p.server)\n         }\n     }\n     fun install(c:Context) {\n+        stats=c.getSharedPreferences(\"link_route_latency\",0)\n+        refresh(c,key())\n+        StreamResolver.tunnelId=current\n+        StreamResolver.onRouteSelection=::selected\n         StreamResolver.routePlayback={ id,resolve ->\n             withContext(Dispatchers.IO) {\n                 gate.withLock {\n-                    val choices=rank.order(id,active(c),current).take(3)\n-                    var last:IOException?=null\n-                    for(server in choices) {\n-                        ensureActive()\n-                        if(!StreamResolver.foreground(id)) throw CancellationException(\"Track changed\")\n-                        if(server!=current && !AppWireGuard.switch(c,server)) {\n-                            rank.failure(id,server)\n-                            continue\n-                        }\n-                        pending=id to server\n-                        try { return@withLock resolve() }\n-                        catch(e:StreamResolver.PermanentlyUnplayableException) { throw e }\n-                        catch(e:IOException) {\n-                            ensureActive()\n-                            if(!StreamResolver.foreground(id)) throw e\n-                            pending=null\n-                            rank.failure(id,server)\n-                            last=e\n-                        }\n+                    val owner=id to requireNotNull(currentCoroutineContext()[Job])\n+                    running.set(owner)\n+                    try { attempt(c,id,resolve) }\n+                    finally { running.compareAndSet(owner,null) }\n+                }\n+            }\n+        }\n+    }\n+    private suspend fun attempt(c:Context,id:String,resolve:suspend ()->String):String {\n+        val net=key()\n+        refresh(c,net)\n+        val enabled=active(c)\n+        val warm=current in enabled && rank.usable(current) && StreamResolver.prepared(id)\n+        val ordered=rank.order(id,enabled,current)\n+        val choices=(if(warm) listOf(current)+ordered.filterNot { it==current } else ordered).take(3)\n+        var last:IOException?=null\n+        for((index,server) in choices.withIndex()) {\n+            currentCoroutineContext().ensureActive()\n+            if(!StreamResolver.foreground(id)) throw CancellationException(\"Track changed\")\n+            if(key()!=net) throw IOException(\"Network changed\")\n+            val switched=server!=current\n+            val begin=clock()\n+            if(switched && !AppWireGuard.switch(c,server)) {\n+                currentCoroutineContext().ensureActive()\n+                rank.failure(id,server)\n+                persist(net,server)\n+                continue\n+            }\n+            val setup=clock()-begin\n+            if(switched) rank.switched(server,setup)\n+            currentCoroutineContext().ensureActive()\n+            val prepared=StreamResolver.prepared(id)\n+            val ticket=Attempt(id,server,net,clock(),prepared)\n+            audible.set(null)\n+            pending.set(ticket)\n+            val budget=if(index==0 && !prepared) rank.budget(server,choices.drop(1)) else null\n+            trace(\"slot=${enabled.indexOf(server)+1} switched=$switched setup=${setup}ms prepared=$prepared budget=$budget\")\n+            try {\n+                val result=coroutineScope {\n+                    val slow=launch {\n+                        delay(1800)\n+                        trace(\"slow resolve slot=${enabled.indexOf(server)+1} elapsed=${clock()-begin}ms\")\n+                        StreamResolver.markSlow(server)\n                     }\n-                    throw last ?: IOException(\"WireGuard unavailable\")\n+                    try {\n+                        if(budget==null) resolve() else withTimeoutOrNull(budget){ resolve() }\n+                    } finally { slow.cancel() }\n+                }\n+                if(result==null) {\n+                    currentCoroutineContext().ensureActive()\n+                    if(!StreamResolver.foreground(id)) throw CancellationException(\"Track changed\")\n+                    StreamResolver.cancelRouteWalk(id)\n+                    throw java.net.SocketTimeoutException(\"Slow route with measured alternative\")\n                 }\n+                if(key()!=net) throw IOException(\"Network changed\")\n+                trace(\"resolve incl setup=${clock()-begin}ms\")\n+                return result\n+            } catch(e:StreamResolver.PermanentlyUnplayableException) {\n+                pending.compareAndSet(ticket,null)\n+                throw e\n+            } catch(e:IOException) {\n+                pending.compareAndSet(ticket,null)\n+                currentCoroutineContext().ensureActive()\n+                if(!StreamResolver.foreground(id) || key()!=net) throw e\n+                rank.failure(id,server)\n+                persist(net,server)\n+                last=e\n+            } catch(e:Exception) {\n+                pending.compareAndSet(ticket,null)\n+                throw e\n             }\n         }\n+        throw last ?: IOException(\"WireGuard unavailable\")\n     }\n }\ndiff --git a/app/src/main/java/com/music/bitchord/proxy/ServerRank.kt b/app/src/main/java/com/music/bitchord/proxy/ServerRank.kt\nindex 056459d..da361a9 100644\n--- a/app/src/main/java/com/music/bitchord/proxy/ServerRank.kt\n+++ b/app/src/main/java/com/music/bitchord/proxy/ServerRank.kt\n@@ -6,9 +6,35 @@ internal class ServerRank(private val now: () -> Long = { System.nanoTime()/1000\n         var errors=0\n         var startup=1800L\n         var blockedUntil=0L\n+        var cost=0L\n         var ping=0L\n         var speed=0.0\n     }\n+    @Synchronized fun restore(id:String,ms:Long,errors:Int,cooldown:Long,cost:Long,count:Int) {\n+        sample(id).apply {\n+            if(ms in 1L..30000L) { startup=ms; this.count=count.coerceIn(0,32) }\n+            this.errors=errors.coerceIn(0,12)\n+            blockedUntil=now()+cooldown.coerceIn(0L,45000L)\n+            this.cost=cost.coerceIn(0L,10000L)\n+        }\n+    }\n+    @Synchronized fun snapshot(id:String)=sample(id).let {\n+        listOf(it.startup,it.errors.toLong(),(it.blockedUntil-now()).coerceAtLeast(0L),it.cost,it.count.toLong()).joinToString(\",\")\n+    }\n+    @Synchronized fun switched(id:String,ms:Long) {\n+        val s=sample(id)\n+        s.cost=if(s.cost==0L) ms else (s.cost*3+ms)/4\n+    }\n+    @Synchronized fun budget(id:String,others:List<String>):Long? {\n+        val next=others.firstOrNull()?.takeIf { usable(it) && sample(it).count>=2 } ?: return null\n+        val alt=sample(next)\n+        val limit=(sample(id).startup*2+900L).coerceIn(3500L,6500L)\n+        return limit.takeIf { alt.startup+alt.cost+850L < it }\n+\n+    }\n+    @Synchronized fun estimate(id:String)=sample(id).startup\n+    @Synchronized fun usable(id:String)=sample(id).blockedUntil<=now()\n+    @Synchronized fun stable(id:String)=sample(id).let { it.count>=2 && it.startup<1500 && usable(id) }\n     private var plays=0\n     private val samples=mutableMapOf<String,Sample>()\n     private val wins=LinkedHashMap<String,Pair<String,Long>>()\n@@ -17,7 +43,9 @@ internal class ServerRank(private val now: () -> Long = { System.nanoTime()/1000\n         val s=sample(id)\n         plays++\n         val time=ms.coerceIn(1,30000)\n-        s.startup=if(s.count++==0) time else (3*s.startup+time)/4\n+        s.startup=if(s.count==0) time else (3*s.startup+time)/4\n+        s.count=(s.count+1).coerceAtMost(32)\n+        s.errors/=2\n         s.blockedUntil=0\n         wins.remove(track)\n         wins[track]=id to now()+1800000\n@@ -25,7 +53,7 @@ internal class ServerRank(private val now: () -> Long = { System.nanoTime()/1000\n     }\n     @Synchronized fun failure(track:String,id:String) {\n         if(wins[track]?.first==id) wins.remove(track)\n-        sample(id).apply { errors++; blockedUntil=now()+45000 }\n+        sample(id).apply { errors=(errors+1).coerceAtMost(12); blockedUntil=now()+45000 }\n     }\n     @Synchronized fun probe(id:String,ms:Long,mbps:Double) {\n         sample(id).apply { ping=ms; speed=mbps }\n@@ -43,11 +71,11 @@ internal class ServerRank(private val now: () -> Long = { System.nanoTime()/1000\n         val winner=wins[track]?.takeIf{it.second>time}?.first\n         return ids.distinct().sortedBy { id ->\n             val s=sample(id)\n-            val explore = winner==null && plays>0 && plays%5==0 && s.count==0 && s.errors==0\n-            s.startup - (if(explore) 2500 else 0) + 2400.0*s.errors/(1+s.count+s.errors) +\n+            val explore = winner==null && plays>0 && plays%5==0 && s.count==0 && s.errors==0 && sample(current).startup>=1800\n+            s.startup + (if(id==current) 0L else s.cost) + (if(id!=current && s.count==0 && s.errors==0) 1600 else 0) - (if(explore) 2500 else 0) + 2400.0*s.errors/(1+s.count+s.errors) +\n                 s.ping*0.4 + (if(s.speed>0) 800/s.speed.coerceAtLeast(1.0) else 80.0) +\n                 (if(s.blockedUntil>time) 100000 else 0) -\n-                (if(id==winner) 1100 else 0) - (if(id==current) 250 else 0)\n+                (if(id==winner) 1100 else 0) - (if(id==current) 850 else 0)\n         }\n     }\n }\ndiff --git a/shared/src/jvmSharedMain/kotlin/com/music/bitchord/data/innertube/InnerTubeXResolver.kt b/shared/src/jvmSharedMain/kotlin/com/music/bitchord/data/innertube/InnerTubeXResolver.kt\nindex fb34d95..439ba1e 100644\n--- a/shared/src/jvmSharedMain/kotlin/com/music/bitchord/data/innertube/InnerTubeXResolver.kt\n+++ b/shared/src/jvmSharedMain/kotlin/com/music/bitchord/data/innertube/InnerTubeXResolver.kt\n@@ -92,7 +92,12 @@ object InnerTubeXResolver {\n         playerDir = File(filesDir, \"innertubex_players\").apply { mkdirs() }\n         scope.launch {\n             cipherService.setPreprocessedPlayerCache(::readPlayer, ::writePlayer)\n-            warm(WARM_DELAY_MS)\n+            // InnerTubeX limits this snapshot to public, session-independent configuration.\n+            extractor.setPlayerBootstrapCache(\n+                read = { store.getString(\"public_bootstrap_v1\") },\n+                write = { snapshot -> store.putString(\"public_bootstrap_v1\", snapshot) },\n+            )\n+            warm(if (StreamResolver.tunnelId.isNotEmpty()) 350L else WARM_DELAY_MS)\n         }\n     }\n \n@@ -157,7 +162,27 @@ object InnerTubeXResolver {\n     private val http = HttpClient(OkHttp) {\n         // The shared transport, plus a look at each player answer for YouTube's\n         // own reason when it turns a client away: see [PlayabilityLog].\n-        engine { preconfigured = Http.client.newBuilder().addInterceptor(PlayabilityLog.interceptor).build() }\n+        engine {\n+            preconfigured = Http.client.newBuilder()\n+                .addInterceptor(PlayabilityLog.interceptor)\n+                .addInterceptor { chain ->\n+                    val request = chain.request()\n+                    val began = MonotonicClock.nowMs()\n+                    val stage = when {\n+                        request.url.encodedPath.endsWith(\"/player\") -> \"player\"\n+                        request.url.encodedPath == \"/watch\" -> \"watch\"\n+                        else -> \"other\"\n+                    }\n+                    try {\n+                        chain.proceed(request).also {\n+                            TrackLog.d(TAG, \"TIMING ITX http $stage headers=${MonotonicClock.nowMs()-began}ms status=${it.code}\")\n+                        }\n+                    } catch (error: java.io.IOException) {\n+                        TrackLog.d(TAG, \"TIMING ITX http $stage failed=${MonotonicClock.nowMs()-began}ms\")\n+                        throw error\n+                    }\n+                }.build()\n+        }\n         install(ContentNegotiation) {\n             json(Json { ignoreUnknownKeys = true; explicitNulls = false; encodeDefaults = true })\n         }\n@@ -170,7 +195,21 @@ object InnerTubeXResolver {\n     }\n \n     private val logger = InnerTubeLogger { event ->\n-        if (event.level == InnerTubeLogLevel.DEBUG && !debugLogging) return@InnerTubeLogger\n+        if (event.level == InnerTubeLogLevel.DEBUG && !debugLogging) {\n+            // Only record a fixed stage name and duration. No headers, URL or account fields.\n+            val stage = when(event.message) {\n+                \"embedded config ready\", \"watch page config ready\" -> \"config\"\n+                \"player responses received\" -> \"player\"\n+                \"cipher processing completed\" -> \"format\"\n+                \"cipher fallback completed\" -> \"format-retry\"\n+                else -> return@InnerTubeLogger\n+            }\n+            val ms = event.details[\"elapsedMs\"]?.toLongOrNull() ?: return@InnerTubeLogger\n+            val row = \"TIMING ITX $stage=${ms}ms\"\n+            val id = event.mediaId\n+            if (id == null) TrackLog.d(TAG, row) else TrackLog.d(TAG, row, about=id)\n+            return@InnerTubeLogger\n+        }\n         val details = if (event.details.isEmpty()) \"\" else event.details.entries.joinToString(prefix = \" [\", postfix = \"]\") { \"${it.key}=${it.value}\" }\n         val line = \"ITX ${event.tag}: ${event.message}$details\"\n         if (event.level == InnerTubeLogLevel.INFO || event.level == InnerTubeLogLevel.DEBUG) TrackLog.d(TAG, line) else TrackLog.w(TAG, line)\n@@ -255,8 +294,10 @@ object InnerTubeXResolver {\n         anonymousOnly: Boolean = false,\n         client: String? = null,\n     ): Extracted? {\n+        val visitorStart = MonotonicClock.nowMs()\n         innerTube.cookie = Innertube.cookie\n         innerTube.visitorData = Innertube.ensureVisitorData()\n+        TrackLog.d(TAG, \"TIMING ITX visitor=${MonotonicClock.nowMs()-visitorStart}ms\", about=videoId)\n         innerTube.locale = YouTubeLocale(gl = Innertube.currentRegion, hl = Innertube.currentLanguage)\n         // Premium's rung is ~256kbps; a ceiling under that couldn't keep it.\n         val premiumOpus = premium && !requireM4a && maxKbps >= PREMIUM_OPUS_KBPS\ndiff --git a/shared/src/jvmSharedMain/kotlin/com/music/bitchord/data/innertube/Innertube.kt b/shared/src/jvmSharedMain/kotlin/com/music/bitchord/data/innertube/Innertube.kt\nindex 53f7d87..c4dfa21 100644\n--- a/shared/src/jvmSharedMain/kotlin/com/music/bitchord/data/innertube/Innertube.kt\n+++ b/shared/src/jvmSharedMain/kotlin/com/music/bitchord/data/innertube/Innertube.kt\n@@ -170,13 +170,28 @@ object Innertube {\n      *   exactly once when a request comes back accusing us of being a bot,\n      *   since an id can be burned while the session around it is fine.\n      */\n+    private val visitorLock = Mutex()\n     suspend fun ensureVisitorData(refresh: Boolean = false): String? {\n+        val prior = visitorData\n+        if (!refresh && prior != null) return prior\n+        return visitorLock.withLock {\n+            val available = visitorData\n+            if (available != null && (!refresh || available != prior)) return@withLock available\n+            loadVisitorData(refresh)\n+        }\n+    }\n+\n+    private suspend fun loadVisitorData(refresh: Boolean): String? {\n+        val originalSession = cookie\n         if (!refresh && visitorData != null) return visitorData\n         runCatching { fetchVisitorData() }\n-            .onFailure { Log.w(TAG, \"could not mint a visitor id: ${it.message}\") }\n+            .onFailure {\n+                if (it is kotlinx.coroutines.CancellationException) throw it\n+                Log.w(TAG, \"could not mint a visitor id: ${it.message}\")\n+            }\n             .getOrNull()\n             ?.let {\n-                if (refresh || !visitorDataIsSessionBound) {\n+                if (originalSession == cookie && (refresh || !visitorDataIsSessionBound)) {\n                     visitorData = it\n                     visitorDataIsSessionBound = false\n                 }\ndiff --git a/shared/src/jvmSharedMain/kotlin/com/music/bitchord/data/innertube/PlayabilityLog.kt b/shared/src/jvmSharedMain/kotlin/com/music/bitchord/data/innertube/PlayabilityLog.kt\nindex c2e3bf1..ef7d662 100644\n--- a/shared/src/jvmSharedMain/kotlin/com/music/bitchord/data/innertube/PlayabilityLog.kt\n+++ b/shared/src/jvmSharedMain/kotlin/com/music/bitchord/data/innertube/PlayabilityLog.kt\n@@ -25,6 +25,10 @@ internal object PlayabilityLog {\n         val response = chain.proceed(request)\n         if (request.url.encodedPath.endsWith(\"/player\") && response.isSuccessful) {\n             runCatching {\n+                // The normal OK response needs neither a 64 KiB diagnostic read\n+                // nor serialization of the original request. Keep full error detail.\n+                val prefix = response.peekBody(4096L).string()\n+                if (STATUS.find(prefix)?.groupValues?.get(1) == \"OK\") return@runCatching\n                 val sent = request.body?.takeIf { !it.isOneShot() && it.contentLength() in 0..MAX_REQUEST_BYTES }\n                     ?.let { body -> Buffer().also(body::writeTo).readUtf8() }\n                     .orEmpty()\ndiff --git a/shared/src/jvmSharedMain/kotlin/com/music/bitchord/data/innertube/StreamResolver.kt b/shared/src/jvmSharedMain/kotlin/com/music/bitchord/data/innertube/StreamResolver.kt\nindex 4409451..cad9069 100644\n--- a/shared/src/jvmSharedMain/kotlin/com/music/bitchord/data/innertube/StreamResolver.kt\n+++ b/shared/src/jvmSharedMain/kotlin/com/music/bitchord/data/innertube/StreamResolver.kt\n@@ -80,7 +80,16 @@ object StreamResolver {\n      */\n     private val startupBackoff = StartupBackoff { MonotonicClock.nowMs() }\n     @Volatile private var playingId: String? = null\n-    fun selectPlayback(id: String?) { playingId = id }\n+    @Volatile var onRouteSelection: ((String?) -> Unit)? = null\n+    fun selectPlayback(id: String?) {\n+        val prev=playingId\n+        playingId=id\n+        if(prev!=id) onRouteSelection?.invoke(id)\n+    }\n+    fun cancelRouteWalk(id:String) {\n+        val key=Flight(id,stamp())\n+        inFlight.remove(key)?.cancel()\n+    }\n     private val racing = java.util.concurrent.atomic.AtomicBoolean()\n     fun canPreload(id: String): Boolean {\n         val active = playingId\n@@ -89,7 +98,24 @@ object StreamResolver {\n     }\n     fun resolvingOther(id: String) = inFlight.keys.any { it.id != id }\n \n+    @Volatile var tunnelId=\"\"\n+    @Volatile private var slowTunnel=\"\"\n+    @Volatile private var slowUntil=0L\n+    fun markSlow(server:String) {\n+        if(server==tunnelId) {\n+            slowTunnel=server\n+            slowUntil=MonotonicClock.nowMs()+60000L\n+        }\n+    }\n+    private val trusted=ConcurrentHashMap<String,Long>()\n+    fun requireProbe() { trusted.clear() }\n+    fun cached(id:String)=recent[id]?.let {\n+        it.scope==stamp() && MonotonicClock.nowMs()-it.at<URL_TTL_MS\n+    }==true\n+    fun prepared(id:String)=cached(id) || inFlight.containsKey(Flight(id,stamp()))\n+\n     fun forgetResolved() {\n+        requireProbe()\n         epoch.incrementAndGet()\n         startupBackoff.clear()\n         recent.clear()\n@@ -304,7 +330,10 @@ object StreamResolver {\n \n         recent[videoId]\n             ?.takeIf { it.scope == stamp() && MonotonicClock.nowMs() - it.at < URL_TTL_MS }\n-            ?.let { return it.url }\n+            ?.let {\n+                TrackLog.d(TAG,\"TIMING ITX URL cache hit age=${MonotonicClock.nowMs()-it.at}ms\",about=videoId)\n+                return it.url\n+            }\n \n         // A verdict, not a failure: asking again cannot change the answer, so\n         // every caller after the first is told so without a request being sent.\n@@ -430,14 +459,17 @@ object StreamResolver {\n      * ran, which for read-ahead is the track before this one.\n      */    private suspend fun coalescedResolve(videoId: String): Stream {\n         val key = Flight(videoId, stamp())\n-        inFlight[key]?.let { return it.await() }\n+        inFlight[key]?.let {\n+            TrackLog.d(TAG,\"TIMING ITX join previous URL request\",about=videoId)\n+            return it.await()\n+        }\n         // Started lazily so that losing the race below costs nothing: the walk\n         // that gets discarded has not run a line, so cancelling it fires no\n         // requests and leaves no half-finished deferred behind.\n         val walk = resolverScope.async(TrackLog.about(videoId), start = CoroutineStart.LAZY) {\n             resolveUncached(videoId).also { resolved ->\n                 // Publish before releasing the shared deferred, once per walk.\n-                if (key.stamp == stamp()) {\n+                if (kotlinx.coroutines.currentCoroutineContext()[kotlinx.coroutines.Job]?.isActive == true && key.stamp == stamp()) {\n                     startupBackoff.success(videoId)\n                     remember(videoId, resolved.url, key.stamp)\n                 }\n@@ -471,7 +503,7 @@ object StreamResolver {\n     private data class Flight(val id: String, val stamp: ScopeStamp)\n     private val epoch = java.util.concurrent.atomic.AtomicLong()\n     private fun stamp() = ScopeStamp(InnerTubeXResolver.sessionGeneration.value,\n-        YouTubeAddressFamily.networkKey(), maxKbps(), premiumAudio(), epoch.get())\n+        YouTubeAddressFamily.networkKey()+\"|\"+tunnelId, maxKbps(), premiumAudio(), epoch.get())\n     private val inFlight = ConcurrentHashMap<Flight, Deferred<Stream>>()\n \n     private val resolverScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)\n@@ -746,6 +778,8 @@ object StreamResolver {\n         anonymousOnly: Boolean = false,\n         client: String? = null,\n     ): Probed? {\n+        val requestedTunnel=tunnelId\n+        val requestedOn=stamp()\n         val found = try {\n             InnerTubeXResolver.extract(videoId, maxKbps, skip, requireM4a, uploaded, premiumAudio(), anonymousOnly, client)\n         } catch (e: CancellationException) {\n@@ -754,10 +788,27 @@ object StreamResolver {\n             TrackLog.w(TAG, \"InnerTubeX failed for $videoId: ${e.javaClass.simpleName}: ${e.message}\")\n             return null\n         } ?: return null\n+        if(requestedTunnel!=tunnelId) return null\n+        // Only defer repeat probes on a recently validated profile and CDN.\n+        // First use, background, retry, uploads and premium keep deep validation.\n+        val host=found.url.toHttpUrlOrNull()?.host\n+        val trustKey=\"$requestedOn|${found.profileId}|$host\"\n+        val eligible=tunnelId.isNotEmpty() && !uploaded && !requireM4a && !premiumAudio() &&\n+            host?.endsWith(\".googlevideo.com\")==true\n+        if(eligible && requestedOn==stamp() && foreground(videoId) && skip.isEmpty() && client==null &&\n+            (trusted[trustKey] ?: 0L)>MonotonicClock.nowMs()) {\n+            TrackLog.d(TAG,\"TIMING $videoId WG repeat probe deferred to media open\")\n+            return Probed(found,Probe.OK)\n+        }\n         // Interruptible, so a hedged ask that lost the race stops reading.\n         val verdict = timed(\"$videoId InnerTubeX ${found.profileId} probe\") {\n             runInterruptible(Dispatchers.IO) { probe(found.url) }\n         }\n+        if(eligible && requestedOn==stamp()) {\n+            if(trusted.size>=64) trusted.clear()\n+            if(verdict==Probe.OK) trusted[trustKey]=MonotonicClock.nowMs()+90000L\n+            else trusted.remove(trustKey)\n+        }\n         if (!uploaded && !requireM4a && !premiumAudio()) {\n             if (verdict == Probe.OK) routeMemory.confirmInnerTube(videoId, found.profileId)\n             if (verdict == Probe.REFUSED) routeMemory.rejectProfile(videoId, found.profileId)\n@@ -796,7 +847,10 @@ object StreamResolver {\n             askAndProbe(videoId, maxKbps, skip, requireM4a, uploaded = false)\n         }\n         // Keep the original head start for quality-sensitive requests.\n-        val hedgeDelay = if (premiumAudio() || requireM4a) 1_500L else routeMemory.hedgeDelayMs(videoId)\n+        val hedgeDelay = if (premiumAudio() || requireM4a) 1_500L else\n+            if(tunnelId.isNotEmpty() && slowTunnel==tunnelId && MonotonicClock.nowMs()<slowUntil)\n+                minOf(550L,routeMemory.hedgeDelayMs(videoId))\n+            else routeMemory.hedgeDelayMs(videoId)\n         var hedge: Deferred<Probed?>? = null\n         try {\n             if (withTimeoutOrNull(hedgeDelay) { primary.join() } != null) return primary.await()\n@@ -1264,6 +1318,7 @@ object StreamResolver {\n      */\n     fun onPlaybackRefused(url: String, responseCode: Int) {\n         if (responseCode !in REFUSAL_CODES) return\n+        requireProbe()\n         // Only googlevideo's URLs say anything about the client that minted\n         // them. A module's stream URL answering 404 is that server's business,\n         // and must not bench a YouTube client.\n".encode('utf-8')
subprocess.run(['git','apply','--check','-'],input=patch,check=True)
subprocess.run(['git','apply','-'],input=patch,check=True)

# Preserve ongoing playback recovery and restrict tunnel failover to network errors.
patch="diff --git a/app/src/main/java/com/music/bitchord/playback/PlaybackService.kt b/app/src/main/java/com/music/bitchord/playback/PlaybackService.kt\nindex d04e1d3..dbb45b8 100644\n--- a/app/src/main/java/com/music/bitchord/playback/PlaybackService.kt\n+++ b/app/src/main/java/com/music/bitchord/playback/PlaybackService.kt\n@@ -1500,10 +1500,9 @@ class PlaybackService : MediaLibraryService() {\n          */\n         override fun onPlayerError(error: PlaybackException) {\n             if(error.errorCode==PlaybackException.ERROR_CODE_IO_NETWORK_CONNECTION_FAILED ||\n-               error.errorCode==PlaybackException.ERROR_CODE_IO_NETWORK_CONNECTION_TIMEOUT ||\n-               error.errorCode==PlaybackException.ERROR_CODE_IO_BAD_HTTP_STATUS) {\n+               error.errorCode==PlaybackException.ERROR_CODE_IO_NETWORK_CONNECTION_TIMEOUT) {\n                 val item=player?.currentMediaItem\n-                com.music.bitchord.proxy.ServerPool.failed(item?.localConfiguration?.uri?.takeIf { u -> u.isHierarchical }?.getQueryParameter(\"v\") ?: item?.mediaId)\n+                com.music.bitchord.proxy.ServerPool.failed(item?.localConfiguration?.uri?.takeIf { u -> u.isHierarchical }?.getQueryParameter(\"v\") ?: item?.mediaId,error)\n             }\n             failedListen=player?.currentMediaItem?.mediaId\n             crossfade?.cancelAutoMixVisual()\ndiff --git a/app/src/main/java/com/music/bitchord/proxy/ServerPool.kt b/app/src/main/java/com/music/bitchord/proxy/ServerPool.kt\nindex 1e49ec7..55f96a6 100644\n--- a/app/src/main/java/com/music/bitchord/proxy/ServerPool.kt\n+++ b/app/src/main/java/com/music/bitchord/proxy/ServerPool.kt\n@@ -70,7 +70,7 @@ internal object ServerPool {\n         val next=ServerRank()\n         val now=System.currentTimeMillis()\n         for(id in active(c)) {\n-            val row=stats?.getString(\"v2.$net.$id\",null)?.split(\",\")?.mapNotNull { it.toLongOrNull() } ?: continue\n+            val row=stats?.getString(\"v3.$net.$id\",null)?.split(\",\")?.mapNotNull { it.toLongOrNull() } ?: continue\n             if(row.size!=6) continue\n             val age=now-row[0]\n             if(age in 0L..86400000L) next.restore(id,row[1],row[2].toInt(),row[3]-age,row[4],row[5].toInt())\n@@ -85,12 +85,21 @@ internal object ServerPool {\n         val store=stats ?: return\n         val now=System.currentTimeMillis()\n         val edit=store.edit()\n-        val rows=store.all.filterKeys { it.startsWith(\"v2.\") }\n+        val rows=store.all.filterKeys { it.startsWith(\"v3.\") }\n         if(rows.size>=128) rows.entries.sortedBy { (it.value as? String)?.substringBefore(\",\")?.toLongOrNull() ?: 0L }\n             .take(rows.size-127).forEach { edit.remove(it.key) }\n-        edit.putString(\"v2.$net.$id\",\"$now,\"+rank.snapshot(id)).apply()\n+        edit.putString(\"v3.$net.$id\",\"$now,\"+rank.snapshot(id)).apply()\n     }\n-    fun failed(id:String?) {\n+    internal fun transportFailure(error:Throwable):Boolean {\n+        val chain=generateSequence(error) { it.cause }.take(12).toList()\n+        if(chain.any { it is CancellationException || it is StreamResolver.PermanentlyUnplayableException ||\n+            it is androidx.media3.datasource.HttpDataSource.InvalidResponseCodeException ||\n+            it is javax.net.ssl.SSLException }) return false\n+        return chain.any { it is java.net.ConnectException || it is java.net.SocketTimeoutException ||\n+            it is java.net.NoRouteToHostException || it is java.net.UnknownHostException }\n+    }\n+    fun failed(id:String?,error:Throwable) {\n+        if(!transportFailure(error)) return\n         val source=if(pending.get()!=null) pending else audible\n         val p=source.get() ?: return\n         if(p.song!=id || p.server!=current || p.net!=key() || !source.compareAndSet(p,null)) return\n@@ -129,11 +138,25 @@ internal object ServerPool {\n         val net=key()\n         refresh(c,net)\n         val enabled=active(c)\n-        val warm=current in enabled && rank.usable(current) && StreamResolver.prepared(id)\n+        val original=current.takeIf { it in enabled && AppWireGuard.isReady }\n         val ordered=rank.order(id,enabled,current)\n-        val choices=(if(warm) listOf(current)+ordered.filterNot { it==current } else ordered).take(3)\n+        val choices=if(original!=null && rank.usable(original)) {\n+            listOf(original)+ordered.filterNot { it==original }\n+        } else ordered\n+        var resolved=false\n+        try {\n+            return tryRoutes(c,id,net,enabled,choices.take(3),resolve).also { resolved=true }\n+        } finally {\n+            if(!resolved && original!=null && current!=original && original in active(c)) {\n+                val restored=AppWireGuard.switch(c,original)\n+                trace(\"restore previous tunnel success=$restored\")\n+            }\n+        }\n+    }\n+    private suspend fun tryRoutes(c:Context,id:String,net:String,enabled:List<String>,\n+                                  choices:List<String>,resolve:suspend ()->String):String {\n         var last:IOException?=null\n-        for((index,server) in choices.withIndex()) {\n+        for(server in choices) {\n             currentCoroutineContext().ensureActive()\n             if(!StreamResolver.foreground(id)) throw CancellationException(\"Track changed\")\n             if(key()!=net) throw IOException(\"Network changed\")\n@@ -152,25 +175,10 @@ internal object ServerPool {\n             val ticket=Attempt(id,server,net,clock(),prepared)\n             audible.set(null)\n             pending.set(ticket)\n-            val budget=if(index==0 && !prepared) rank.budget(server,choices.drop(1)) else null\n-            trace(\"slot=${enabled.indexOf(server)+1} switched=$switched setup=${setup}ms prepared=$prepared budget=$budget\")\n+            trace(\"slot=${enabled.indexOf(server)+1} switched=$switched setup=${setup}ms prepared=$prepared\")\n             try {\n-                val result=coroutineScope {\n-                    val slow=launch {\n-                        delay(1800)\n-                        trace(\"slow resolve slot=${enabled.indexOf(server)+1} elapsed=${clock()-begin}ms\")\n-                        StreamResolver.markSlow(server)\n-                    }\n-                    try {\n-                        if(budget==null) resolve() else withTimeoutOrNull(budget){ resolve() }\n-                    } finally { slow.cancel() }\n-                }\n-                if(result==null) {\n-                    currentCoroutineContext().ensureActive()\n-                    if(!StreamResolver.foreground(id)) throw CancellationException(\"Track changed\")\n-                    StreamResolver.cancelRouteWalk(id)\n-                    throw java.net.SocketTimeoutException(\"Slow route with measured alternative\")\n-                }\n+                val result=resolve()\n+                currentCoroutineContext().ensureActive()\n                 if(key()!=net) throw IOException(\"Network changed\")\n                 trace(\"resolve incl setup=${clock()-begin}ms\")\n                 return result\n@@ -181,6 +189,11 @@ internal object ServerPool {\n                 pending.compareAndSet(ticket,null)\n                 currentCoroutineContext().ensureActive()\n                 if(!StreamResolver.foreground(id) || key()!=net) throw e\n+                if(!transportFailure(e)) {\n+                    trace(\"keep tunnel after ${e.javaClass.simpleName}\")\n+                    throw e\n+                }\n+                trace(\"transport failure ${e.javaClass.simpleName}\")\n                 rank.failure(id,server)\n                 persist(net,server)\n                 last=e\ndiff --git a/app/src/main/java/com/music/bitchord/proxy/ServerRank.kt b/app/src/main/java/com/music/bitchord/proxy/ServerRank.kt\nindex da361a9..a247a28 100644\n--- a/app/src/main/java/com/music/bitchord/proxy/ServerRank.kt\n+++ b/app/src/main/java/com/music/bitchord/proxy/ServerRank.kt\n@@ -25,23 +25,14 @@ internal class ServerRank(private val now: () -> Long = { System.nanoTime()/1000\n         val s=sample(id)\n         s.cost=if(s.cost==0L) ms else (s.cost*3+ms)/4\n     }\n-    @Synchronized fun budget(id:String,others:List<String>):Long? {\n-        val next=others.firstOrNull()?.takeIf { usable(it) && sample(it).count>=2 } ?: return null\n-        val alt=sample(next)\n-        val limit=(sample(id).startup*2+900L).coerceIn(3500L,6500L)\n-        return limit.takeIf { alt.startup+alt.cost+850L < it }\n-\n-    }\n     @Synchronized fun estimate(id:String)=sample(id).startup\n     @Synchronized fun usable(id:String)=sample(id).blockedUntil<=now()\n     @Synchronized fun stable(id:String)=sample(id).let { it.count>=2 && it.startup<1500 && usable(id) }\n-    private var plays=0\n     private val samples=mutableMapOf<String,Sample>()\n     private val wins=LinkedHashMap<String,Pair<String,Long>>()\n     private fun sample(id:String)=samples.getOrPut(id){Sample()}\n     @Synchronized fun success(track:String,id:String,ms:Long) {\n         val s=sample(id)\n-        plays++\n         val time=ms.coerceIn(1,30000)\n         s.startup=if(s.count==0) time else (3*s.startup+time)/4\n         s.count=(s.count+1).coerceAtMost(32)\n@@ -71,8 +62,7 @@ internal class ServerRank(private val now: () -> Long = { System.nanoTime()/1000\n         val winner=wins[track]?.takeIf{it.second>time}?.first\n         return ids.distinct().sortedBy { id ->\n             val s=sample(id)\n-            val explore = winner==null && plays>0 && plays%5==0 && s.count==0 && s.errors==0 && sample(current).startup>=1800\n-            s.startup + (if(id==current) 0L else s.cost) + (if(id!=current && s.count==0 && s.errors==0) 1600 else 0) - (if(explore) 2500 else 0) + 2400.0*s.errors/(1+s.count+s.errors) +\n+            s.startup + (if(id==current) 0L else s.cost) + (if(id!=current && s.count==0 && s.errors==0) 1600 else 0) + 2400.0*s.errors/(1+s.count+s.errors) +\n                 s.ping*0.4 + (if(s.speed>0) 800/s.speed.coerceAtLeast(1.0) else 80.0) +\n                 (if(s.blockedUntil>time) 100000 else 0) -\n                 (if(id==winner) 1100 else 0) - (if(id==current) 850 else 0)\ndiff --git a/shared/src/jvmSharedMain/kotlin/com/music/bitchord/data/innertube/StreamResolver.kt b/shared/src/jvmSharedMain/kotlin/com/music/bitchord/data/innertube/StreamResolver.kt\nindex cad9069..537648a 100644\n--- a/shared/src/jvmSharedMain/kotlin/com/music/bitchord/data/innertube/StreamResolver.kt\n+++ b/shared/src/jvmSharedMain/kotlin/com/music/bitchord/data/innertube/StreamResolver.kt\n@@ -86,10 +86,6 @@ object StreamResolver {\n         playingId=id\n         if(prev!=id) onRouteSelection?.invoke(id)\n     }\n-    fun cancelRouteWalk(id:String) {\n-        val key=Flight(id,stamp())\n-        inFlight.remove(key)?.cancel()\n-    }\n     private val racing = java.util.concurrent.atomic.AtomicBoolean()\n     fun canPreload(id: String): Boolean {\n         val active = playingId\n@@ -99,14 +95,6 @@ object StreamResolver {\n     fun resolvingOther(id: String) = inFlight.keys.any { it.id != id }\n \n     @Volatile var tunnelId=\"\"\n-    @Volatile private var slowTunnel=\"\"\n-    @Volatile private var slowUntil=0L\n-    fun markSlow(server:String) {\n-        if(server==tunnelId) {\n-            slowTunnel=server\n-            slowUntil=MonotonicClock.nowMs()+60000L\n-        }\n-    }\n     private val trusted=ConcurrentHashMap<String,Long>()\n     fun requireProbe() { trusted.clear() }\n     fun cached(id:String)=recent[id]?.let {\n@@ -789,10 +777,10 @@ object StreamResolver {\n             return null\n         } ?: return null\n         if(requestedTunnel!=tunnelId) return null\n-        // Only defer repeat probes on a recently validated profile and CDN.\n+        // Only reuse validation of this exact media URL and session.\n         // First use, background, retry, uploads and premium keep deep validation.\n         val host=found.url.toHttpUrlOrNull()?.host\n-        val trustKey=\"$requestedOn|${found.profileId}|$host\"\n+        val trustKey=\"$requestedOn|${found.profileId}|${found.url}\"\n         val eligible=tunnelId.isNotEmpty() && !uploaded && !requireM4a && !premiumAudio() &&\n             host?.endsWith(\".googlevideo.com\")==true\n         if(eligible && requestedOn==stamp() && foreground(videoId) && skip.isEmpty() && client==null &&\n@@ -848,8 +836,7 @@ object StreamResolver {\n         }\n         // Keep the original head start for quality-sensitive requests.\n         val hedgeDelay = if (premiumAudio() || requireM4a) 1_500L else\n-            if(tunnelId.isNotEmpty() && slowTunnel==tunnelId && MonotonicClock.nowMs()<slowUntil)\n-                minOf(550L,routeMemory.hedgeDelayMs(videoId))\n+            if(tunnelId.isNotEmpty()) maxOf(850L,routeMemory.hedgeDelayMs(videoId))\n             else routeMemory.hedgeDelayMs(videoId)\n         var hedge: Deferred<Probed?>? = null\n         try {\n".encode('utf-8')
subprocess.run(['git','apply','--check','-'],input=patch,check=True)
subprocess.run(['git','apply','-'],input=patch,check=True)
