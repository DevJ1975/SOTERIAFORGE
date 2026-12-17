package com.soteriaforge.forgelearn

import com.soteriaforge.forgeapi.ApiClient
import com.soteriaforge.forgeapi.AppVersionInfo
import com.soteriaforge.forgeapi.Endpoint
import kotlinx.serialization.Serializable

// The learner's own data for Home. Shapes follow backend/apps/learning and
// backend/apps/gamification (backend/openapi.json); mirrors ForgeLearn/LearnModels.swift.

/** `GET enrollments/me`: one course the learner is in. */
@Serializable
data class MyEnrollment(
    val id: String,
    val courseId: String,
    val progressPct: Int = 0,
    val dueAt: String? = null,
    val completedAt: String? = null,
    /** True when the company assigned it (rather than a course the learner opened). */
    val assigned: Boolean? = null,
    val lastActivityAt: String? = null,
    val createdAt: String? = null,
    val course: CourseRef,
    val nextLesson: NextLesson? = null,
) {
    @Serializable
    data class CourseRef(val id: String, val title: String)

    @Serializable
    data class NextLesson(
        val id: String,
        val title: String,
        val moduleTitle: String? = null,
        val estimatedMinutes: Int? = null,
    )

    val isDone: Boolean get() = completedAt != null
}

/** `GET me/progress`: XP, level, streak and crew for the score card. */
@Serializable
data class ScoreCard(
    val totalXp: Int = 0,
    val todayXp: Int = 0,
    val level: Int = 1,
    val xpIntoLevel: Int = 0,
    /** XP the whole current level costs, so `xpIntoLevel / xpToNext` fills the bar. */
    val xpToNext: Int = 0,
    val streakDays: Int = 0,
    /** The last 14 days, oldest first; the last one is today. */
    val strip: List<Boolean> = emptyList(),
    val crew: Crew? = null,
) {
    @Serializable
    data class Crew(
        val id: String,
        val name: String,
        val isLead: Boolean = false,
        val rank: Int? = null,
        val score: Double = 0.0,
    )

    val levelFraction: Float
        get() = if (xpToNext <= 0) 0f else (xpIntoLevel.toFloat() / xpToNext).coerceIn(0f, 1f)
}

/** The learner endpoints, one call each. */
class LearnApi(val client: ApiClient) {
    suspend fun enrollments(): List<MyEnrollment> = client.send(Endpoint.get("enrollments/me"))

    suspend fun scoreCard(): ScoreCard = client.send(Endpoint.get("me/progress"))

    /** Asked before sign-in too: a build that's too old may not be able to sign in. */
    suspend fun appVersion(): AppVersionInfo = client.send(Endpoint.get("app/android", authenticated = false))
}

/**
 * Home's "pick up where you left off": the unfinished course with a next lesson that was
 * touched most recently (enrolment date if never touched). Same rule as the web Home
 * (pickContinueEnrollment in apps/learner/src/app/pages/home/home.models.ts) and the
 * iPhone app. ISO 8601 UTC strings sort like the times they name, so text compare works.
 */
fun List<MyEnrollment>.continueCourse(): MyEnrollment? =
    filter { !it.isDone && it.nextLesson != null }.maxByOrNull { it.lastActivityAt ?: it.createdAt ?: "" }

/** Unfinished courses with a due date, soonest first (ISO dates sort as text). */
fun List<MyEnrollment>.dueSoon(limit: Int = 5): List<MyEnrollment> =
    filter { !it.isDone && it.dueAt != null }.sortedBy { it.dueAt }.take(limit)

sealed interface AppUpdateStatus {
    /** Nothing to say. */
    data object Current : AppUpdateStatus

    /** A newer version is on Google Play; Home shows one card offering it. */
    data class Available(val version: String) : AppUpdateStatus

    /** This build is too old for the server: the app asks to update before going on. */
    data object Required : AppUpdateStatus
}

fun AppVersionInfo.status(installed: String): AppUpdateStatus {
    minimumVersion?.let { if (AppVersion.compare(installed, it) < 0) return AppUpdateStatus.Required }
    latestVersion?.let { if (AppVersion.compare(installed, it) < 0) return AppUpdateStatus.Available(it) }
    return AppUpdateStatus.Current
}

/** Dotted version numbers ("1.4.10"), compared number by number so 1.10 is newer than 1.9. */
object AppVersion {
    fun compare(a: String, b: String): Int {
        val left = parts(a)
        val right = parts(b)
        for (i in 0 until maxOf(left.size, right.size)) {
            val diff = left.getOrElse(i) { 0 }.compareTo(right.getOrElse(i) { 0 })
            if (diff != 0) return diff
        }
        return 0
    }

    // "1.2.0-beta" counts as 1.2.0: anything after the numbers is ignored.
    private fun parts(version: String): List<Int> =
        version.trim().split('.').map { part -> part.takeWhile(Char::isDigit).toIntOrNull() ?: 0 }
}
