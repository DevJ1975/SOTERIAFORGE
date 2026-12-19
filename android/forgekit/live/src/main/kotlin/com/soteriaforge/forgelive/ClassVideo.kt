package com.soteriaforge.forgelive

import kotlinx.coroutines.delay
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonPrimitive

// The rules of the class video that don't need a camera: who counts as a trainer, which
// tiles go first, what this learner may turn on, and waiting in the lobby. The app's
// ClassVideo.kt does the LiveKit side and asks these. The web learner has the same rules
// in apps/learner/src/app/pages/engage/engage.service.ts, so a class looks the same on
// a laptop and a phone.

/** A person's part in the class, from the metadata the server puts in their video token. */
enum class SeatRole {
    Host, Cohost, Observer, Learner;

    val isTrainer: Boolean get() = this == Host || this == Cohost

    companion object {
        /**
         * Reads `{"role": "host"}` from a participant's metadata. Older servers sent no
         * metadata at all, and anything we can't read counts as "don't know" (null), not
         * as a learner, so the caller can fall back to the share-screen grant.
         */
        fun fromMetadata(metadata: String?): SeatRole? {
            if (metadata.isNullOrBlank()) return null
            val role = runCatching {
                (Json.parseToJsonElement(metadata) as? JsonObject)?.get("role")?.jsonPrimitive?.contentOrNull
            }.getOrNull()
            return when (role) {
                "host" -> Host
                "cohost" -> Cohost
                "observer" -> Observer
                "learner" -> Learner
                else -> null
            }
        }
    }
}

/**
 * What this learner may send to the class right now. The trainer hands these out and
 * takes them back during the class (the `sources` list in the session state, and the
 * same grants on the video server), so the buttons follow it rather than a setting.
 */
data class MediaRights(val microphone: Boolean, val camera: Boolean, val screen: Boolean) {
    companion object {
        val None = MediaRights(microphone = false, camera = false, screen = false)

        /** From the API's names: `microphone`, `camera`, `screen_share`. */
        fun of(sources: Collection<String>) = MediaRights(
            microphone = "microphone" in sources,
            camera = "camera" in sources,
            screen = "screen_share" in sources,
        )
    }
}

/** One picture in the video strip: a person's camera, or a screen someone is sharing. */
data class VideoTile(
    val id: String,
    val name: String,
    val trainer: Boolean,
    val screen: Boolean,
    val local: Boolean,
    val hasVideo: Boolean,
    val speaking: Boolean = false,
)

object VideoTiles {
    /**
     * The order the strip shows: a shared screen first (it is what the trainer wants
     * everyone looking at), then trainers' cameras, then everyone else, and this
     * learner's own camera last because they know what they look like. Within a group
     * people with their camera on come before those without, then by name, so tiles
     * don't jump around as people talk.
     */
    fun ordered(tiles: List<VideoTile>): List<VideoTile> = tiles.sortedWith(
        compareBy<VideoTile> { if (it.screen) 0 else if (it.local) 3 else if (it.trainer) 1 else 2 }
            .thenBy { !it.hasVideo }
            .thenBy { it.name.lowercase() },
    )

    /** The tile to show big: a shared screen, else the trainer who is talking, else a trainer. */
    fun spotlight(tiles: List<VideoTile>): VideoTile? =
        tiles.firstOrNull { it.screen && it.hasVideo }
            ?: tiles.firstOrNull { it.trainer && !it.local && it.speaking && it.hasVideo }
            ?: tiles.firstOrNull { it.trainer && !it.local && it.hasVideo }
            ?: tiles.firstOrNull { it.trainer && !it.local }
}

/**
 * Getting class video credentials, through the lobby. When the classroom has a lobby
 * the server answers `waiting: true` until a trainer lets the learner in, so this asks
 * again every few seconds. A 403 (turned away, or the room is locked) comes out as the
 * API's exception; cancelling the caller's coroutine stops the wait.
 */
class MediaLobby(
    private val api: LiveApi,
    private val pollMs: Long = 4_000,
) {
    suspend fun admit(classroomId: String, onWaiting: (Boolean) -> Unit = {}): MediaJoin {
        var answer = api.mediaJoin(classroomId)
        while (answer.waiting) {
            onWaiting(true)
            delay(pollMs)
            answer = api.mediaJoin(classroomId)
        }
        onWaiting(false)
        return answer
    }
}
