package com.music.bitchord.data

import com.music.bitchord.data.model.LikeStatus
import com.music.bitchord.data.model.Song
import com.music.bitchord.data.model.normalizedArtistName

/** Deterministic bounded re-ranking of catalogue candidates, never an audio classifier. */
internal object TasteRanker {
    private fun keys(song: Song): Set<String> =
        (song.artists.map { it.name } + song.artist)
            .map(::normalizedArtistName).filter { it.isNotBlank() && it != "various artists" }.toSet()

    fun rank(
        candidates: List<Song>,
        saved: List<Song>,
        recent: List<Song>,
        ratings: Map<String, LikeStatus>,
        seedId: String? = null,
    ): List<Song> {
        val seed = candidates.firstOrNull { it.videoId == seedId }
        val pool = candidates.distinctBy { it.videoId }.filter {
            it.videoId != seed?.videoId && ratings[it.videoId] != LikeStatus.DISLIKE
        }
        if (saved.isEmpty() && recent.isEmpty() && ratings.isEmpty()) return candidates
        val artistWeights = mutableMapOf<String, Double>()
        val albumWeights = mutableMapOf<String, Double>()
        fun credit(song: Song, weight: Double) {
            if (ratings[song.videoId] == LikeStatus.DISLIKE) return
            keys(song).forEach { artistWeights[it] = (artistWeights[it] ?: 0.0) + weight }
            song.albumId?.let { albumWeights[it] = (albumWeights[it] ?: 0.0) + weight }
        }
        saved.distinctBy { it.videoId }.forEach { credit(it, 2.0) }
        recent.distinctBy { it.videoId }.take(100).forEachIndexed { i, song -> credit(song, 1.5 - i * 0.01) }
        val savedIds = saved.mapTo(HashSet()) { it.videoId }
        val recentIds = recent.take(20).mapTo(HashSet()) { it.videoId }
        val seedKeys = seed?.let(::keys).orEmpty()
        val scores = pool.mapIndexed { i, song ->
            val artist = keys(song).maxOfOrNull { artistWeights[it] ?: 0.0 } ?: 0.0
            val album = song.albumId?.let { albumWeights[it] } ?: 0.0
            // Server order remains a relevance prior; cap affinity to avoid a single artist dominating.
            val score = 3.0 / (1.0 + i * 0.12) + kotlin.math.ln(1.0 + artist) * 1.5 +
                kotlin.math.ln(1.0 + album) * 0.5 +
                (if (song.videoId in savedIds) 1.2 else 0.0) +
                (if (ratings[song.videoId] == LikeStatus.LIKE) 2.0 else 0.0) +
                (if (song.videoId in recentIds) -1.0 else 0.0) +
                (if (keys(song).any { it in seedKeys }) 0.8 else 0.0)
            song to score
        }.toMutableList()
        val result = mutableListOf<Song>()
        seed?.let(result::add)
        while (scores.isNotEmpty()) {
            val lastArtists = result.takeLast(3).flatMap { keys(it) }
            val index = scores.indices.maxByOrNull { i ->
                val (song, score) = scores[i]
                score - lastArtists.count { it in keys(song) } * 1.5
            } ?: break
            result += scores.removeAt(index).first
        }
        return result
    }
}
