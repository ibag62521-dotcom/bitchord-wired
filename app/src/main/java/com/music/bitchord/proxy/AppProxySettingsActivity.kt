package com.music.bitchord.proxy

import android.os.Bundle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.appcompat.app.AppCompatActivity
import androidx.compose.foundation.background
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.music.bitchord.R
import com.music.bitchord.data.AppProxyKind
import com.music.bitchord.data.AppProxyRoute
import com.music.bitchord.data.Http
import com.music.bitchord.data.settings.AppSettings
import com.music.bitchord.data.settings.ThemeMode
import com.music.bitchord.ui.components.FrostedTopBar
import com.music.bitchord.ui.components.IosSwitch
import com.music.bitchord.ui.icons.SfIcons
import com.music.bitchord.ui.screens.RowDivider
import com.music.bitchord.ui.screens.SettingsGroup
import com.music.bitchord.ui.screens.SettingsPageTitle
import com.music.bitchord.ui.screens.SettingsRow
import com.music.bitchord.ui.theme.BitChordTheme
import com.music.bitchord.ui.theme.SystemBarIcons
import java.io.IOException
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.Request

private enum class ConnectionTest { UNTESTED, RUNNING, PASSED, FAILED }

private enum class PerformanceField(val title: Int, val detail: Int, val values: List<Int>) {
    MTU(R.string.proxy_performance_mtu, R.string.proxy_performance_mtu_detail, WireGuardPerformance.MTU_OPTIONS),
    DNS(R.string.proxy_performance_dns, R.string.proxy_performance_dns_detail, TunnelDns.entries.indices.toList()),
    KEEPALIVE(R.string.proxy_performance_keepalive, R.string.proxy_performance_keepalive_detail, listOf(0, 1));

    fun selected(options: WireGuardPerformance): Int = when (this) {
        MTU -> options.mtu
        DNS -> options.dns.ordinal
        KEEPALIVE -> if (options.keepalive) 1 else 0
    }

    fun update(options: WireGuardPerformance, value: Int): WireGuardPerformance = when (this) {
        MTU -> options.copy(mtu = value)
        DNS -> options.copy(dns = TunnelDns.entries[value])
        KEEPALIVE -> options.copy(keepalive = value == 1)
    }

    @Composable
    fun label(value: Int): String = when {
        value == 0 -> stringResource(R.string.proxy_performance_profile)
        this == MTU -> stringResource(R.string.proxy_performance_mtu_value, value)
        this == KEEPALIVE -> stringResource(R.string.proxy_performance_keepalive_25)
        TunnelDns.entries[value] == TunnelDns.CLOUDFLARE -> stringResource(R.string.proxy_performance_cloudflare)
        else -> stringResource(R.string.proxy_performance_google)
    }
}

class AppProxySettingsActivity : AppCompatActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            val theme by AppSettings.themeMode.collectAsStateWithLifecycle()
            val appFont by AppSettings.appFont.collectAsStateWithLifecycle()
            val darkTheme = when (theme) {
                ThemeMode.SYSTEM -> isSystemInDarkTheme()
                ThemeMode.LIGHT -> false
                ThemeMode.DARK -> true
            }
            BitChordTheme(darkTheme = darkTheme, font = appFont) {
                SystemBarIcons(dark = !darkTheme)
                NetworkSettings(darkTheme)
            }
        }
    }

    @Composable
    private fun NetworkSettings(darkTheme: Boolean) {
        val importer = rememberWireGuardImportUiState()
        val profileInstalled = remember { WireGuardProfileStore.hasProfile(this) }
        val endpoint by produceState<String?>(null, profileInstalled) {
            if (profileInstalled) {
                value = withContext(Dispatchers.IO) {
                    runCatching {
                        WireGuardProfileStore.load(this@AppProxySettingsActivity).lineSequence()
                            .map { it.substringBefore('#') }
                            .firstNotNullOfOrNull { line ->
                                if (line.substringBefore('=').trim().equals("Endpoint", ignoreCase = true)) {
                                    line.substringAfter('=', "").trim().take(100).ifEmpty { null }
                                } else {
                                    null
                                }
                            }
                    }.getOrNull()
                }
            }
        }
        val useProxy = remember { AppProxyStore.read(this).kind == AppProxyKind.WIREGUARD_LOCAL }
        val ready = useProxy && AppWireGuard.isReady &&
            Http.configuredRoute.kind == AppProxyKind.WIREGUARD_LOCAL
        var restartForMode by remember { mutableStateOf<Boolean?>(null) }
        var saveFailed by remember { mutableStateOf(false) }
        var test by remember { mutableStateOf(ConnectionTest.UNTESTED) }
        val tuning = remember { WireGuardPerformance.read(this) }
        var editedField by remember { mutableStateOf<PerformanceField?>(null) }
        var savingTuning by remember { mutableStateOf(false) }
        var tuningFailed by remember { mutableStateOf(false) }
        var speedTest by remember { mutableStateOf(ConnectionTest.UNTESTED) }
        var speedSample by remember { mutableStateOf<ProxySpeedSample?>(null) }
        val scope = rememberCoroutineScope()
        val scroll = rememberScrollState()
        val title = stringResource(R.string.fourpril_proxy_settings_title)
        val canEdit = !importer.importing && !importer.restartRequired && restartForMode == null &&
            !savingTuning && speedTest != ConnectionTest.RUNNING
        val green = if (darkTheme) Color(0xFF62DD8B) else Color(0xFF197536)

        val changeProxy: (Boolean) -> Unit = { enabled ->
            saveFailed = false
            if (enabled && !profileInstalled) importer.openConf()
            else restartForMode = enabled
        }

        Surface(
            modifier = Modifier.fillMaxSize(),
            color = MaterialTheme.colorScheme.background,
        ) {
            Column(Modifier.fillMaxSize().navigationBarsPadding()) {
                FrostedTopBar(
                    title = title,
                    scrolled = { scroll.value > 0 },
                    onBack = { finish() },
                )
                Column(
                    Modifier.fillMaxWidth().weight(1f).verticalScroll(scroll),
                ) {
                    SettingsPageTitle(title)
                    ConnectionCard(useProxy, profileInstalled, ready, test, endpoint, green)

                    SettingsGroup(header = stringResource(R.string.fourpril_proxy_options)) {
                        SettingsRow(
                            title = stringResource(R.string.fourpril_proxy_use),
                            enabled = canEdit,
                            trailing = {
                                IosSwitch(
                                    checked = useProxy,
                                    onCheckedChange = changeProxy,
                                    enabled = canEdit,
                                )
                            },
                        )
                        RowDivider()
                        val on = stringResource(R.string.fourpril_proxy_enabled)
                        val off = stringResource(R.string.fourpril_proxy_off)
                        ProxyDetail(
                            stringResource(R.string.fourpril_proxy_auto_connect),
                            if (useProxy) on else off,
                            Modifier.padding(horizontal = 16.dp, vertical = 16.dp),
                        )
                        RowDivider()
                        ProxyDetail(
                            stringResource(R.string.fourpril_proxy_auto_retry),
                            if (ready) stringResource(R.string.fourpril_proxy_managed) else off,
                            Modifier.padding(horizontal = 16.dp, vertical = 16.dp),
                        )
                        RowDivider()
                        SettingsRow(
                            icon = SfIcons.Language,
                            title = stringResource(R.string.fourpril_proxy_server),
                            subtitle = endpoint ?: stringResource(
                                if (profileInstalled) R.string.fourpril_conf_saved
                                else R.string.fourpril_proxy_no_server,
                            ),
                            enabled = canEdit,
                            onClick = importer.openConf,
                        )
                        RowDivider()
                        SettingsRow(
                            icon = SfIcons.FileDownload,
                            title = stringResource(
                                if (importer.importing) R.string.fourpril_conf_importing
                                else R.string.fourpril_proxy_import_conf,
                            ),
                            enabled = canEdit,
                            onClick = importer.openConf,
                        )
                        RowDivider()
                        SettingsRow(
                            icon = SfIcons.ShowChart,
                            title = stringResource(R.string.fourpril_proxy_test),
                            subtitle = when (test) {
                                ConnectionTest.RUNNING -> stringResource(R.string.fourpril_proxy_testing)
                                ConnectionTest.PASSED -> stringResource(R.string.fourpril_proxy_connected)
                                ConnectionTest.FAILED -> stringResource(R.string.fourpril_proxy_test_failed)
                                ConnectionTest.UNTESTED -> null
                            },
                            enabled = ready && canEdit && test != ConnectionTest.RUNNING,
                            onClick = {
                                test = ConnectionTest.RUNNING
                                scope.launch {
                                    test = if (testWireGuard()) ConnectionTest.PASSED else ConnectionTest.FAILED
                                }
                            },
                        )
                    }

                    SettingsGroup(header = stringResource(R.string.proxy_performance_title)) {
                        PerformanceField.entries.forEach { field ->
                            SettingsRow(
                                title = stringResource(field.title),
                                subtitle = field.label(field.selected(tuning)),
                                enabled = canEdit && profileInstalled,
                                onClick = {
                                    tuningFailed = false
                                    editedField = field
                                },
                            )
                            RowDivider()
                        }
                        val sample = speedSample
                        SettingsRow(
                            icon = SfIcons.ShowChart,
                            title = stringResource(R.string.proxy_performance_measure),
                            subtitle = when {
                                speedTest == ConnectionTest.RUNNING ->
                                    stringResource(R.string.proxy_performance_measuring)
                                speedTest == ConnectionTest.FAILED ->
                                    stringResource(R.string.proxy_performance_measure_failed)
                                sample != null -> stringResource(
                                    R.string.proxy_performance_result, sample.responseMs, sample.megabitsPerSecond,
                                )
                                else -> stringResource(R.string.proxy_performance_measure_detail)
                            },
                            enabled = ready && canEdit && test != ConnectionTest.RUNNING,
                            onClick = {
                                speedTest = ConnectionTest.RUNNING
                                speedSample = null
                                scope.launch {
                                    val result = measureWireGuardSpeed()
                                    speedSample = result
                                    speedTest = if (result == null) ConnectionTest.FAILED else ConnectionTest.PASSED
                                }
                            },
                        )
                    }

                    val error = importer.error ?: if (saveFailed) {
                        stringResource(R.string.fourpril_proxy_save_failed)
                    } else null
                    error?.let {
                        Text(
                            text = it,
                            style = MaterialTheme.typography.bodyMedium,
                            color = MaterialTheme.colorScheme.error,
                            modifier = Modifier.padding(start = 20.dp, end = 20.dp, top = 10.dp),
                        )
                    }
                    Text(
                        text = stringResource(R.string.fourpril_proxy_scope),
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        modifier = Modifier.padding(start = 20.dp, end = 20.dp, top = 14.dp, bottom = 14.dp),
                    )
                    Button(
                        onClick = { changeProxy(!useProxy || !profileInstalled) },
                        enabled = canEdit,
                        modifier = Modifier.fillMaxWidth().padding(horizontal = 16.dp).heightIn(min = 52.dp),
                    ) {
                        Text(
                            stringResource(
                                when {
                                    !profileInstalled -> R.string.fourpril_proxy_import_conf
                                    useProxy -> R.string.fourpril_proxy_disconnect
                                    else -> R.string.fourpril_proxy_connect
                                },
                            ),
                        )
                    }
                    Spacer(Modifier.height(24.dp))
                }
            }
        }

        editedField?.let { field ->
            PerformanceDialog(
                field = field,
                initial = field.selected(tuning),
                saving = savingTuning,
                failed = tuningFailed,
                onDismiss = { if (!savingTuning) editedField = null },
                onApply = { value ->
                    savingTuning = true
                    tuningFailed = false
                    scope.launch {
                        try {
                            withContext(Dispatchers.IO) {
                                field.update(tuning, value).save(this@AppProxySettingsActivity)
                            }
                            AppProxyRelaunchActivity.restartFrom(this@AppProxySettingsActivity)
                        } catch (error: CancellationException) {
                            throw error
                        } catch (_: Exception) {
                            tuningFailed = true
                        } catch (_: LinkageError) {
                            tuningFailed = true
                        } finally {
                            savingTuning = false
                        }
                    }
                },
            )
        }
        WireGuardImportRestartDialog(importer)
        restartForMode?.let { enabled ->
            AlertDialog(
                onDismissRequest = { restartForMode = null },
                title = {
                    Text(stringResource(if (enabled) R.string.fourpril_proxy_connect else R.string.fourpril_proxy_disconnect))
                },
                text = { Text(stringResource(R.string.fourpril_proxy_restart_message)) },
                dismissButton = {
                    TextButton(onClick = { restartForMode = null }) { Text(stringResource(android.R.string.cancel)) }
                },
                confirmButton = {
                    TextButton(
                        onClick = {
                            try {
                                val route = if (enabled) {
                                    AppProxyRoute(AppProxyKind.WIREGUARD_LOCAL, "127.0.0.1", 9)
                                } else AppProxyRoute.DIRECT
                                AppProxyStore.save(this, route)
                                AppProxyRelaunchActivity.restartFrom(this)
                            } catch (_: IllegalStateException) {
                                saveFailed = true
                                restartForMode = null
                            }
                        },
                    ) {
                        Text(stringResource(R.string.fourpril_proxy_restart_confirm))
                    }
                },
            )
        }
    }
}

@Composable
private fun PerformanceDialog(
    field: PerformanceField,
    initial: Int,
    saving: Boolean,
    failed: Boolean,
    onDismiss: () -> Unit,
    onApply: (Int) -> Unit,
) {
    var selected by remember(field, initial) { mutableStateOf(initial) }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(stringResource(field.title)) },
        text = {
            Column {
                Text(stringResource(field.detail))
                field.values.forEach { choice ->
                    Row(
                        modifier = Modifier.fillMaxWidth()
                            .selectable(selected = selected == choice, enabled = !saving) { selected = choice }
                            .heightIn(min = 48.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(12.dp),
                    ) {
                        RadioButton(selected = selected == choice, onClick = null, enabled = !saving)
                        Text(field.label(choice))
                    }
                }
                if (failed) {
                    Text(
                        stringResource(R.string.proxy_performance_save_failed),
                        color = MaterialTheme.colorScheme.error,
                    )
                }
            }
        },
        dismissButton = {
            TextButton(onClick = onDismiss, enabled = !saving) { Text(stringResource(android.R.string.cancel)) }
        },
        confirmButton = {
            TextButton(onClick = { onApply(selected) }, enabled = !saving && selected != initial) {
                Text(stringResource(R.string.fourpril_proxy_restart_confirm))
            }
        },
    )
}

@Composable
private fun ConnectionCard(
    useProxy: Boolean,
    profileInstalled: Boolean,
    ready: Boolean,
    test: ConnectionTest,
    endpoint: String?,
    green: Color,
) {
    val status = when {
        !useProxy -> R.string.fourpril_proxy_disconnected
        !profileInstalled -> R.string.fourpril_proxy_no_server
        !ready && AppWireGuard.isBlocked -> R.string.fourpril_proxy_blocked
        !ready -> R.string.fourpril_proxy_disconnected
        test == ConnectionTest.PASSED -> R.string.fourpril_proxy_connected
        test == ConnectionTest.FAILED -> R.string.fourpril_proxy_test_failed
        test == ConnectionTest.RUNNING -> R.string.fourpril_proxy_testing
        else -> R.string.fourpril_proxy_ready
    }
    val statusColor = when (status) {
        R.string.fourpril_proxy_connected -> green
        R.string.fourpril_proxy_blocked, R.string.fourpril_proxy_test_failed -> MaterialTheme.colorScheme.error
        else -> MaterialTheme.colorScheme.onSurface
    }
    val protocol = stringResource(R.string.fourpril_proxy_protocol)
    SettingsGroup(header = stringResource(R.string.fourpril_proxy_status)) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                Box(
                    Modifier.size(46.dp).background(statusColor.copy(alpha = 0.12f), CircleShape),
                    contentAlignment = Alignment.Center,
                ) {
                    Icon(
                        imageVector = if (test == ConnectionTest.PASSED) SfIcons.CloudDone else SfIcons.Lock,
                        contentDescription = null,
                        tint = statusColor,
                        modifier = Modifier.size(21.dp),
                    )
                }
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text(
                        stringResource(status),
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.SemiBold,
                        color = statusColor,
                    )
                    Text(
                        if (endpoint == null) protocol else stringResource(R.string.fourpril_proxy_endpoint, endpoint),
                        style = MaterialTheme.typography.bodyMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
            }
            HorizontalDivider(color = MaterialTheme.colorScheme.outline)
            ProxyDetail(
                stringResource(R.string.fourpril_proxy_method),
                stringResource(if (useProxy) R.string.fourpril_proxy_app_only else R.string.fourpril_proxy_direct),
            )
            ProxyDetail(
                stringResource(R.string.fourpril_proxy_system_vpn),
                stringResource(R.string.fourpril_proxy_not_used),
            )
        }
    }
}

@Composable
private fun ProxyDetail(label: String, value: String, modifier: Modifier = Modifier) {
    Row(
        modifier.fillMaxWidth(),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text(
            label,
            modifier = Modifier.weight(1f),
            style = MaterialTheme.typography.bodyMedium,
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
        Text(value, style = MaterialTheme.typography.bodyMedium, textAlign = TextAlign.End)
    }
}

private suspend fun testWireGuard(): Boolean = withContext(Dispatchers.IO) {
    if (Http.configuredRoute.kind != AppProxyKind.WIREGUARD_LOCAL) return@withContext false
    val request = Request.Builder().url("https://www.google.com/generate_204").build()
    val call = Http.client.newCall(request)
    call.timeout().timeout(8, TimeUnit.SECONDS)
    try {
        call.execute().use { response -> response.code == 204 }
    } catch (_: IOException) {
        false
    }
}
