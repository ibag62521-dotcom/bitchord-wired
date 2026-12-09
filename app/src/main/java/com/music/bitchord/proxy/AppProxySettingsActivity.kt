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
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.SwitchDefaults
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
import com.music.bitchord.ui.icons.SfIcons
import com.music.bitchord.ui.screens.RowDivider
import com.music.bitchord.ui.screens.SettingsGroup
import com.music.bitchord.ui.screens.SettingsPageTitle
import com.music.bitchord.ui.screens.SettingsRow
import com.music.bitchord.ui.theme.BitChordTheme
import com.music.bitchord.ui.theme.SystemBarIcons
import java.io.IOException
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import okhttp3.Request

private enum class ConnectionTest { UNTESTED, RUNNING, PASSED, FAILED }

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
        val scope = rememberCoroutineScope()
        val scroll = rememberScrollState()
        val title = stringResource(R.string.fourpril_proxy_settings_title)
        val canEdit = !importer.importing && !importer.restartRequired && restartForMode == null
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
                                Switch(
                                    checked = useProxy,
                                    onCheckedChange = changeProxy,
                                    enabled = canEdit,
                                    colors = SwitchDefaults.colors(
                                        checkedThumbColor = Color.White,
                                        checkedTrackColor = Color(0xFF298C46),
                                    ),
                                    modifier = Modifier.padding(start = 4.dp),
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
