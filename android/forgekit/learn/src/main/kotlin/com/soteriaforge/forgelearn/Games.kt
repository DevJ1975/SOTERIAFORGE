package com.soteriaforge.forgelearn

import com.soteriaforge.forgeapi.Endpoint
import com.soteriaforge.forgeapi.forgeJson
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonObject

// The five no-code card games (libs/games/src/lib/card-game.model.ts), read from the
// `config` a game lesson carries. Mirrors ForgeLearn/CardGames.swift.
//
// The learner's copy never holds the answer key (which bucket a card goes in, which
// scenario choice is right, which spot is a defect): the server keeps it and grades the
// run in rust/forge-deck/src/activity.rs. So the app only collects what the learner did,
// as ActivityResponses, and shows the grade the server sends back.

/**
 * One game's settings. Every kind shares this one class with the other kinds' fields left
 * null, because that keeps decoding forgiving: a field a newer server adds is ignored, and
 * a kind this build doesn't know shows a polite message instead of crashing.
 */
@Serializable
data class CardGameConfig(
    val kind: String,
    val title: String = "",
    val cards: List<Card>? = null,
    val pairs: List<Pair>? = null,
    val shuffle: Boolean? = null,
    val buckets: List<Bucket>? = null,
    val scenarios: List<Scenario>? = null,
    val imageUrl: String? = null,
    val imageAlt: String? = null,
    val spots: List<Spot>? = null,
    val removeLabel: String? = null,
    val proceedLabel: String? = null,
    /** A recorded Coach Ray clip reading the title and instructions. */
    val audioUrl: String? = null,
    /** scenario_cards: "cards" (default), "story" or "document". */
    val mode: String? = null,
) {
    @Serializable
    data class Card(
        val id: String,
        val label: String,
        /** An `asset:<uuid>` ref or a web address; optional on every card. */
        val imageUrl: String? = null,
        /** flip_reveal: what's on the back. */
        val revealText: String? = null,
        val imageAlt: String? = null,
        /** Show the picture without the word, for learners who don't read (Jay's rule).
         *  The label stays the card's spoken name for TalkBack and Listen. */
        val pictureOnly: Boolean? = null,
    )

    @Serializable
    data class Pair(val id: String, val question: Card, val answer: Card)

    @Serializable
    data class Bucket(val id: String, val label: String, val imageUrl: String? = null, val imageAlt: String? = null)

    @Serializable
    data class Scenario(val id: String, val prompt: String, val choices: List<Choice> = emptyList()) {
        @Serializable
        data class Choice(val id: String, val text: String)
    }

    /** A spot on the inspection picture: x/y are its centre, as 0-100 % of width/height. */
    @Serializable
    data class Spot(val id: String, val label: String, val x: Double, val y: Double, val finding: String = "")

    enum class Kind(val wire: String) {
        FlipReveal("flip_reveal"),
        MatchPairs("match_pairs"),
        SortBuckets("sort_buckets"),
        ScenarioCards("scenario_cards"),
        InspectHotspots("inspect_hotspots"),
    }

    /** Null for a kind this build doesn't know. */
    val knownKind: Kind? get() = Kind.entries.firstOrNull { it.wire == kind }

    /**
     * What Listen reads when there's no recorded clip: the title, how to play and the names
     * of everything on screen, never the answers. Same as the web's `gameSpeech`
     * (libs/games/src/lib/game-player.component.ts).
     */
    val speech: String
        get() {
            val trimmed = title.trim()
            val parts = mutableListOf(if (trimmed.lastOrNull()?.let { it in ".!?" } == true) trimmed else "$trimmed.")
            when (knownKind) {
                Kind.SortBuckets -> {
                    parts += "Drag each card into the box where it belongs."
                    parts += "The boxes are: ${buckets.orEmpty().joinToString(", ") { it.label }}."
                    parts += "The cards are: ${cards.orEmpty().joinToString(", ") { it.label }}."
                }
                Kind.MatchPairs -> parts += "Turn over two cards at a time and find the pairs that go together."
                Kind.FlipReveal -> parts += "Tap each card to turn it over."
                Kind.InspectHotspots -> parts += "Look at every marked spot on the picture. Say if each one is OK or a defect, then decide."
                Kind.ScenarioCards -> {
                    parts += "For each situation, pick the best thing to do."
                    if ((mode ?: "cards") == "cards") {
                        scenarios.orEmpty().forEach { s ->
                            parts += s.prompt
                            parts += s.choices.joinToString(". ") { it.text }
                        }
                    }
                }
                null -> Unit
            }
            return parts.filter { it.isNotBlank() }.joinToString(" ")
        }

    companion object {
        /** Read a game's free-form config. Null when it isn't a card game at all. */
        fun from(config: JsonObject): CardGameConfig? = try {
            forgeJson.decodeFromJsonElement(serializer(), config)
        } catch (e: IllegalArgumentException) {
            null
        }
    }
}

/**
 * What the learner did in a game. Each kind fills its own field and leaves the rest null,
 * so only that field is sent (forgeJson leaves nulls out of request bodies).
 */
@Serializable
data class ActivityResponses(
    /** sort_buckets: card id -> bucket id, for every card. */
    val placements: Map<String, String>? = null,
    /** inspect_hotspots: spot id -> "ok" or "defect", for every spot. */
    val verdicts: Map<String, String>? = null,
    /** inspect_hotspots: "remove" (tag it out) or "proceed" (put it to work). */
    val decision: String? = null,
    /** scenario_cards: scenario id -> choice id, for every scenario. */
    val choices: Map<String, String>? = null,
    /** match_pairs: how many pairs of cards were turned over. */
    val attempts: Int? = null,
    /** flip_reveal: the cards turned over (all of them). */
    val revealed: List<String>? = null,
)

/** `POST lessons/<id>/activity`: the server's grade for one game run. */
@Serializable
data class ActivityResult(val result: Grade, val completion: LessonCompletion? = null) {
    @Serializable
    data class Item(
        val id: String,
        val correct: Boolean,
        /** The right answer(s); empty until the lesson is complete. */
        val expected: List<String> = emptyList(),
        val feedback: String? = null,
    )

    @Serializable
    data class Grade(
        val kind: String,
        val totalItems: Int = 0,
        val correctCount: Int = 0,
        /** 0-100; null for flip_reveal, which only counts finishing. The grader may send 66.7. */
        val score: Double? = null,
        val passMark: Double? = null,
        val passed: Boolean = false,
        /** A safety-critical item was answered the unsafe way: never a pass. */
        val unsafe: Boolean = false,
        val items: List<Item> = emptyList(),
    )
}

@Serializable private data class ActivityBody(val responses: ActivityResponses)

suspend fun LearnApi.submitActivity(lessonId: String, responses: ActivityResponses): ActivityResult =
    client.send(Endpoint.post("lessons/$lessonId/activity", ActivityBody(responses)))
