package com.soteriaforge.forgelearn

import java.net.URI
import java.net.URISyntaxException

/**
 * Turns the video links authors paste (a Vimeo or YouTube page) into the address of the
 * provider's own embeddable player, which is what a WebView can show inline.
 *
 * Accepts the same links as the web player (libs/player/src/lib/video-player.component.ts)
 * with two small extras: Vimeo keeps the private "h" hash an unlisted video needs, and
 * YouTube goes through the no-cookie domain so a safety video sets no tracking cookies.
 * Mirrors ForgeLearn/VideoLinks.swift.
 */
object VideoLink {
    private val SAFE_ID = Regex("^[A-Za-z0-9_-]+$")

    fun embedUrl(raw: String): String? {
        val uri = try {
            URI(raw.trim())
        } catch (e: URISyntaxException) {
            return null
        }
        val host = uri.host?.lowercase() ?: return null
        val parts = uri.path.orEmpty().split('/').filter { it.isNotEmpty() }

        if (host == "player.vimeo.com") return uri.toString()
        if (host == "vimeo.com" || host == "www.vimeo.com") {
            // vimeo.com/123456 or vimeo.com/123456/abcdef (unlisted: the hash is required).
            val id = parts.firstOrNull()?.takeIf { p -> p.all { it.isDigit() } } ?: return null
            val hash = parts.getOrNull(1)?.takeIf { SAFE_ID.matches(it) }
            return "https://player.vimeo.com/video/$id" + (hash?.let { "?h=$it" } ?: "")
        }

        val youtube = when (host) {
            "youtu.be" -> parts.firstOrNull()
            "youtube.com", "www.youtube.com", "m.youtube.com", "www.youtube-nocookie.com" -> when {
                parts.firstOrNull() == "watch" -> uri.rawQuery.orEmpty().split('&')
                    .firstOrNull { it.startsWith("v=") }?.removePrefix("v=")
                parts.firstOrNull() in setOf("embed", "shorts", "live") -> parts.getOrNull(1)
                else -> null
            }
            else -> null
        }
        val id = youtube?.takeIf { SAFE_ID.matches(it) } ?: return null
        // playsinline keeps it in the slide on phones instead of jumping to full screen.
        return "https://www.youtube-nocookie.com/embed/$id?playsinline=1&rel=0"
    }

    /** A direct link to a video file (plays in the native Media3 player, not a WebView). */
    fun isFile(raw: String): Boolean {
        val path = (try { URI(raw).path } catch (e: URISyntaxException) { null } ?: raw).lowercase()
        return listOf(".mp4", ".m4v", ".mov", ".webm").any { path.endsWith(it) }
    }
}
