package com.soteriaforge.forgelearn

import com.soteriaforge.forgeapi.forgeJson
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.booleanOrNull
import kotlinx.serialization.json.intOrNull
import kotlinx.serialization.json.JsonPrimitive
import java.util.UUID
import kotlin.math.pow

// Slide decks (lesson format 1): how almost every Forge course is written today
// (Forklift, Forge Manufacturing, HazCom). The format lives in rust/forge-deck/src/deck.rs;
// the web player is apps/learner/src/app/pages/lesson/slides-lesson.component.ts and the
// iPad's twin is ForgeLearn/Slides.swift.
//
// We read the JSON by hand rather than with generated serializers on purpose: decoding
// has to be forgiving. A block type this build doesn't know (a newer server) becomes
// Unknown and is skipped, so an old app never refuses a lesson it could mostly show.

data class SlideDeck(val format: Int, val slides: List<Slide>) {
    /** What learners page through: hidden slides are the author's drafts. */
    val visibleSlides: List<Slide> get() = slides.filter { !it.hidden }

    companion object {
        /** Parse the deck JSON a published lesson carries. Null for format 2 (Immersive) lessons. */
        fun parse(json: String): SlideDeck? {
            val obj = try {
                forgeJson.parseToJsonElement(json) as? JsonObject
            } catch (e: IllegalArgumentException) {
                null
            } ?: return null
            if (obj.int("format") != 1) return null
            val slides = (obj["slides"] as? JsonArray).orEmpty().mapNotNull { (it as? JsonObject)?.let(Slide::from) }
            return SlideDeck(1, slides)
        }
    }
}

data class Slide(
    val id: String,
    val title: String,
    /** title, text, split, picture... A hint only: the app arranges by the blocks. */
    val layout: String? = null,
    val blocks: List<SlideBlock> = emptyList(),
    val narration: Narration? = null,
    val hidden: Boolean = false,
    val background: Background? = null,
) {
    data class Narration(val script: String, val voice: String? = null)

    sealed interface Background {
        data class Color(val hex: String) : Background
        data class Picture(val assetRef: String, val dim: Boolean) : Background
    }

    /**
     * White text on this slide's background (true) or near-black (false), by whichever
     * has more contrast. Same rule as the web's `textColorOn` in libs/lms-core deck-edit.ts.
     * Null when the slide has no background of its own (the theme decides).
     */
    val prefersLightText: Boolean?
        get() = when (val bg = background) {
            is Background.Picture -> if (bg.dim) true else null
            is Background.Color -> prefersLightText(bg.hex)
            null -> null
        }

    /**
     * The block an uploaded clip stands in for: the first video, else the first picture.
     * Null means the clip plays under the blocks. Same rule as the web slide view.
     */
    val clipBlockId: String?
        get() = (blocks.firstOrNull { it is SlideBlock.Video } ?: blocks.firstOrNull { it is SlideBlock.Picture })?.id

    companion object {
        internal fun from(obj: JsonObject): Slide = Slide(
            id = obj.string("id") ?: UUID.randomUUID().toString(),
            title = obj.string("title").orEmpty(),
            layout = obj.string("layout"),
            blocks = (obj["blocks"] as? JsonArray).orEmpty().mapNotNull { (it as? JsonObject)?.let(SlideBlock::from) },
            narration = (obj["narration"] as? JsonObject)?.let { n ->
                n.string("script")?.let { Narration(it, n.string("voice")) }
            },
            hidden = obj.bool("hidden") ?: false,
            background = (obj["background"] as? JsonObject)?.let { bg ->
                if (bg.string("kind") == "picture") {
                    Background.Picture(bg.string("assetRef").orEmpty(), bg.bool("dim") ?: true)
                } else {
                    Background.Color(bg.string("color") ?: "#1E1E1E")
                }
            },
        )

        fun prefersLightText(hex: String): Boolean {
            val text = hex.removePrefix("#")
            val value = text.takeIf { it.length == 6 }?.toIntOrNull(16) ?: return false
            fun linear(shift: Int): Double {
                val c = ((value shr shift) and 0xFF) / 255.0
                return if (c <= 0.03928) c / 12.92 else ((c + 0.055) / 1.055).pow(2.4)
            }
            val luminance = 0.2126 * linear(16) + 0.7152 * linear(8) + 0.0722 * linear(0)
            // Contrast against white vs. near-black (#111827); pick the larger.
            return 1.05 / (luminance + 0.05) > (luminance + 0.05) / 0.0627
        }
    }
}

@Serializable
data class SlideChoice(val id: String, val text: String)

sealed interface SlideBlock {
    val id: String

    /** Blocks the learner has to do something with before Next. */
    val isInteractive: Boolean get() = this is Check || this is Game || this is Acknowledge || this is Question

    data class Text(override val id: String, val text: String) : SlideBlock
    data class Bullets(override val id: String, val items: List<String>) : SlideBlock
    data class Picture(override val id: String, val assetRef: String, val alt: String) : SlideBlock
    /** A Vimeo or YouTube link. [mustFinish]: the lesson needs it watched to the end. */
    data class Video(override val id: String, val url: String, val mustFinish: Boolean) : SlideBlock
    data class Callout(override val id: String, val tone: String, val text: String) : SlideBlock
    /** A question from the lesson's quiz, by id (answered like a check-mode quiz). */
    data class Check(override val id: String, val questionId: String) : SlideBlock
    data class Game(override val id: String, val gameId: String) : SlideBlock
    /** "I understand": must be pressed before moving on. */
    data class Acknowledge(override val id: String, val text: String) : SlideBlock
    /** A question written on the slide. Graded by the server; never carries its key. */
    data class Question(
        override val id: String,
        val prompt: String,
        val choices: List<SlideChoice>,
        val multiple: Boolean,
        val xp: Int,
    ) : SlideBlock
    data class Unknown(override val id: String) : SlideBlock

    companion object {
        internal fun from(obj: JsonObject): SlideBlock {
            val id = obj.string("id") ?: UUID.randomUUID().toString()
            fun s(key: String) = obj.string(key).orEmpty()
            return when (obj.string("type")) {
                "text" -> Text(id, s("text"))
                "bullets" -> Bullets(id, (obj["items"] as? JsonArray).orEmpty().mapNotNull { it.str() })
                "picture" -> Picture(id, s("assetRef"), s("alt"))
                "video" -> Video(id, s("url"), obj.bool("mustFinish") ?: false)
                "callout" -> Callout(id, s("tone"), s("text"))
                "check" -> Check(id, s("questionId"))
                "game" -> Game(id, s("gameId"))
                "acknowledge" -> Acknowledge(id, s("text"))
                "question" -> Question(
                    id = id,
                    prompt = s("prompt"),
                    choices = (obj["choices"] as? JsonArray).orEmpty().mapNotNull { c ->
                        (c as? JsonObject)?.let { o -> o.string("id")?.let { SlideChoice(it, o.string("text").orEmpty()) } }
                    },
                    multiple = obj.bool("multiple") ?: false,
                    xp = obj.int("xp") ?: 0,
                )
                else -> Unknown(id)
            }
        }
    }
}

/** `GET/POST builder/lessons/<id>/answers`: the learner's state on one slide question. */
@Serializable
data class SlideAnswer(
    val blockId: String,
    val firstCorrect: Boolean = false,
    val solved: Boolean = false,
    val attempts: Int = 0,
    val xpAwarded: Int = 0,
    /** Empty until the question is solved, so the key never leaks early. */
    val correctChoiceIds: List<String> = emptyList(),
    val explain: String = "",
    /** On an answer just given: whether it was right. */
    val correct: Boolean? = null,
    val award: Xp? = null,
) {
    @Serializable
    data class Xp(val awarded: Int)
}

/** The parsed slide deck, when this is a format 1 lesson. */
val PublishedLesson.slideDeck: SlideDeck? get() = SlideDeck.parse(lessonJson)

/**
 * Every stored file the lesson shows or plays, for saving it offline: recorded narration,
 * uploaded clips, slide background pictures and picture blocks. Links to Vimeo/YouTube
 * aren't files we can keep, so they're not here. Mirrors `assetRefs` in LearnModels.swift.
 */
fun PublishedLesson.assetRefs(): Set<String> {
    val refs = (narration.values + clips.values).toMutableSet()
    slideDeck?.slides?.forEach { slide ->
        (slide.background as? Slide.Background.Picture)?.let { refs += it.assetRef }
        slide.blocks.filterIsInstance<SlideBlock.Picture>().forEach { refs += it.assetRef }
    }
    return refs.filter { AssetRef.id(it) != null }.toSet()
}

// Small helpers so the hand parsing above reads cleanly. Each returns null for a missing
// key or a value of the wrong kind, never throws.
private fun JsonElement.str(): String? = (this as? JsonPrimitive)?.takeIf { it.isString }?.content
private fun JsonObject.string(key: String): String? = this[key]?.str()
private fun JsonObject.bool(key: String): Boolean? = (this[key] as? JsonPrimitive)?.booleanOrNull
private fun JsonObject.int(key: String): Int? = (this[key] as? JsonPrimitive)?.intOrNull

@Serializable private data class SlideAnswerBody(val blockId: String, val choiceIds: List<String>)

/** What this learner has already answered on the lesson's slide questions. */
suspend fun LearnApi.slideAnswers(lessonId: String): List<SlideAnswer> =
    client.send(com.soteriaforge.forgeapi.Endpoint.get("builder/lessons/$lessonId/answers"))

/** Answer one slide question; the server grades it and settles XP on the first answer. */
suspend fun LearnApi.answerSlide(lessonId: String, blockId: String, choiceIds: List<String>): SlideAnswer =
    client.send(com.soteriaforge.forgeapi.Endpoint.post("builder/lessons/$lessonId/answers", SlideAnswerBody(blockId, choiceIds)))
