package com.soteriaforge.forgelearn

import com.soteriaforge.forgeapi.ApiException
import com.soteriaforge.forgeapi.Endpoint
import com.soteriaforge.forgeapi.forgeJson
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.intOrNull
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import java.util.UUID

// The lesson endpoints behind the web learner's lesson page
// (apps/learner/src/app/pages/lesson/lesson.component.ts), so the app plays every lesson
// type itself instead of sending people to the website. Shapes follow the zod schemas in
// libs/shared/src/lib/schemas/learning.ts (kept in step with backend/openapi.json by a
// contract test). Fields the app doesn't use are left out; optional ones have defaults so
// an older server never breaks decoding. Mirrors ForgeLearn/Lessons.swift.

/** `GET courses/<id>`: the course outline with what this learner has done. */
@Serializable
data class CourseOutline(
    val id: String,
    val title: String,
    val summary: String? = null,
    val availableOffline: Boolean? = null,
    /** draft or published. Only a published course can be started. */
    val status: String? = null,
    val enrollment: Enrollment? = null,
    val modules: List<Module> = emptyList(),
    /** The content version ("1.2.0"); "" for a course built in the admin app. */
    val version: String = "",
    /** What changed in each version, newest first (see CourseVersions). */
    val changelog: List<CourseRelease> = emptyList(),
) {
    @Serializable
    data class LessonSummary(
        val id: String,
        val title: String,
        val contentType: String,
        val estimatedMinutes: Int? = null,
        val hasQuiz: Boolean? = null,
        val completed: Boolean? = null,
        val alternativeFor: String? = null,
    ) {
        /** Slide lessons: the lessons that can be saved whole for offline use. */
        val playsInApp: Boolean get() = contentType == "slides"

        /** Everything the app plays itself. Only a plain web link opens in the browser. */
        val opensInApp: Boolean get() = contentType in IN_APP
    }

    @Serializable
    data class Module(val id: String, val title: String, val lessons: List<LessonSummary> = emptyList())

    @Serializable
    data class Enrollment(
        val progressPct: Double? = null,
        /** The version this learner finished on; "" while unfinished. */
        val completedVersion: String = "",
    )

    val lessons: List<LessonSummary> get() = modules.flatMap { it.lessons }

    /** The lesson after [lessonId] in course order, skipping accessible stand-ins. */
    fun lessonAfter(lessonId: String): LessonSummary? {
        val main = lessons.filter { it.alternativeFor == null }
        val index = main.indexOfFirst { it.id == lessonId }
        return if (index >= 0) main.getOrNull(index + 1) else null
    }

    companion object {
        // Lesson types this app plays itself. Anything else opens on the web.
        internal val IN_APP = setOf("slides", "video", "game", "scorm", "cmi5", "unity", "quiz")
    }
}

/** `GET lessons/<id>`: one lesson, with its quiz (learner copy: no answer key). */
@Serializable
data class LessonDetail(
    val id: String,
    val courseId: String,
    val moduleId: String? = null,
    val moduleTitle: String? = null,
    val title: String,
    /** slides, video, scorm, cmi5, unity, game, link, document... */
    val contentType: String,
    val assetRef: String = "",
    val externalUrl: String = "",
    val estimatedMinutes: Int? = null,
    val xpReward: Int? = null,
    val keyPoints: List<KeyPoint> = emptyList(),
    val transcript: String? = null,
    /** Accessible stand-ins (a simulator's text version): finishing one counts. */
    val alternatives: List<Alternative> = emptyList(),
    val quiz: LessonQuiz? = null,
    val progress: Progress? = null,
) {
    @Serializable
    data class KeyPoint(val title: String, val body: String? = null)

    @Serializable
    data class Alternative(val id: String, val title: String)

    @Serializable
    data class Progress(val completedAt: String? = null, val score: Int? = null)

    val completed: Boolean get() = progress?.completedAt != null

    /** `asset:<uuid>` -> the uuid, for lessons whose file is stored on Forge. */
    val assetId: String? get() = AssetRef.id(assetRef)

    /**
     * A `game` lesson plays the card game its asset ref names; anything else in that
     * field (an old external link) falls back to opening the link.
     */
    val gameId: String?
        get() = assetRef.trim().takeIf { contentType == "game" && isUuid(it) }
}

/**
 * A lesson's questions. `check`: one at a time, graded as you go. `graded`: answer them
 * all, then submit once (attempts may be limited).
 */
@Serializable
data class LessonQuiz(
    val id: String,
    val title: String,
    val mode: String,
    val passThreshold: Int = 80,
    val maxAttempts: Int? = null,
    val questions: List<Question> = emptyList(),
    /** Check mode: what this learner already answered, by question id. */
    val answered: Map<String, Answered>? = null,
) {
    @Serializable
    data class Answered(val firstCorrect: Boolean, val solved: Boolean)

    val isCheck: Boolean get() = mode == "check"
}

@Serializable
data class Question(
    val id: String,
    /** mcq, multi_select, true_false, ordering, matching, fill_in. */
    val type: String,
    val prompt: String,
    val points: Int = 1,
    val options: List<Option> = emptyList(),
    val matching: Matching? = null,
    /** A photo of what the question is about. */
    val image: Picture? = null,
    /** A recorded Coach Ray clip reading the question aloud; else the phone's voice. */
    val audio: String? = null,
) {
    /**
     * A picture on a question, answer or matching item: an `asset:` ref (shown through the
     * asset store, so a saved course shows it offline) or an https link, and what it shows.
     * Many Forge learners read little, so pictures carry the question.
     */
    @Serializable
    data class Picture(val src: String, val alt: String = "")

    @Serializable
    data class Option(val id: String, val text: String = "", val image: Picture? = null) {
        /** What the option is called: its words, or its picture's description. */
        val name: String get() = text.ifEmpty { image?.alt.orEmpty() }
    }

    @Serializable
    data class Matching(
        val left: List<String> = emptyList(),
        val right: List<String> = emptyList(),
        /** Pictures by item text: a pictured left item becomes a photo to drop a word on. */
        val images: Map<String, Picture>? = null,
    )

    /**
     * What Listen says when there's no clip: the question, then each answer with its
     * letter ("A: ... B: ..."), pictures by their description. Same as the web
     * (knowledge-check.component.ts `speech`) and the iPhone app.
     */
    val speech: String
        get() {
            val parts = mutableListOf(prompt)
            when (type) {
                "matching" -> {
                    val left = matching?.left.orEmpty()
                    val images = matching?.images.orEmpty()
                    if (left.isNotEmpty()) parts += left.joinToString(". ") { images[it]?.alt ?: it }
                    matching?.right?.takeIf { it.isNotEmpty() }?.let { parts += it.joinToString(". ") }
                }
                "ordering" -> parts += options.mapIndexed { i, o -> "${i + 1}: ${o.name}" }.joinToString(". ")
                "fill_in" -> Unit
                else -> parts += options.mapIndexed { i, o -> "${'A' + i}: ${o.name}" }.joinToString(". ")
            }
            return parts.filter { it.isNotBlank() }.joinToString(". ")
        }
}

/**
 * One answer, as the API takes it: option ids for choices, `"left:right"` pairs for
 * matching, `text` for fill-in, `order` for ordering.
 */
@Serializable
data class QuestionAnswer(
    val questionId: String,
    val selectedOptionIds: List<String>? = null,
    val text: String? = null,
    val order: List<String>? = null,
) {
    /** Enough to send: something picked, typed or ordered. */
    val isComplete: Boolean
        get() = !selectedOptionIds.isNullOrEmpty() || !text.isNullOrBlank() || !order.isNullOrEmpty()
}

/** What a first completion earned (the award overlay): XP, level, streak, badges. */
@Serializable
data class Award(
    val awarded: Int = 0,
    val totalXp: Int = 0,
    val level: Int = 1,
    val leveledUp: Boolean = false,
    val streakDays: Int = 0,
    val streakExtended: Boolean = false,
    val badges: List<Badge> = emptyList(),
) {
    @Serializable
    data class Badge(val id: String, val name: String, val icon: String = "")
}

/** `POST lessons/<id>/complete`, and the completion part of the other answers. */
@Serializable
data class LessonCompletion(
    /** Course progress after this lesson, 0-100. */
    val progressPct: Int = 0,
    /** The whole course is finished (not just this lesson). */
    val completed: Boolean = false,
    val firstCompletion: Boolean = false,
    /** Only on a first completion; a replay never pays twice. */
    val award: Award? = null,
)

/** `POST lessons/<id>/check`: one check-mode answer graded. */
@Serializable
data class CheckResult(
    val questionId: String,
    val correct: Boolean,
    val firstTry: Boolean = false,
    val solved: Boolean = false,
    val feedback: String? = null,
    val completion: LessonCompletion? = null,
)

/** `POST lessons/<id>/attempts`: a graded quiz scored. */
@Serializable
data class AttemptResult(
    val earnedPoints: Int = 0,
    val totalPoints: Int = 0,
    val scorePct: Int = 0,
    val passed: Boolean = false,
    val perQuestion: List<PerQuestion> = emptyList(),
    val attemptsUsed: Int = 0,
    val attemptsRemaining: Int? = null,
    val completion: LessonCompletion? = null,
) {
    @Serializable
    data class PerQuestion(val questionId: String, val correct: Boolean, val awardedPoints: Int = 0)
}

/** `GET games/<id>`: a card game and its no-code config (libs/games card-game.model.ts). */
@Serializable
data class GameDetail(val id: String, val title: String, val config: JsonObject)

/** `GET assets/<id>/url`: a short-lived signed link to a stored file. */
@Serializable
data class AssetLink(val url: String, val expiresIn: Int = 0)

/**
 * `GET builder/lessons/<id>/published`: the learner copy of a slide lesson, kept as JSON
 * text for the Rust core (forgekit:core normalizes format 1 decks to format 2).
 */
@Serializable
data class PublishedLesson(
    val lessonId: String,
    val version: Int,
    val lessonJson: String,
    /** Recorded narration by slide id (`asset:<uuid>` audio). */
    val narration: Map<String, String> = emptyMap(),
    /** An uploaded video clip by slide id, shown instead of its picture. */
    val clips: Map<String, String> = emptyMap(),
) {
    companion object {
        fun parse(text: String): PublishedLesson {
            val obj = try {
                forgeJson.parseToJsonElement(text).jsonObject
            } catch (e: IllegalArgumentException) {
                throw ApiException(0, "The lesson didn't download correctly.")
            }
            val deck = obj["deck"] as? JsonObject
            val version = obj["version"]?.jsonPrimitive?.intOrNull
            if (deck == null || version == null) throw ApiException(0, "The lesson didn't download correctly.")
            fun map(key: String) = (obj[key] as? JsonObject)?.mapNotNull { (k, v) ->
                v.jsonPrimitive.contentOrNull?.let { k to it }
            }?.toMap().orEmpty()
            return PublishedLesson(
                lessonId = obj["lessonId"]?.jsonPrimitive?.contentOrNull.orEmpty(),
                version = version,
                lessonJson = deck.toString(),
                narration = map("narration"),
                clips = map("clips"),
            )
        }
    }
}

/** `asset:<uuid>` references, as lessons and decks store them. */
object AssetRef {
    fun id(ref: String): String? = ref.removePrefix("asset:").takeIf { ref.startsWith("asset:") && isUuid(it) }
}

internal fun isUuid(text: String): Boolean = try {
    UUID.fromString(text).toString().equals(text, ignoreCase = true)
} catch (e: IllegalArgumentException) {
    false
}

// ---- the endpoints

@Serializable private class Empty
@Serializable private data class SecondsBody(val seconds: Int)
@Serializable private data class ResponsesBody(val responses: List<QuestionAnswer>)

suspend fun LearnApi.course(id: String): CourseOutline = client.send(Endpoint.get("courses/$id"))

suspend fun LearnApi.lesson(id: String): LessonDetail = client.send(Endpoint.get("lessons/$id"))

suspend fun LearnApi.published(lessonId: String): PublishedLesson =
    PublishedLesson.parse(client.sendRaw(Endpoint.get("builder/lessons/$lessonId/published")))

suspend fun LearnApi.completeLesson(id: String): LessonCompletion =
    client.send(Endpoint.post("lessons/$id/complete", Empty()))

/** Seconds the lesson was open and on screen since the last report (seat time). */
suspend fun LearnApi.seatTime(id: String, seconds: Int) =
    client.sendIgnoringBody(Endpoint.post("lessons/$id/time", SecondsBody(seconds)))

suspend fun LearnApi.check(lessonId: String, answer: QuestionAnswer): CheckResult =
    client.send(Endpoint.post("lessons/$lessonId/check", answer))

/**
 * [key] makes a resend after a dropped connection safe: the server answers with the first
 * result instead of spending another attempt.
 */
suspend fun LearnApi.submitQuiz(lessonId: String, answers: List<QuestionAnswer>, key: String): AttemptResult {
    val endpoint = Endpoint.post("lessons/$lessonId/attempts", ResponsesBody(answers))
    return client.send(endpoint.copy(headers = endpoint.headers + ("Idempotency-Key" to key)))
}

suspend fun LearnApi.game(id: String): GameDetail = client.send(Endpoint.get("games/$id"))

suspend fun LearnApi.assetLink(assetId: String): AssetLink = client.send(Endpoint.get("assets/$assetId/url"))
