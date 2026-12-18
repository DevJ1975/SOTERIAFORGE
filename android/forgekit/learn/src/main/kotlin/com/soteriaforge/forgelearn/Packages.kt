package com.soteriaforge.forgelearn

import com.soteriaforge.forgeapi.Endpoint
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import java.net.URI
import java.net.URLDecoder
import java.net.URLEncoder

// SCORM, cmi5 and Unity lessons (backend/apps/standards). The content runs in a WebView
// on its own origin, exactly as on the web:
// - SCORM: the app hosts the player page and saves each commit through the API.
// - cmi5 and Unity: the content reports to the LRS itself; the app only reads the result.
// Mirrors ForgeLearn/Packages.swift.

enum class PackageKind { Scorm, Cmi5, Unity;
    companion object {
        fun of(contentType: String): PackageKind? = when (contentType) {
            "scorm" -> Scorm
            "cmi5" -> Cmi5
            "unity" -> Unity
            else -> null
        }
    }
}

/** A SCORM launch (`POST standards/lessons/<id>/launch`). */
@Serializable
data class ScormLaunch(
    val id: String,
    val url: String,
    /** The content origin the player runs on. */
    val origin: String,
    val expiresAt: String = "",
    /** The origin the app hosts the player page under (the player only talks to it). */
    val nativeOrigin: String? = null,
)

@Serializable
data class ScormCommitResult(val sequence: Int, val completion: Completion? = null) {
    @Serializable
    data class Completion(val completed: Boolean? = null, val passed: Boolean? = null)
}

/** A cmi5 launch (`POST standards/lessons/<id>/cmi5/launch`). Unity lessons use it too. */
@Serializable
data class AuLaunch(
    val id: String,
    val auUrl: String,
    val endpoint: String,
    val fetch: String,
    val actor: String,
    val registration: String,
    val activityId: String,
    val expiresAt: String = "",
) {
    /**
     * The AU's URL with the cmi5 launch parameters, as the web launcher builds it. Any
     * copies of those parameters already on the URL are replaced, never doubled.
     */
    val launchUrl: String
        get() {
            val uri = URI(auUrl)
            val reserved = setOf("endpoint", "fetch", "actor", "registration", "activityId")
            val keep = uri.rawQuery.orEmpty().split('&').filter { it.isNotEmpty() }
                .filter { URLDecoder.decode(it.substringBefore('='), Charsets.UTF_8) !in reserved }
            fun enc(v: String) = URLEncoder.encode(v, Charsets.UTF_8).replace("+", "%20")
            val added = listOf(
                "endpoint" to endpoint, "fetch" to fetch, "actor" to actor,
                "registration" to registration, "activityId" to activityId,
            ).map { (k, v) -> "$k=${enc(v)}" }
            val base = auUrl.substringBefore('#').substringBefore('?')
            val fragment = uri.rawFragment?.let { "#$it" }.orEmpty()
            return "$base?${(keep + added).joinToString("&")}$fragment"
        }
}

/** What a cmi5 / Unity lesson has reported (`GET standards/cmi5/sessions/<id>`). */
@Serializable
data class AuSession(
    val id: String,
    val completed: Boolean = false,
    val success: Boolean? = null,
    val terminated: Boolean = false,
    val score: Int? = null,
)

suspend fun LearnApi.scormLaunch(lessonId: String): ScormLaunch =
    client.send(Endpoint.post("standards/lessons/$lessonId/launch", emptyMap<String, String>()))

/** Save one SCORM commit. [cmi] is the runtime's `cmi` object as the player sent it. */
suspend fun LearnApi.scormCommit(launchId: String, sequence: Int, cmi: JsonObject): ScormCommitResult =
    client.send(
        Endpoint.post(
            "standards/launches/$launchId/commit",
            buildJsonObject {
                put("sequence", sequence)
                put("cmi", cmi)
            },
        ),
    )

/** `challenge = "daily"` (from the Arcade) launches today's shared daily-challenge run. */
suspend fun LearnApi.cmi5Launch(lessonId: String, challenge: String? = null): AuLaunch =
    client.send(Endpoint.post("standards/lessons/$lessonId/cmi5/launch", challenge?.let { mapOf("challenge" to it) } ?: emptyMap()))

suspend fun LearnApi.cmi5Session(sessionId: String): AuSession = client.send(Endpoint.get("standards/cmi5/sessions/$sessionId"))
