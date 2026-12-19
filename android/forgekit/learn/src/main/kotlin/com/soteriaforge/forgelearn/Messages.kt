package com.soteriaforge.forgelearn

import com.soteriaforge.forgeapi.Endpoint
import com.soteriaforge.forgeapi.forgeJson
import kotlinx.serialization.Serializable
import kotlinx.serialization.builtins.ListSerializer
import kotlinx.serialization.builtins.serializer

// Messages (backend/apps/notify/announcements.py): announcements from the learner's
// company admins, and from Soteria Forge to every company. They can also arrive as a
// push, but this list is the record: someone with notifications off, or who swiped one
// away, still finds it here. Mirrors ForgeLearn/Announcements.swift.

@Serializable
data class Announcement(
    val id: String,
    val title: String,
    val body: String,
    /** "" when the sender didn't add one; otherwise an https link for an "Open" button. */
    val link: String = "",
    /** Sent by Soteria Forge rather than the learner's own company. */
    val fromForge: Boolean = false,
    val audience: String = "everyone",
    val createdAt: String,
)

@Serializable
private data class AnnouncementList(val announcements: List<Announcement>)

/** The signed-in person's messages, newest first. */
suspend fun LearnApi.announcements(): List<Announcement> =
    client.send<AnnouncementList>(Endpoint.get("announcements")).announcements

/**
 * Which messages this person has opened, kept on the device per person (a shared tablet
 * has several). The server doesn't track reads: it would be one more thing for a company
 * to ask about, and the unread badge is the only place it matters.
 *
 * [storage] is a plain key-value pair so the app can back it with SharedPreferences and
 * tests with a map.
 */
class ReadMessages(member: String, private val storage: Storage) {
    interface Storage {
        fun get(key: String): String?
        fun set(key: String, value: String)
    }

    private val key = "forge.readMessages.$member"

    val ids: Set<String>
        get() = storage.get(key)
            ?.let { runCatching { forgeJson.decodeFromString(ListSerializer(String.serializer()), it) }.getOrNull() }
            ?.toSet()
            .orEmpty()

    fun unread(inbox: List<Announcement>): Int {
        val seen = ids
        return inbox.count { it.id !in seen }
    }

    /** Mark these read. Only ids still in the inbox are kept, so the list can't grow forever. */
    fun markRead(read: Collection<String>, inbox: List<Announcement>) {
        val live = inbox.map { it.id }.toSet()
        val kept = (ids + read).intersect(live).sorted()
        storage.set(key, forgeJson.encodeToString(ListSerializer(String.serializer()), kept))
    }
}
