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
p.write_text(p.read_text().split('internal data class ProxySpeedSample')[0].replace('import com.music.bitchord.data.Http',''))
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
p=d/'ui/components/ProxyEditorAlert.kt'
edit(p,'import androidx.compose.foundation.layout.Column','''import com.music.bitchord.proxy.*
import com.music.bitchord.data.AppProxyRoute
import androidx.compose.foundation.layout.Column''')
edit(p,'    val saved = AppSettings.proxyConfig','''    val wg = rememberWireGuardImportUiState()
    WireGuardImportRestartDialog(wg)
    val endpoint = AppWireGuard.endpoint
    val saved = AppSettings.proxyConfig''')
edit(p,'val canSave = !testing && validation == null','val canSave = !testing && !wg.importing && endpoint == null && validation == null')
edit(p,'val canTest = canSave && draft.enabled','val canTest = !testing && !wg.importing && (AppWireGuard.isReady || (canSave && draft.enabled))')
edit(p,'if (!testing) onDismiss()', 'if (!testing && !wg.importing && !wg.restartRequired) onDismiss()')
edit(p,'            status = status,','''            status = wg.error?.let { ProxyStatus(it, false) } ?: status,''')
edit(p,'            ProxyToggleRow(','''            AlertAction(
                label = stringResource(if (wg.importing) R.string.fourpril_conf_importing else R.string.link_import),
                emphasised = false, enabled = !testing && !wg.importing,
                onClick = wg.openConf,
            )
            AlertRule()
            if (endpoint != null) {
                Text(stringResource(if (AppWireGuard.isReady) R.string.link_ready else R.string.link_blocked),
                    color = MaterialTheme.colorScheme.onSurface)
            } else {
            ProxyToggleRow(''')
edit(p,'        }\n        AlertRule()', '            }\n        }\n        AlertRule()')
edit(p,'ProxyTester.test(draft.toConfig())','ProxyTester.test(endpoint ?: draft.toConfig())')
edit(p,'        AlertAction(\n            label = stringResource(R.string.proxy_save)', '''        if (endpoint != null) {
            AlertAction(label = stringResource(R.string.link_disable), emphasised = false,
                enabled = !testing && !wg.importing, onClick = {
                    AppProxyStore.save(context, AppProxyRoute.DIRECT)
                    wg.confirmRestart()
                })
        } else {
        AlertAction(
            label = stringResource(R.string.proxy_save)''')
edit(p,'        AlertRule()\n        AlertAction(\n            label = stringResource(R.string.cancel),\n            emphasised = false,\n            enabled = !testing,','''        }
        AlertRule()
        AlertAction(
            label = stringResource(R.string.cancel),
            emphasised = false,
            enabled = !testing && !wg.importing,''')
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
