package com.soteriaforge.forgelearn

import com.soteriaforge.forgeapi.Endpoint
import kotlinx.serialization.Serializable

// Forge Arcade (backend/apps/arcade, the web's pages/arcade): the ranked training games
// (fire extinguisher, forklift...), today's shared daily challenge, and the season
// boards. Scores come from the server's replay of each run; the app only shows them.
// A game is played by opening its lesson, so it runs in the same player as in a course.
//
// Privacy rules the screen keeps: a learner is on a public board only after choosing
// to join (adults only), and is shown as "J. Lee". Mirrors ForgeLearn/Arcade.swift.

/** `GET arcade/games`: every game this member can see, with their best ranked run. */
@Serializable
data class ArcadeGames(
    val season: String = "",
    val games: List<Game> = emptyList(),
) {
    @Serializable
    data class Best(
        val score: Double,
        val clean: Boolean = false,
        val passed: Boolean = false,
        val rankedAttempts: Int = 0,
    )

    @Serializable
    data class Game(
        val key: String,
        val title: String,
        /** construction, general-industry, equipment or cross-industry. */
        val category: String = "",
        val ranked: Boolean = false,
        /** This is today's daily challenge. */
        val daily: Boolean = false,
        /** The lesson that plays it, and whether the member is in that course yet. */
        val lessonId: String? = null,
        val courseId: String? = null,
        val enrolled: Boolean = false,
        val best: Best? = null,
    ) {
        /** Playable here and now; otherwise the screen offers to open the course. */
        val canPlay: Boolean get() = lessonId != null && enrolled
    }

    /** The games in one category; "all" keeps every game. */
    fun inCategory(category: String): List<Game> =
        if (category == ALL) games else games.filter { it.category == category }

    companion object {
        const val ALL = "all"

        /** The category chips, in the web's order. */
        val CATEGORIES = listOf(ALL, "construction", "general-industry", "equipment", "cross-industry")
    }
}

/** Where the member stands on a board: an exact rank near the top, a band below it. */
@Serializable
data class ArcadePlace(
    val rank: Int? = null,
    /** "Top 10%"... when the member isn't in the visible top rows. */
    val band: String? = null,
    val of: Int? = null,
    val onBoard: Boolean = false,
    val points: Double? = null,
    val score: Double? = null,
) {
    /** "#3 of 40", "#3", "Top 10%", or null when there's nothing to say yet. */
    val summary: String?
        get() = when {
            rank != null && of != null -> "#$rank of $of"
            rank != null -> "#$rank"
            else -> band
        }
}

/** `GET arcade/daily`: today's challenge, the same run for everyone. */
@Serializable
data class ArcadeDaily(
    val day: String = "",
    val game: Game? = null,
    val lessonId: String? = null,
    /** The one ranked try of the day is used; more runs count as practice. */
    val rankedAttemptUsed: Boolean? = null,
) {
    @Serializable
    data class Game(val key: String, val title: String, val category: String = "")
}

/** `GET arcade/standings`: the season's top players across companies. */
@Serializable
data class ArcadeStandings(
    val season: String = "",
    val top: List<Row> = emptyList(),
    val me: ArcadePlace? = null,
) {
    @Serializable
    data class Row(
        val rank: Int,
        val handle: String,
        val crew: String = "",
        val points: Double = 0.0,
        val cleanRuns: Int = 0,
        val games: Int = 0,
    )
}

/** `GET arcade/me`: whether the member shows on the public boards. */
@Serializable
data class ArcadeProfile(
    /** The name the boards would show ("J. Lee"); empty when the profile has no name. */
    val name: String = "",
    val joined: Boolean = false,
    val handle: String? = null,
    val onBoards: Boolean = false,
    /** The company has switched the public boards on. */
    val tenantAllowsBoards: Boolean = false,
    /** The company's crews take part in the league between companies. */
    val tenantInLeague: Boolean? = null,
)

@Serializable private data class JoinBody(val confirmAdult: Boolean)

suspend fun LearnApi.arcadeGames(): ArcadeGames = client.send(Endpoint.get("arcade/games"))

suspend fun LearnApi.arcadeDaily(): ArcadeDaily = client.send(Endpoint.get("arcade/daily"))

suspend fun LearnApi.arcadeStandings(): ArcadeStandings = client.send(Endpoint.get("arcade/standings?season=current"))

suspend fun LearnApi.arcadeProfile(): ArcadeProfile = client.send(Endpoint.get("arcade/me"))

/** Show up on the public boards. [confirmAdult]: the member said they are 18 or over. */
suspend fun LearnApi.joinArcade(confirmAdult: Boolean): ArcadeProfile =
    client.send(Endpoint.post("arcade/me", JoinBody(confirmAdult)).copy(method = "PUT"))

/** Leave every public board. [erase] also deletes the member's arcade results. */
suspend fun LearnApi.leaveArcade(erase: Boolean) =
    client.sendIgnoringBody(Endpoint.delete(if (erase) "arcade/me?erase=1" else "arcade/me"))
