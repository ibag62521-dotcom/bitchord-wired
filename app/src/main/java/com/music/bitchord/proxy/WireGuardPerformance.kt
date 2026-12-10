package com.music.bitchord.proxy

import android.content.Context
import android.os.SystemClock
import app.morphe.extension.shared.wireguard.NativeTunnel
import com.music.bitchord.data.AppProxyKind
import com.music.bitchord.data.Http
import java.io.IOException
import java.util.concurrent.TimeUnit
import kotlin.coroutines.resume
import kotlinx.coroutines.suspendCancellableCoroutine
import okhttp3.CacheControl
import okhttp3.Call
import okhttp3.Callback
import okhttp3.Request
import okhttp3.Response
import okio.Buffer

internal enum class TunnelDns(val addresses: String?) {
    PROFILE(null),
    CLOUDFLARE("1.1.1.1, 1.0.0.1"),
    GOOGLE("8.8.8.8, 8.8.4.4"),
}

/** Optional overrides. The encrypted imported profile remains the source of defaults. */
internal data class WireGuardPerformance(
    val mtu: Int = 0,
    val dns: TunnelDns = TunnelDns.PROFILE,
    val keepalive: Boolean = false,
) {
    fun applyTo(profile: String): String {
        if (this == WireGuardPerformance()) return profile
        var section = ""
        return buildString {
            for (line in profile.lineSequence()) {
                val directive = line.trimStart('\uFEFF').substringBefore('#').trim()
                if (directive.startsWith('[')) {
                    section = directive.lowercase()
                    appendLine(line)
                    when (section) {
                        "[interface]" -> {
                            if (mtu != 0) appendLine("MTU = $mtu")
                            dns.addresses?.let { appendLine("DNS = $it") }
                        }
                        "[peer]" -> if (keepalive) appendLine("PersistentKeepalive = 25")
                    }
                    continue
                }
                val key = directive.substringBefore('=').trim().lowercase()
                val replaced = when (section) {
                    "[interface]" -> (mtu != 0 && key == "mtu") ||
                        (dns != TunnelDns.PROFILE && key == "dns")
                    "[peer]" -> keepalive && key == "persistentkeepalive"
                    else -> false
                }
                if (!replaced) appendLine(line)
            }
        }
    }

    fun save(context: Context) {
        require(mtu in MTU_OPTIONS)
        // The native validator checks that DNS remains inside the peer's AllowedIPs.
        NativeTunnel.validate(applyTo(WireGuardProfileStore.load(context)))
        check(
            preferences(context).edit()
                .putInt("mtu", mtu)
                .putString("dns", dns.name)
                .putBoolean("keepalive", keepalive)
                .commit(),
        ) { "Could not save WireGuard performance settings" }
    }

    companion object {
        val MTU_OPTIONS = listOf(0, 1420, 1380, 1360, 1280)
        private const val PREFS = "bitchord_wireguard_performance"

        private fun preferences(context: Context) = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)

        fun read(context: Context): WireGuardPerformance {
            val prefs = preferences(context)
            val dns = TunnelDns.entries.firstOrNull { it.name == prefs.getString("dns", null) }
                ?: TunnelDns.PROFILE
            return WireGuardPerformance(
                mtu = prefs.getInt("mtu", 0).takeIf { it in MTU_OPTIONS } ?: 0,
                dns = dns,
                keepalive = prefs.getBoolean("keepalive", false),
            )
        }

        fun reset(context: Context) {
            check(preferences(context).edit().clear().commit()) {
                "Could not reset WireGuard performance settings"
            }
        }
    }
}

internal data class ProxySpeedSample(val responseMs: Long, val megabitsPerSecond: Double)

private const val SPEED_TEST_BYTES = 2L * 1024 * 1024

internal suspend fun measureWireGuardSpeed(): ProxySpeedSample? {
    if (!AppWireGuard.isReady || Http.configuredRoute.kind != AppProxyKind.WIREGUARD_LOCAL) return null
    val request = Request.Builder()
        .url("https://speed.cloudflare.com/__down?bytes=$SPEED_TEST_BYTES")
        .cacheControl(CacheControl.FORCE_NETWORK)
        .header("Accept-Encoding", "identity")
        .build()
    // Reuse the live tunnel/client pool and forbid redirects to another test host.
    val call = Http.client.newBuilder().followRedirects(false).build().newCall(request)
    call.timeout().timeout(25, TimeUnit.SECONDS)
    return suspendCancellableCoroutine { continuation ->
        continuation.invokeOnCancellation { call.cancel() }
        val startedAt = SystemClock.elapsedRealtimeNanos()
        call.enqueue(object : Callback {
            override fun onFailure(call: Call, e: IOException) {
                continuation.resume(null)
            }

            override fun onResponse(call: Call, response: Response) {
                val headersAt = SystemClock.elapsedRealtimeNanos()
                val result = try {
                    response.use {
                        val source = it.body?.source()
                        if (it.code != 200 || source == null) return@use null
                        val buffer = Buffer()
                        var remaining = SPEED_TEST_BYTES
                        while (remaining > 0) {
                            val count = source.read(buffer, minOf(remaining, 8192L))
                            if (count <= 0) return@use null
                            buffer.clear()
                            remaining -= count
                        }
                        val downloadNanos = (SystemClock.elapsedRealtimeNanos() - headersAt).coerceAtLeast(1L)
                        ProxySpeedSample(
                            responseMs = TimeUnit.NANOSECONDS.toMillis(headersAt - startedAt),
                            megabitsPerSecond = SPEED_TEST_BYTES * 8000.0 / downloadNanos,
                        )
                    }
                } catch (_: IOException) {
                    null
                }
                continuation.resume(result)
            }
        })
    }
}
