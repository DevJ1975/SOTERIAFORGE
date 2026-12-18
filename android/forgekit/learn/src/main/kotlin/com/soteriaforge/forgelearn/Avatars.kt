package com.soteriaforge.forgelearn

import com.soteriaforge.forgeapi.Endpoint
import kotlinx.serialization.Serializable

/**
 * One of the ready-made profile pictures. The list must stay in step with AVATAR_PRESETS
 * in libs/shared/src/lib/avatars.ts and PRESET_AVATARS in backend/apps/accounts/avatars.py.
 * The pictures ship inside the app (res/drawable-nodpi/avatar_<slug>.webp, made by
 * scripts/avatars/android-avatars.mjs), so the picker works offline.
 */
data class AvatarPreset(
    val slug: String,
    val label: String,
    /** "person" or "icon": the picker shows them as two groups. */
    val kind: String,
) {
    /** The drawable's name. Android resource names can't contain "-". */
    val drawableName: String get() = "avatar_" + slug.replace('-', '_')

    companion object {
        const val PREFIX = "preset:"

        val all = listOf(
            AvatarPreset("crew-lead", "Crew lead", "person"),
            AvatarPreset("welder", "Welder", "person"),
            AvatarPreset("lineman", "Lineman", "person"),
            AvatarPreset("forklift-operator", "Forklift operator", "person"),
            AvatarPreset("safety-lead", "Safety lead", "person"),
            AvatarPreset("mechanic", "Mechanic", "person"),
            AvatarPreset("electrician", "Electrician", "person"),
            AvatarPreset("hazmat-tech", "Hazmat tech", "person"),
            AvatarPreset("miner", "Miner", "person"),
            AvatarPreset("ironworker", "Ironworker", "person"),
            AvatarPreset("gear-works", "Gears", "icon"),
            AvatarPreset("hazard-sign", "Hazard sign", "icon"),
            AvatarPreset("forklift", "Forklift", "icon"),
            AvatarPreset("crane-hook", "Crane hook", "icon"),
            AvatarPreset("hard-hat", "Hard hat", "icon"),
            AvatarPreset("wrench-shield", "Wrench shield", "icon"),
            AvatarPreset("high-voltage", "High voltage", "icon"),
            AvatarPreset("fire-extinguisher", "Fire extinguisher", "icon"),
        )

        /**
         * The preset a member's `avatar` value names ("preset:welder"). Null for "",
         * "photo", or a slug this build doesn't know (a newer server may add some; the
         * app then falls back to initials rather than showing a broken picture).
         */
        fun from(value: String?): AvatarPreset? {
            if (value == null || !value.startsWith(PREFIX)) return null
            val slug = value.removePrefix(PREFIX)
            return all.firstOrNull { it.slug == slug }
        }
    }
}

/** `me/avatar`: what the member's picture is now. */
@Serializable
data class AvatarState(
    /** "", "preset:<slug>" or "photo". */
    val avatar: String = "",
    /** A short-lived link to the photo, when it is a photo. */
    val avatarUrl: String? = null,
)

/**
 * Up to two initials for the "no picture" circle: "Jay Lee" -> "JL", "jlee" -> "J".
 * "?" when there's no name at all.
 */
fun initialsOf(name: String?): String {
    val letters = name.orEmpty().trim().split(Regex("\\s+"))
        .filter { it.isNotEmpty() }
        .take(2)
        .joinToString("") { it.first().uppercase() }
    return letters.ifEmpty { "?" }
}

@Serializable private data class PresetBody(val preset: String)

suspend fun LearnApi.choosePreset(slug: String): AvatarState =
    client.send(Endpoint.post("me/avatar", PresetBody(slug)).copy(method = "PUT"))

/** Back to initials. */
suspend fun LearnApi.clearAvatar(): AvatarState = client.send(Endpoint.delete("me/avatar"))

/**
 * Upload a photo. Send a JPEG already cropped square and shrunk to about 512 px: the
 * server refuses anything over 512 KB. Sent as a one-file form, the same as the web.
 */
suspend fun LearnApi.uploadPhoto(jpeg: ByteArray): AvatarState =
    client.upload("me/avatar/photo", field = "file", fileName = "avatar.jpg", mediaType = "image/jpeg", bytes = jpeg)
