package com.music.bitchord.data

import com.music.bitchord.data.model.LikeStatus
import com.music.bitchord.data.model.Song
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class TasteRankerTest {
    private fun song(id: String, artist: String) = Song(id, id, artist, null)
    @Test fun keepsSeedAndExcludesDislikes() {
        val seed = song("seed", "A")
        val bad = song("bad", "B")
        val good = song("good", "A")
        assertEquals(listOf(seed, good), TasteRanker.rank(listOf(bad, seed, good, good), listOf(good), emptyList(), mapOf("bad" to LikeStatus.DISLIKE), "seed"))
    }
    @Test fun playlistAffinityPromotesMatchingArtists() {
        val unfamiliar = song("unknown", "Other")
        val candidate = song("new", "Favorite")
        val saved = (1..8).map { song("saved$it", "Favorite") }
        assertEquals(candidate, TasteRanker.rank(listOf(unfamiliar, candidate), saved, emptyList(), emptyMap()).first())
    }
    @Test fun coldStartPreservesServerOrder() {
        val songs = listOf(song("1", "A"), song("2", "B"))
        assertEquals(songs, TasteRanker.rank(songs, emptyList(), emptyList(), emptyMap()))
    }
    @Test fun diverseArtistCanInterruptRepeatedFavorites() {
        val repeated = (1..5).map { song("a$it", "A") }
        val other = song("b", "B")
        val ranked = TasteRanker.rank(repeated + other, listOf(repeated.first()), emptyList(), emptyMap())
        assertTrue(ranked.indexOf(other) < ranked.lastIndex)
    }
}
