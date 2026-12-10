package com.music.bitchord.playback

import android.net.Uri
import androidx.media3.common.MediaItem
import com.music.bitchord.data.listentogether.ListenTogether
import com.music.bitchord.data.model.Song
import com.music.bitchord.data.settings.AppSettings
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.update

/**
 * "Prefer music-only version": use the catalogue song when a match is ready.
 *
 * [PlaybackService] looks up the playing row and the next one. A video that
 * arrives before its answer can start with its own audio and artwork. If a
 * match arrives during playback, the service prepares it on the spare player.
 */
object MusicOnlyPlayback {
    /** Time budget for finding a separate audio version in the background. */
    const val ANSWER_TIMEOUT_MS = 15_000L

    /** Videos the listener switched to by hand from the player, which stay videos. */
    private val kept = MutableStateFlow<Set<String>>(emptySet())

    /** Videos whose version lookup has been handled for the current queue window. */
    private val settled = MutableStateFlow<Set<String>>(emptySet())

    /** Never in a party, where everyone hears the one cut — see [ListenTogether]. */
    fun isActive(): Boolean =
        AppSettings.preferMusicOnly.value && !ListenTogether.state.value.inParty

    /** Whether [videoId], a music video, shows its picture rather than its artwork. */
    fun showsPicture(videoId: String): Boolean = !isActive() || videoId in kept.value

    /** Whether this playback URI is a music video still owed its answer. */
    private fun needsLookup(uri: Uri): Boolean {
        if (uri.scheme != "bitchord" || uri.authority != "watch") return false
        // `m` marks a video row, and a row reverted by hand is that exact upload.
        if (uri.getQueryParameter("m") != "1") return false
        if (uri.getQueryParameter(DIRECT_YOUTUBE_PARAMETER) == "1") return false
        val videoId = mediaIdIn(uri) ?: return false
        return isActive() && videoId !in kept.value && videoId !in settled.value
    }

    /** A download has no `bitchord` URI, so it is never converted: it is what's on the device. */
    fun wants(item: MediaItem): Boolean = item.localConfiguration?.uri?.let(::needsLookup) == true

    /** The current queue window has an answer for [videoId]. */
    fun settle(videoId: String) = settled.update { it + videoId }

    /** A later play asks again, as a failed lookup may only have been the network. */
    fun forgetExcept(videoIds: Set<String>) = settled.update { it intersect videoIds }

    /** The listener switched to [videoId] by hand. */
    fun keep(videoId: String) = kept.update { it + videoId }

    /** The listener switched away from [videoId] by hand. */
    fun letGo(videoId: String) = kept.update { it - videoId }

    /** The setting changed, so nothing decided under the old value stands. */
    fun reset() {
        kept.value = emptySet()
        settled.value = emptySet()
    }
}

/**
 * This audio version, standing in [video]'s place in the queue.
 *
 * Not video-origin, unlike the player menu's switch: that flag is what keeps
 * Automix off a row, and the point of converting ahead of time is to have it on.
 */
fun Song.asMusicOnlyOf(video: Song): Song = copy(
    isVideoOrigin = false,
    queueTier = video.queueTier,
    queueEntryId = video.queueEntryId,
    radioName = video.radioName,
    playbackSource = video.playbackSource,
    playbackSourceType = video.playbackSourceType,
    playbackSourceId = video.playbackSourceId,
)
