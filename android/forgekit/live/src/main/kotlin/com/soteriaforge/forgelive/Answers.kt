package com.soteriaforge.forgelive

import kotlinx.serialization.Serializable

// Answers in a live class: a learner's answer to the beat on screen, the grade the server
// sends back, and the Hazard Board quiz game. The server grades everything (hunt targets
// and right orders never reach a learner's phone), so these are only what to send and
// what to show. Mirrors apple/ForgeKit/Sources/ForgeLive/AnswerModels.swift.

/** A tap on the scene, in thousandths of the scene canvas (0..1000 on both axes). */
@Serializable
data class Tap(val x: Int, val y: Int)

/** `POST engage/sessions/<id>/answers`. Exactly one of the optional fields is set. */
@Serializable
data class BeatAnswerBody(
    val beatId: String,
    val taps: List<Tap>? = null,
    val order: List<String>? = null,
    val opened: List<String>? = null,
    val optionId: String? = null,
) {
    companion object {
        fun hunt(beat: String, taps: List<Tap>) = BeatAnswerBody(beat, taps = taps)
        fun sequence(beat: String, order: List<String>) = BeatAnswerBody(beat, order = order)
        fun inspect(beat: String, opened: List<String>) = BeatAnswerBody(beat, opened = opened)
        fun vote(beat: String, option: String) = BeatAnswerBody(beat, optionId = option)
    }
}

/**
 * A grade as a learner may see it. Before the reveal a hunt only says how many were
 * missed ([missedCount]), not which, and a sequence keeps the right order to itself, so
 * nobody can read the answer off a neighbour's phone.
 */
@Serializable
data class Grade(
    /** hunt, sequence, inspect or vote. */
    val kind: String,
    /** Null for a vote: there is no right answer to a show of hands. */
    val passed: Boolean? = null,
    val xp: Int = 0,
    val found: List<String>? = null,
    val missed: List<String>? = null,
    val missedCount: Int? = null,
    val wrongTaps: Int? = null,
    val inPlace: Int? = null,
    val correctOrder: List<String>? = null,
    val optionId: String? = null,
) {
    /** Hazards found and the total there were, for "Found 3 of 5". */
    val foundCount: Int get() = found?.size ?: 0
    val totalCount: Int get() = foundCount + (missed?.size ?: missedCount ?: 0)
}

/** One answer and its grade, as `POST` and `GET engage/sessions/<id>/answers` return it. */
@Serializable
data class BeatAnswerResult(
    val beatId: String,
    val answeredAt: String,
    /** True once the trainer has revealed this beat: [Grade.missed] is filled in. */
    val revealed: Boolean = false,
    val result: Grade,
)

// ---- Hazard Board -------------------------------------------------------------------

/** The Hazard Board game in the session state (`board`). */
@Serializable
data class BoardState(
    val id: String,
    val boardId: String = "",
    val title: String = "",
    /** `playing` or `finished`. */
    val status: String,
    val clue: BoardClue? = null,
    val teams: List<Team> = emptyList(),
    val myPoints: Int = 0,
    val myTeamId: String? = null,
) {
    @Serializable
    data class Team(val id: String, val name: String, val score: Int = 0, val players: Int = 0)

    val isPlaying: Boolean get() = status == "playing"
    val myTeam: Team? get() = teams.firstOrNull { it.id == myTeamId }
}

/** The open (or just revealed) Hazard Board question. */
@Serializable
data class BoardClue(
    val category: Int,
    val index: Int,
    val categoryTitle: String = "",
    val points: Int = 0,
    val prompt: String,
    val options: List<Option> = emptyList(),
    val opensAt: String? = null,
    val closesAt: String? = null,
    /** `open`, `closed` (time's up) or `revealed`. */
    val status: String,
    val answered: Int = 0,
    /** Only after the reveal for learners. */
    val correctOptionId: String? = null,
    val explain: String? = null,
    val myAnswer: MyAnswer? = null,
) {
    @Serializable
    data class Option(val id: String, val text: String)

    @Serializable
    data class MyAnswer(val optionId: String, val correct: Boolean? = null, val points: Int? = null)

    val isOpen: Boolean get() = status == "open"
    val isRevealed: Boolean get() = status == "revealed"
}
