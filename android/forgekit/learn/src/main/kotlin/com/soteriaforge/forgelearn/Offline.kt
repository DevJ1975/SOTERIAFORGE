package com.soteriaforge.forgelearn

import com.soteriaforge.forgeapi.ApiException
import com.soteriaforge.forgeapi.forgeJson
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import kotlinx.serialization.KSerializer
import kotlinx.serialization.Serializable
import kotlinx.serialization.builtins.ListSerializer
import java.io.File
import java.util.UUID

/**
 * Lessons saved on the device for offline use, and the completions waiting to reach the
 * server. One folder per organization in the app's private storage (never backed up:
 * see the app's backup rules). Mirrors ForgeLearn/Offline.swift.
 *
 * Course content (outlines, lesson pages, slide decks) is shared by everyone in the
 * organization, so it sits at the top of the folder. What belongs to one person (their
 * outbox and their course list) is kept per member: on a shared tablet one person's unsent
 * progress must never be sent under the next person's sign-in, nor thrown away because the
 * tablet changed hands while offline. Each member's outbox waits for that member.
 *
 * Only the learner copy is saved (no answer keys), so anything graded is graded by the
 * server when it's sent. A course can be saved only when its author allows it.
 */
class OfflineLibrary(root: File, tenant: String, member: String?) {
    private val folder = File(root, safeName(tenant) ?: "default")
    private val member = member?.let(::safeName)
    private val lock = Mutex()

    /** Something to send when the device is back online. */
    @Serializable
    data class Pending(val id: String, val kind: String, val lessonId: String, val createdAt: Long)

    data class FlushReport(val sent: Int = 0, val dropped: Int = 0, val remaining: Int = 0)

    private val outboxFile get() = member?.let { "outbox-$it.json" }
    private val enrollmentsFile get() = member?.let { "enrollments-$it.json" }

    // ---- courses and lessons

    suspend fun save(course: CourseOutline) = write("course-${safe(course.id)}.json", CourseOutline.serializer(), course)
    suspend fun course(id: String) = read("course-${safe(id)}.json", CourseOutline.serializer())

    suspend fun save(lesson: PublishedLesson) = write("lesson-${safe(lesson.lessonId)}.json", PublishedLesson.serializer(), lesson)
    suspend fun lesson(id: String) = read("lesson-${safe(id)}.json", PublishedLesson.serializer())

    /** The lesson page (title, key points, quiz) as last downloaded. */
    suspend fun save(detail: LessonDetail) = write("detail-${safe(detail.id)}.json", LessonDetail.serializer(), detail)
    suspend fun detail(id: String) = read("detail-${safe(id)}.json", LessonDetail.serializer())

    suspend fun save(enrollments: List<MyEnrollment>) {
        val name = enrollmentsFile ?: return
        write(name, ListSerializer(MyEnrollment.serializer()), enrollments)
    }

    suspend fun enrollments(): List<MyEnrollment>? =
        enrollmentsFile?.let { read(it, ListSerializer(MyEnrollment.serializer())) }

    /** Ids of lessons saved whole on this device. */
    suspend fun savedLessonIds(): Set<String> = withContext(Dispatchers.IO) {
        folder.list().orEmpty().mapNotNull { name ->
            when {
                name.startsWith("lesson-") -> name.removePrefix("lesson-").removeSuffix(".json")
                name.startsWith("detail-") -> name.removePrefix("detail-").removeSuffix(".json")
                else -> null
            }
        }.toSet()
    }

    /**
     * Download every lesson of a course that the app can play offline (the author must
     * allow it): slide decks with their pictures, narration and clips, and video lessons
     * whose file is stored on Forge. A Vimeo or YouTube link can't be kept, so those stay
     * online-only, as the server's offline report says. Returns how many were saved.
     */
    suspend fun download(course: CourseOutline, api: LearnApi, assets: AssetStore): Int {
        if (course.availableOffline != true) throw ApiException(0, "This course isn't available offline.")
        save(course)
        var saved = 0
        for (summary in course.lessons) {
            when (summary.contentType) {
                "slides" -> {
                    val published = api.published(summary.id)
                    save(published)
                    save(api.lesson(summary.id))
                    published.assetRefs().forEach { assets.save(it) }
                    saved++
                }
                "video" -> {
                    val detail = api.lesson(summary.id)
                    if (detail.assetId == null || detail.externalUrl.lowercase().startsWith("http")) continue
                    assets.save(detail.assetRef)
                    save(detail)
                    saved++
                }
            }
        }
        return saved
    }

    // ---- the outbox

    suspend fun pending(): List<Pending> = outboxFile?.let { read(it, ListSerializer(Pending.serializer())) }.orEmpty()

    /** Finished offline: sent with the next flush. Once per lesson. */
    suspend fun enqueueCompletion(lessonId: String) {
        val name = outboxFile ?: throw ApiException(0, "Sign in to save your progress.")
        val items = pending()
        if (items.any { it.kind == KIND_COMPLETE && it.lessonId == lessonId }) return
        write(name, ListSerializer(Pending.serializer()), items + Pending(UUID.randomUUID().toString(), KIND_COMPLETE, lessonId, System.currentTimeMillis()))
    }

    /**
     * Send what is waiting, oldest first. Stops at the first network failure (still
     * offline) and keeps the rest; drops an item the server refuses for good (a 4xx other
     * than 401/429), since it would never succeed. Completions are safe to resend.
     */
    suspend fun flush(api: LearnApi): FlushReport {
        val name = outboxFile ?: return FlushReport()
        val items = pending().toMutableList()
        var sent = 0
        var dropped = 0
        while (items.isNotEmpty()) {
            val item = items.first()
            try {
                if (item.kind == KIND_COMPLETE) api.completeLesson(item.lessonId)
                sent++
            } catch (e: ApiException) {
                if (e.status in 400..499 && e.status != 401 && e.status != 429) dropped++ else break
            }
            items.removeAt(0)
            write(name, ListSerializer(Pending.serializer()), items)
        }
        return FlushReport(sent, dropped, items.size)
    }

    /**
     * Sign-out on a shared tablet: forget what this person was enrolled in so the next
     * person doesn't see it. Their outbox stays if anything is still in it (usually the
     * tablet is offline); it's sent the next time they sign in, under their own session.
     */
    suspend fun forgetMember() {
        enrollmentsFile?.let { delete(it) }
        if (pending().isEmpty()) outboxFile?.let { delete(it) }
    }

    // ---- files

    private suspend fun <T> write(name: String, serializer: KSerializer<T>, value: T) = lock.withLock {
        withContext(Dispatchers.IO) {
            folder.mkdirs()
            val temp = File(folder, "$name.tmp")
            temp.writeText(forgeJson.encodeToString(serializer, value))
            val target = File(folder, name)
            if (!temp.renameTo(target)) {
                target.delete()
                temp.renameTo(target)
            }
        }
    }

    private suspend fun <T> read(name: String, serializer: KSerializer<T>): T? = lock.withLock {
        withContext(Dispatchers.IO) {
            val file = File(folder, name)
            if (!file.exists()) null else runCatching { forgeJson.decodeFromString(serializer, file.readText()) }.getOrNull()
        }
    }

    private suspend fun delete(name: String) = lock.withLock { withContext(Dispatchers.IO) { File(folder, name).delete() } }

    private fun safe(id: String) = safeName(id) ?: "x"

    companion object {
        private const val KIND_COMPLETE = "complete"

        /** Ids come from the server but end up in file names: keep only safe characters. */
        fun safeName(raw: String): String? = raw.filter { it.isLetterOrDigit() || it == '-' || it == '_' }.ifEmpty { null }
    }
}

/**
 * Where the app gets a lesson's stored files (`asset:<uuid>`: pictures, narration, clips,
 * uploaded videos). A file saved on the device always wins, so a saved course plays with
 * no signal. Otherwise the API hands out a short-lived signed link, reused until a minute
 * before it expires (a deck with 20 pictures would otherwise ask for 20 links on every
 * revisit). Course content, not personal data, so on a shared tablet it stays for the
 * next learner of the same organization. Mirrors ForgeLearn/Assets.swift.
 */
class AssetStore(root: File, tenant: String, private val api: LearnApi, private val clock: () -> Long = System::currentTimeMillis) {
    private val folder = File(File(root, OfflineLibrary.safeName(tenant) ?: "default"), "assets")
    private val links = mutableMapOf<String, Pair<String, Long>>()
    private val lock = Mutex()

    /** A URL to show or play [ref]: `file://` when saved, else a signed link. */
    suspend fun url(ref: String): String? {
        val id = AssetRef.id(ref) ?: return null
        val local = file(id)
        if (local.exists()) return local.toURI().toString()
        lock.withLock { links[id]?.takeIf { it.second > clock() }?.let { return it.first } }
        val link = api.assetLink(id)
        lock.withLock { links[id] = link.url to clock() + maxOf(link.expiresIn - 60, 0) * 1000L }
        return link.url
    }

    fun isSaved(ref: String): Boolean = AssetRef.id(ref)?.let { file(it).exists() } == true

    /** Download and keep [ref] (nothing to do when it's already here). */
    suspend fun save(ref: String) {
        val id = AssetRef.id(ref) ?: return
        if (file(id).exists()) return
        api.client.download("assets/$id/file", file(id))
    }

    /** Bytes kept on this device, for the Account screen. */
    fun savedBytes(): Long = folder.listFiles().orEmpty().sumOf { it.length() }

    fun removeAll() {
        folder.deleteRecursively()
        links.clear()
    }

    // The id is a validated UUID (AssetRef.id), so it's safe as a file name.
    private fun file(id: String) = File(folder, id)
}
