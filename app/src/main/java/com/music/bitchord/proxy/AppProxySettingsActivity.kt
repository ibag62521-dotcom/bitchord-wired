package com.music.bitchord.proxy

import android.os.Bundle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.appcompat.app.AppCompatActivity
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.rounded.Wifi
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.DialogProperties
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.music.bitchord.R
import com.music.bitchord.data.AppProxyKind
import com.music.bitchord.data.AppProxyRoute
import com.music.bitchord.data.settings.AppSettings
import com.music.bitchord.data.settings.ThemeMode
import com.music.bitchord.ui.components.FrostedTopBar
import com.music.bitchord.ui.icons.SfIcons
import com.music.bitchord.ui.screens.ChoiceGroup
import com.music.bitchord.ui.screens.SettingsGroup
import com.music.bitchord.ui.screens.SettingsPageTitle
import com.music.bitchord.ui.screens.SettingsRow
import com.music.bitchord.ui.theme.BitChordTheme
import com.music.bitchord.ui.theme.SystemBarIcons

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
            val importer = rememberWireGuardImportUiState()
            val profileInstalled = WireGuardProfileStore.hasProfile(this@AppProxySettingsActivity)
            val savedMode = remember { AppProxyStore.read(this@AppProxySettingsActivity).kind }
            var selectedMode by remember {
                mutableStateOf(
                    if (savedMode == AppProxyKind.WIREGUARD_LOCAL) AppProxyKind.WIREGUARD_LOCAL
                    else AppProxyKind.DIRECT,
                )
            }
            var restartForMode by remember { mutableStateOf(false) }
            var error by remember { mutableStateOf<String?>(null) }

            BitChordTheme(darkTheme = darkTheme, font = appFont) {
                SystemBarIcons(dark = !darkTheme)
                val title = stringResource(R.string.fourpril_proxy_settings_title)
                val scroll = rememberScrollState()
                val canEdit = !importer.importing && !importer.restartRequired && !restartForMode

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
                            Modifier.weight(1f).verticalScroll(scroll),
                        ) {
                            SettingsPageTitle(title)
                            ChoiceGroup(
                                options = listOf(AppProxyKind.DIRECT, AppProxyKind.WIREGUARD_LOCAL),
                                selected = selectedMode,
                                label = { mode ->
                                    stringResource(
                                        if (mode == AppProxyKind.DIRECT) R.string.fourpril_proxy_off
                                        else R.string.fourpril_proxy_wireguard,
                                    )
                                },
                                footer = null,
                                enabled = { canEdit },
                                onSelect = { mode ->
                                    selectedMode = mode
                                    error = null
                                },
                            )

                            SettingsGroup {
                                SettingsRow(
                                    icon = Icons.Rounded.Wifi,
                                    title = stringResource(
                                        if (importer.importing) R.string.fourpril_conf_importing
                                        else R.string.fourpril_proxy_import_conf,
                                    ),
                                    subtitle = stringResource(
                                        if (profileInstalled) R.string.fourpril_conf_saved
                                        else R.string.fourpril_conf_missing,
                                    ),
                                    enabled = canEdit,
                                    onClick = {
                                        error = null
                                        importer.openConf()
                                    },
                                )
                            }

                            listOfNotNull(importer.error, error).forEach { message ->
                                Text(
                                    text = message,
                                    color = MaterialTheme.colorScheme.error,
                                    style = MaterialTheme.typography.bodyMedium,
                                    modifier = Modifier.padding(
                                        start = 20.dp,
                                        end = 20.dp,
                                        top = 8.dp,
                                    ),
                                )
                            }

                            SettingsGroup(
                                footer = stringResource(R.string.fourpril_proxy_restart_message),
                            ) {
                                SettingsRow(
                                    icon = SfIcons.Check,
                                    title = stringResource(R.string.fourpril_proxy_apply_button),
                                    enabled = canEdit,
                                    onClick = {
                                        if (selectedMode == AppProxyKind.WIREGUARD_LOCAL &&
                                            !WireGuardProfileStore.hasProfile(this@AppProxySettingsActivity)
                                        ) {
                                            error = getString(R.string.fourpril_conf_missing)
                                        } else {
                                            try {
                                                AppProxyStore.save(
                                                    this@AppProxySettingsActivity,
                                                    if (selectedMode == AppProxyKind.DIRECT) {
                                                        AppProxyRoute.DIRECT
                                                    } else {
                                                        AppProxyRoute(
                                                            AppProxyKind.WIREGUARD_LOCAL,
                                                            "127.0.0.1",
                                                            9,
                                                        )
                                                    },
                                                )
                                                error = null
                                                restartForMode = true
                                            } catch (_: Exception) {
                                                error = getString(R.string.fourpril_conf_import_error)
                                            }
                                        }
                                    },
                                )
                            }
                            Spacer(Modifier.height(32.dp))
                        }
                    }
                }

                WireGuardImportRestartDialog(importer)

                if (restartForMode && !importer.restartRequired) {
                    AlertDialog(
                        onDismissRequest = {},
                        properties = DialogProperties(
                            dismissOnBackPress = false,
                            dismissOnClickOutside = false,
                        ),
                        title = { Text(stringResource(R.string.fourpril_proxy_apply_button)) },
                        text = { Text(stringResource(R.string.fourpril_proxy_restart_message)) },
                        confirmButton = {
                            TextButton(
                                onClick = {
                                    AppProxyRelaunchActivity.restartFrom(this@AppProxySettingsActivity)
                                },
                            ) {
                                Text(stringResource(R.string.fourpril_proxy_restart_confirm))
                            }
                        },
                    )
                }
            }
        }
    }
}
