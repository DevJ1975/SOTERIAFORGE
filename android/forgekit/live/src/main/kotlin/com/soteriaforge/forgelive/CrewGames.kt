package com.soteriaforge.forgelive

import kotlinx.serialization.Serializable

// The crew games a trainer runs in a live class (backend/apps/engage/crew_games.py):
// Hazard Bingo, Two Safe One Not and Safety Tug-of-War. The server keeps the scores and
// the clock; the phone shows the open round and sends one move. Mirrors
// apple/ForgeKit/Sources/ForgeLive/CrewGames.swift.

/** The crew game in the session state (`game`). */
@Serializable
data class CrewGameState(
    val id: String,
    /** `hazard_bingo`, `two_safe_one_not` or `tug_of_war`; see [type]. */
    val kind: String,
    val title: String = "",
    val status: String,
    /** The round on screen, -1 before the first. */
    val round: Int = -1,
    val rounds: Int = 0,
    val revealed: Boolean = false,
    val roundState: Round? = null,
    val bingo: Bingo? = null,
    val teams: List<Team>? = null,
    val tug: Tug? = null,
    val myPoints: Int? = null,
) {
    enum class Kind(val apiValue: String) {
        HazardBingo("hazard_bingo"),
        TwoSafeOneNot("two_safe_one_not"),
        TugOfWar("tug_of_war"),
    }

    /** Null for a game added after this build: the screen says to watch the big screen. */
    val type: Kind? get() = Kind.entries.firstOrNull { it.apiValue == kind }
    val isPlaying: Boolean get() = status == "playing"

    /** A question round (Two Safe One Not, Tug-of-War). */
    @Serializable
    data class Round(
        val index: Int,
        val prompt: String,
        val options: List<BoardClue.Option> = emptyList(),
        /** After the reveal: the right option (in Two Safe One Not, the unsafe one). */
        val correct: String? = null,
        val explain: String? = null,
        val opensAt: String? = null,
        val closesAt: String? = null,
        /** `open`, `closed` or `revealed`. */
        val status: String,
        val answered: Int = 0,
        val myAnswer: BoardClue.MyAnswer? = null,
    ) {
        val isOpen: Boolean get() = status == "open"
        val isRevealed: Boolean get() = status == "revealed"
    }

    @Serializable
    data class Bingo(
        val size: Int = 5,
        val called: List<BoardClue.Option> = emptyList(),
        /** This learner's card, row by row. */
        val card: List<Cell>? = null,
        val myLines: Int = 0,
        val winnerCount: Int = 0,
        /** 1 for the first to call bingo. Null until this learner has a line. */
        val myPlace: Int? = null,
    ) {
        @Serializable
        data class Cell(val id: String, val text: String, val marked: Boolean = false)

        /** A square can be marked once its hazard has been called, and only once. */
        fun canMark(cell: Cell): Boolean = !cell.marked && called.any { it.id == cell.id }
    }

    @Serializable
    data class Team(val id: String, val name: String, val score: Int? = null, val players: Int = 0, val right: Int? = null)

    @Serializable
    data class Tug(
        val teams: List<Team> = emptyList(),
        /** -100 (the second crew has won) to 100 (the first crew has won). */
        val position: Int = 0,
        val pullToWin: Int = 100,
    ) {
        /** Where the knot sits across the rope, 0 (far left) to 1 (far right). */
        val knot: Float get() = (0.5f - position.coerceIn(-100, 100) / 200f)
    }
}
