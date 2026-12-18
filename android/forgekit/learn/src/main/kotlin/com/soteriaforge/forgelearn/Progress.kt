package com.soteriaforge.forgelearn

import com.soteriaforge.forgeapi.Endpoint
import kotlinx.serialization.Serializable
import java.io.File

// My progress: badges with their signed credentials, the crew leaderboard and completion
// certificates. The level/XP/streak card (ScoreCard, `GET me/progress`) is in Learn.kt
// because Home shows it too. Same screen as the web's progress.component.ts and the
// iPhone app's MyProgressView; models mirror ForgeLearn/Progress.swift.

/** `GET me/badges`: one badge in the learner's catalog, earned or not. */
@Serializable
data class Badge(
    val id: String,
    val key: String,
    val name: String,
    val description: String = "",
    /** The web's icon name (badge-recruit...). The app draws its own symbol instead. */
    val icon: String = "",
    /** "mission" (play badges) or "credential" (a course or skill someone signed off). */
    val kind: String = "mission",
    /** earned, credential, progress or locked. */
    val state: String = "locked",
    val progress: Progress? = null,
    val earnedAt: String? = null,
    /** Set once earned: the award the signed credential is made from. */
    val awardId: String? = null,
) {
    @Serializable
    data class Progress(val current: Int, val target: Int) {
        /** 0..1 for a progress bar; a target of 0 (bad data) shows as empty, not a crash. */
        val fraction: Float get() = if (target <= 0) 0f else (current.toFloat() / target).coerceIn(0f, 1f)
    }

    val isEarned: Boolean get() = awardId != null
    val isCredential: Boolean get() = kind == "credential"
}

/**
 * `GET me/badges/<id>/credential`: an earned badge as an Open Badges credential. The
 * server answers 503 while it has no signing key yet; the badge itself is still recorded.
 */
@Serializable
data class SignedCredential(
    /** The signed credential (a compact JWS): the file a badge wallet imports. */
    val jwt: String,
    /** The public page where anyone, an employer say, can check it. */
    val verifyUrl: String,
)

/**
 * `GET leaderboard/crews`: crews ranked by average XP. Only crews are ranked, never
 * individual learners (a learner's own score is private to them and their instructor).
 */
@Serializable
data class CrewBoard(
    val period: String = "",
    /** How the board is scored, in words, shown under it. */
    val scoring: String = "",
    val crews: List<Row> = emptyList(),
) {
    @Serializable
    data class Row(
        val rank: Int,
        val crewId: String,
        val name: String,
        /** Average XP per crew member for the period. */
        val score: Double = 0.0,
        val memberCount: Int = 0,
        val mine: Boolean = false,
    )
}

/** The leaderboard's tabs. [apiValue] is what `?period=` expects. */
enum class CrewBoardPeriod(val apiValue: String) {
    Daily("daily"),
    Weekly("weekly"),
    AllTime("allTime"),
}

suspend fun LearnApi.badges(): List<Badge> = client.send(Endpoint.get("me/badges"))

suspend fun LearnApi.credential(badgeId: String): SignedCredential =
    client.send(Endpoint.get("me/badges/$badgeId/credential"))

suspend fun LearnApi.crewBoard(period: CrewBoardPeriod): CrewBoard =
    client.send(Endpoint.get("leaderboard/crews?period=${period.apiValue}"))

/**
 * Saves the Certificate of Completion for a finished course (a PDF) into [target].
 * Learners can fetch their own; an unfinished course answers 404. Streamed to disk like
 * lesson videos, so a large certificate never sits in memory.
 */
suspend fun LearnApi.saveCertificate(enrollmentId: String, target: File) =
    client.download("reports/certificates/$enrollmentId", target)

/** Finished courses, newest first: the Certificates list on My progress. */
fun List<MyEnrollment>.finishedNewestFirst(): List<MyEnrollment> =
    filter { it.isDone }.sortedByDescending { it.completedAt }

/**
 * Badges the learner is closest to, for the "Almost there" list: not earned yet, with
 * progress counted, most nearly done first. The web shows four.
 */
fun List<Badge>.almostThere(limit: Int = 4): List<Badge> =
    filter { !it.isEarned && it.progress != null }
        .sortedByDescending { it.progress?.fraction ?: 0f }
        .take(limit)
