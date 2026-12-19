package com.soteriaforge.forgelive

import kotlinx.serialization.Serializable
import java.net.URLDecoder
import java.net.URLEncoder
import java.time.OffsetDateTime
import java.time.format.DateTimeParseException

// The shapes of a live class as the learner's phone sees them (backend/apps/engage:
// sessions.state, immersive.pointer, views.JoinCodeView). Field names are the API's own
// camelCase. Fields the app doesn't use (the trainer's people list, the crew huddle) are
// simply not declared: the JSON settings ignore unknown keys.
//
// Mirrors apple/ForgeKit/Sources/ForgeLive/LiveModels.swift.

/** What learner devices do right now. Sent as a string so a new mode never breaks an old app. */
enum class FollowMode(val apiValue: String) {
    /** Devices show the trainer's beat. */
    Follow("follow"),

    /** Devices step through the lesson on their own. */
    Free("free"),

    /** Devices dim and point at the big screen. */
    EyesUp("eyes_up"),
    ;

    companion object {
        /** Anything unknown (a mode added after this build) is treated as following. */
        fun of(value: String?): FollowMode = entries.firstOrNull { it.apiValue == value } ?: Follow
    }
}

/**
 * Where the class is: the one small piece of shared state every device draws from. The
 * trainer moves it; devices hear about it over the event stream or the next poll.
 */
@Serializable
data class Pointer(
    val lessonId: String,
    val deckVersionId: String,
    val deckVersion: Int,
    val sceneId: String,
    val beatIndex: Int,
    /** Server clock, ISO 8601. Changes only when the scene or beat changes (or replays). */
    val beatStartedAt: String? = null,
    val followMode: String = "follow",
    /** Goes up on every move. A device ignores a pointer older than the one it holds. */
    val seq: Int = 0,
) {
    val mode: FollowMode get() = FollowMode.of(followMode)
}

/** The parts of `GET engage/sessions/<id>/state` the app uses. */
@Serializable
data class LiveState(
    val id: String,
    val classroomId: String,
    val title: String = "",
    /** `live` or `ended`. */
    val status: String,
    /** The class video: `livekit` (Forge's own) or `zoom`. */
    val provider: String? = null,
    /** Goes up whenever anything in the session changes; stale answers are dropped. */
    val version: Int,
    val serverTime: String,
    val me: Me,
    val pointer: Pointer? = null,
    /** The Hazard Board game, while one has been played in this session. */
    val board: BoardState? = null,
    /** The crew game (Hazard Bingo, Two Safe One Not, Tug-of-War), while one is played. */
    val game: CrewGameState? = null,
) {
    @Serializable
    data class Me(
        val isHost: Boolean = false,
        val removed: Boolean = false,
        val handRaised: Boolean = false,
        /** In the class lobby: the trainer hasn't let this person in yet. */
        val waiting: Boolean = false,
        /** The trainer picked this person to speak. */
        val calledOn: Boolean = false,
        /** What this person may send to the class video right now (camera, microphone...). */
        val sources: List<String> = emptyList(),
    )

    val isLive: Boolean get() = status == "live"
    val usesZoom: Boolean get() = provider == "zoom"
}

/** `POST engage/join`: the session a join code belongs to. */
@Serializable
data class JoinAnswer(
    val sessionId: String,
    val classroomId: String,
    val title: String = "",
    val hasLesson: Boolean = false,
)

/** `POST engage/sessions/<id>/events-ticket`: a one-use pass for the event stream. */
@Serializable
data class EventsTicket(val ticket: String, val path: String, val expiresIn: Int = 0)

/** One `state` event from the stream. The pointer rides along so devices move at once. */
@Serializable
data class LiveEvent(val sessionId: String, val version: Int, val pointer: Pointer? = null)

/** `GET engage/sessions/<id>/lesson`: the learner copy, once, at join. */
data class SessionLesson(
    val lessonId: String,
    val deckVersionId: String,
    val deckVersion: Int,
    /** The lesson itself, as text, straight to the Rust core. */
    val lessonJson: String,
)

/**
 * What a join QR code holds: `forgeimmersive://join?code=K7M2QX&tenant=acme`. The same
 * link opens the app from the phone's camera. A bare six-character code works too, with
 * or without the space the big screen shows ("K7M 2QX").
 */
object JoinLink {
    const val SCHEME = "forgeimmersive"

    data class Parsed(val code: String, val tenant: String?)

    fun url(code: String, tenant: String?): String = buildString {
        append("$SCHEME://join?code=").append(URLEncoder.encode(code, Charsets.UTF_8))
        if (tenant != null) append("&tenant=").append(URLEncoder.encode(tenant, Charsets.UTF_8))
    }

    fun parse(text: String): Parsed? {
        val trimmed = text.trim()
        val prefix = "$SCHEME://join"
        if (trimmed.startsWith(prefix, ignoreCase = true)) {
            val query = trimmed.substringAfter('?', "")
            val items = query.split('&').filter { it.isNotEmpty() }.associate { pair ->
                val name = pair.substringBefore('=')
                val value = URLDecoder.decode(pair.substringAfter('=', ""), Charsets.UTF_8)
                name to value
            }
            val code = items["code"]?.takeIf { it.isNotBlank() } ?: return null
            return Parsed(code.uppercase(), items["tenant"]?.takeIf { it.isNotBlank() })
        }
        // Typed by hand: keep the letters and digits, drop spaces and dashes.
        val code = trimmed.uppercase().filter { it.isLetterOrDigit() }
        return if (code.length == 6) Parsed(code, null) else null
    }
}

/** Times the server sends (Django's ISO 8601 with microseconds and an offset). */
object ServerTime {
    /** Milliseconds since 1970, or null for a missing or broken time. */
    fun parse(text: String?): Long? {
        if (text.isNullOrBlank()) return null
        return try {
            OffsetDateTime.parse(text).toInstant().toEpochMilli()
        } catch (e: DateTimeParseException) {
            null
        }
    }
}

/**
 * `GET engage/sessions/<id>/zoom`, for classes run on Zoom (ENGAGE_VIDEO_PROVIDER=zoom).
 * Learners open the Zoom app on the meeting; Forge Immersive keeps the lesson and answers.
 */
@Serializable
data class ZoomJoin(
    val meetingNumber: String,
    val passcode: String = "",
    val joinUrl: String = "",
    val userName: String = "",
    /** 1 for the host, 0 for attendees. */
    val role: Int = 0,
) {
    /**
     * The Zoom app's own link. On Android the app registers `zoomus://`; the meeting
     * number goes digits only ("123 4567 890" on an invite is the same meeting).
     */
    fun appUrl(): String {
        val number = meetingNumber.filter { it.isDigit() }
        val enc = { value: String -> URLEncoder.encode(value, Charsets.UTF_8) }
        return "zoomus://zoom.us/join?action=join&confno=$number&pwd=${enc(passcode)}&uname=${enc(userName)}"
    }
}

/**
 * `POST engage/classrooms/<id>/join`: what the class video connects with. While the
 * lobby holds someone, [waiting] is true and there is no token yet: ask again in a few
 * seconds. A 403 means the class is locked or the trainer turned them away.
 */
@Serializable
data class MediaJoin(
    val provider: String,
    val serverUrl: String? = null,
    val token: String? = null,
    val canScreenShare: Boolean = false,
    val sessionId: String? = null,
    val waiting: Boolean = false,
) {
    val ready: Boolean get() = provider == "livekit" && !waiting && !serverUrl.isNullOrEmpty() && !token.isNullOrEmpty()
}
