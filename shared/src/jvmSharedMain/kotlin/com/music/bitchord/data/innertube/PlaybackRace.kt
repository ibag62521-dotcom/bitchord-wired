package com.music.bitchord.data.innertube

import kotlinx.coroutines.Deferred
import kotlinx.coroutines.selects.select

internal enum class PlaybackRaceRoute { DIRECT, ALTERNATE }

internal data class PlaybackRaceWinner<T>(val value: T, val route: PlaybackRaceRoute)

/** A miss cannot beat a verified result. Cancel only after the winner is known. */
internal suspend fun <T : Any> firstVerifiedPlayback(
    direct: Deferred<T?>,
    alternate: Deferred<T?>,
): PlaybackRaceWinner<T>? = try {
    select {
        direct.onAwait { value ->
            value?.let { PlaybackRaceWinner(it, PlaybackRaceRoute.DIRECT) }
                ?: alternate.await()?.let { PlaybackRaceWinner(it, PlaybackRaceRoute.ALTERNATE) }
        }
        alternate.onAwait { value ->
            value?.let { PlaybackRaceWinner(it, PlaybackRaceRoute.ALTERNATE) }
                ?: direct.await()?.let { PlaybackRaceWinner(it, PlaybackRaceRoute.DIRECT) }
        }
    }
} finally {
    direct.cancel()
    alternate.cancel()
}
