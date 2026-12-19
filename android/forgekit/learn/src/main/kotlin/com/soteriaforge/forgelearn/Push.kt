package com.soteriaforge.forgelearn

import com.soteriaforge.forgeapi.Endpoint
import com.soteriaforge.forgeapi.forgeJson
import kotlinx.serialization.Serializable
import java.net.URI
import java.net.URLDecoder

// Push notifications (backend/apps/notify). The app sends its Firebase token after
// sign-in and drops it on sign-out; the server tells the learner about new training,
// training coming due, a class starting, and announcements. Firebase is only the pipe:
// what to say and to whom is decided on our server. A tap opens the message's link.
// Mirrors ForgeLearn/Push.swift.

/** Where a notification (or any `forgeimmersive://` link) should take the app. */
sealed interface AppLink {
    /** `forgeimmersive://join?code=...&tenant=...`: the whole link, for the join screen. */
    data class Join(val url: String) : AppLink

    /** `forgeimmersive://training` or `...training?course=<id>`. */
    data class Training(val course: String?) : AppLink

    /** `forgeimmersive://messages` or `...messages?id=<announcement>`. */
    data class Messages(val id: String?) : AppLink

    companion object {
        const val SCHEME = "forgeimmersive"

        fun parse(link: String?): AppLink? {
            if (link.isNullOrBlank()) return null
            val uri = runCatching { URI(link.trim()) }.getOrNull() ?: return null
            if (!uri.scheme.equals(SCHEME, ignoreCase = true)) return null
            val query = uri.rawQuery.orEmpty().split('&').filter { it.isNotEmpty() }.associate { pair ->
                pair.substringBefore('=') to URLDecoder.decode(pair.substringAfter('=', ""), Charsets.UTF_8)
            }
            return when (uri.host?.lowercase()) {
                "join" -> Join(link.trim())
                "training" -> Training(query["course"]?.takeIf { it.isNotBlank() })
                "messages" -> Messages(query["id"]?.takeIf { it.isNotBlank() })
                else -> null
            }
        }
    }
}

@Serializable
private data class PushDeviceBody(val token: String, val bundleId: String, val platform: String = "android")

@Serializable
private data class PushTokenBody(val token: String)

/** Tell the server this phone (for the signed-in person) can get notifications. */
suspend fun LearnApi.registerPush(token: String, appId: String) =
    client.sendIgnoringBody(Endpoint.post("notify/devices", PushDeviceBody(token, appId)))

/** Stop notifications to this phone: called at sign-out, before the tokens go. */
suspend fun LearnApi.unregisterPush(token: String) =
    client.sendIgnoringBody(Endpoint("DELETE", "notify/devices", forgeJson.encodeToString(PushTokenBody.serializer(), PushTokenBody(token))))
