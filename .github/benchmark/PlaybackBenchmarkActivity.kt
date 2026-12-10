package com.music.bitchord.benchmark

import android.app.Activity
import android.content.ComponentName
import android.os.Bundle
import android.os.SystemClock
import android.util.Log
import androidx.media3.common.PlaybackException
import androidx.media3.common.Player
import androidx.media3.session.MediaController
import androidx.media3.session.SessionToken
import com.music.bitchord.data.AppProxyKind
import com.music.bitchord.data.AppProxyRoute
import com.music.bitchord.data.Http
import com.music.bitchord.data.model.Song
import com.music.bitchord.playback.PlaybackService
import com.music.bitchord.playback.toMediaItem
import com.music.bitchord.proxy.AppProxyStore
import com.music.bitchord.proxy.AppWireGuard
import com.music.bitchord.proxy.WireGuardPerformance
import com.music.bitchord.proxy.WireGuardProfileStore
import okhttp3.Request
import java.io.File
import kotlin.concurrent.thread

class PlaybackBenchmarkActivity : Activity() {
    private var controller: MediaController? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        when (intent.getStringExtra("benchmark")) {
            "import" -> {
                val profile = File(filesDir, "benchmark.conf")
                try {
                    WireGuardProfileStore.saveValidated(
                        this,
                        profile.inputStream().use(WireGuardProfileStore::readPlaintext),
                    )
                    WireGuardPerformance.reset(this)
                    AppProxyStore.save(this, AppProxyRoute(AppProxyKind.WIREGUARD_LOCAL, "127.0.0.1", 9))
                    Log.i(TAG, "PROFILE_READY")
                } catch (e: Exception) {
                    Log.i(TAG, "FAIL import ${e.javaClass.simpleName}")
                } finally {
                    profile.delete()
                    finish()
                }
            }
            "check" -> thread {
                try {
                    check(Http.configuredRoute.kind == AppProxyKind.WIREGUARD_LOCAL && AppWireGuard.isReady)
                    val start = SystemClock.elapsedRealtime()
                    val request = Request.Builder().url("https://www.gstatic.com/generate_204").build()
                    Http.client.newCall(request).execute().use { response ->
                        check(response.code == 204)
                        Log.i(TAG, "PROXY_READY ${SystemClock.elapsedRealtime() - start}")
                    }
                } catch (e: Exception) {
                    Log.i(TAG, "FAIL proxy ${e.javaClass.simpleName}")
                }
                runOnUiThread { finish() }
            }
            "play" -> playTrack()
        }
    }

    private fun playTrack() {
        val song = Song(
            videoId = requireNotNull(intent.getStringExtra("video")),
            title = requireNotNull(intent.getStringExtra("title")),
            artist = requireNotNull(intent.getStringExtra("artist")),
            thumbnailUrl = null,
        )
        val token = SessionToken(this, ComponentName(this, PlaybackService::class.java))
        val pending = MediaController.Builder(this, token).buildAsync()
        pending.addListener({
            try {
                check(Http.configuredRoute.kind == AppProxyKind.WIREGUARD_LOCAL && AppWireGuard.isReady)
                val player = pending.get()
                controller = player
                player.stop()
                player.clearMediaItems()
                var start = 0L
                player.addListener(object : Player.Listener {
                    override fun onIsPlayingChanged(isPlaying: Boolean) {
                        if (!isPlaying || player.currentMediaItem?.mediaId != song.videoId || start == 0L) return
                        Log.i(TAG, "PLAYING ${song.videoId} ${SystemClock.elapsedRealtime() - start}")
                        player.removeListener(this)
                        finish()
                    }

                    override fun onPlayerError(error: PlaybackException) {
                        Log.i(TAG, "FAIL ${song.videoId} ${error.errorCodeName}")
                        player.removeListener(this)
                        finish()
                    }
                })
                start = SystemClock.elapsedRealtime()
                player.setMediaItem(song.toMediaItem())
                player.prepare()
                player.play()
            } catch (e: Exception) {
                Log.i(TAG, "FAIL ${song.videoId} ${e.javaClass.simpleName}")
                finish()
            }
        }, mainExecutor)
    }

    override fun onDestroy() {
        controller?.release()
        super.onDestroy()
    }

    private companion object {
        const val TAG = "BitChordBenchmark"
    }
}
