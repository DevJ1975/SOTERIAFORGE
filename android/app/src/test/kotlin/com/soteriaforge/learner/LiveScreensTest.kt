package com.soteriaforge.learner

import androidx.compose.runtime.Composable
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.hasClickAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performTextInput
import com.soteriaforge.forgelive.BeatAnswerBody
import com.soteriaforge.forgelive.BeatAnswerResult
import com.soteriaforge.forgelive.BeatPlan
import com.soteriaforge.forgelive.BoardClue
import com.soteriaforge.forgelive.BoardState
import com.soteriaforge.forgelive.Choice
import com.soteriaforge.forgelive.CrewGameState
import com.soteriaforge.forgelive.Grade
import com.soteriaforge.forgelive.Interaction
import com.soteriaforge.forgelive.LiveSession
import com.soteriaforge.forgelive.LiveState
import com.soteriaforge.forgelive.Pointer
import com.soteriaforge.forgelive.ServerTime
import com.soteriaforge.forgelive.Stage
import com.soteriaforge.forgelive.Step
import com.soteriaforge.forgelive.Tap
import com.soteriaforge.learner.ui.BoardClueView
import com.soteriaforge.learner.ui.CrewGamePlay
import com.soteriaforge.learner.ui.FollowLesson
import com.soteriaforge.learner.ui.ForgeTheme
import com.soteriaforge.learner.ui.JoinClassCard
import com.soteriaforge.learner.ui.JoinClassScreen
import com.soteriaforge.learner.ui.JoinUi
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

// Phase 4 screens: joining a class and answering in one. The screens take plain data
// and callbacks, so each test sets up the moment of the class it cares about (a vote
// open, a hunt, a bingo card) and checks what the learner can do and what gets sent.
// The beat plans are written out by hand here; LiveTest in forgekit:live checks that
// the Rust core makes the same shapes.
@RunWith(RobolectricTestRunner::class)
@Config(qualifiers = "w411dp-h891dp")
class LiveScreensTest {
    @get:Rule
    val compose = createComposeRule()

    private fun show(content: @Composable () -> Unit) {
        compose.setContent { ForgeTheme(dark = false) { content() } }
    }

    private val now = ServerTime.parse("2026-12-18T10:00:10+00:00")!!

    private fun pointer(mode: String = "follow", started: String = "2026-12-18T10:00:00+00:00") =
        Pointer("L", "V", 3, "preop", 0, beatStartedAt = started, followMode = mode, seq = 1)

    private fun state(status: String = "live") = LiveState(
        id = "S", classroomId = "C", title = "Forklift pre-op", status = status, version = 1,
        serverTime = "2026-12-18T10:00:10+00:00", me = LiveState.Me(),
    )

    private fun plan(interaction: Interaction?, reveal: String? = null) = BeatPlan(
        sceneId = "preop", sceneTitle = "Walk the truck", beatId = "b1", beatIndex = 0, beatCount = 3,
        stage = Stage(kind = "layered", kitRef = "kit:forklift-bay"),
        interaction = interaction, reveal = reveal,
    )

    private fun snapshot(
        plan: BeatPlan?,
        mode: String = "follow",
        answer: BeatAnswerResult? = null,
        revealed: Map<String, BeatAnswerResult> = emptyMap(),
        status: String = "live",
        hasPointer: Boolean = true,
    ) = LiveSession.Snapshot(
        state = state(status),
        pointer = if (hasPointer) pointer(mode) else null,
        plan = plan,
        streaming = true,
        ended = status != "live",
        currentAnswer = answer,
        revealed = revealed,
    )

    private fun follow(snapshot: LiveSession.Snapshot, sent: MutableList<BeatAnswerBody> = mutableListOf()) = show {
        FollowLesson(snapshot, serverNow = { now }, preview = { _, _ -> null }, onSubmit = { sent += it })
    }

    // ---- joining -----------------------------------------------------------------

    @Test
    fun joinNeedsSixLettersOrNumbers() {
        val joined = mutableListOf<String>()
        show { JoinClassScreen(JoinUi(), pendingCode = null, onJoin = { joined += it }, onBack = {}) }
        compose.onNodeWithText("Join").assertIsNotEnabled()
        compose.onNodeWithText("ABC 123").performTextInput("k7m 2qx")
        compose.onNodeWithText("Join").assertIsEnabled().performClick()
        assertEquals(listOf("K7M 2QX"), joined)
    }

    @Test
    fun aJoinLinkJoinsAtOnceAndErrorsShow() {
        val joined = mutableListOf<String>()
        show { JoinClassScreen(JoinUi(error = "This class has ended."), pendingCode = "forgeimmersive://join?code=K7M2QX", onJoin = { joined += it }, onBack = {}) }
        compose.waitForIdle()
        assertEquals(listOf("forgeimmersive://join?code=K7M2QX"), joined)
        compose.onNodeWithText("This class has ended.").assertExists()
    }

    @Test
    fun theJoinCardOpensTheJoinScreen() {
        var opened = false
        show { JoinClassCard { opened = true } }
        compose.onNodeWithText("Join a live class").assertExists()
        compose.onNodeWithText("Join").performClick()
        assertTrue(opened)
    }

    // ---- following ---------------------------------------------------------------

    @Test
    fun aVoteSendsTheChosenOption() {
        val sent = mutableListOf<BeatAnswerBody>()
        val vote = Interaction("vote", "Would you drive it?", options = listOf(Choice("go", "Yes, drive"), Choice("stop", "No, tag it out")))
        follow(snapshot(plan(vote)), sent)
        compose.onNodeWithText("No, tag it out").performScrollTo().performClick()
        assertEquals(listOf(BeatAnswerBody.vote("b1", "stop")), sent)
    }

    @Test
    fun aSequenceIsReorderedWithButtonsAndLockedIn() {
        val sent = mutableListOf<BeatAnswerBody>()
        val order = Interaction("sequence", "Put the checks in order", steps = listOf(Step("a", "Walk around"), Step("b", "Check the forks"), Step("c", "Test the horn")))
        follow(snapshot(plan(order)), sent)
        compose.onNodeWithContentDescription("Move up: Test the horn").performScrollTo().performClick()
        compose.onNodeWithText("Lock in this order").performScrollTo().performClick()
        assertEquals(listOf(BeatAnswerBody.sequence("b1", listOf("a", "c", "b"))), sent)
    }

    @Test
    fun aHuntCanBeAnsweredFromTheListOfPlaces() {
        val sent = mutableListOf<BeatAnswerBody>()
        follow(snapshot(plan(Interaction("hunt", "Find the hazards"))), sent)
        compose.onNodeWithText("Send my hazards").performScrollTo().assertIsNotEnabled()
        // The list comes from the kit bundled in the app (assets/kits).
        compose.onNodeWithText("Choose from a list instead").performScrollTo().performClick()
        // The place's name is also sketched on the scene; tick the one in the list.
        compose.onNode(hasText("Floor in front of the racking, where fluid would pool") and hasClickAction()).performScrollTo().performClick()
        compose.onNodeWithText("Send my hazards").performScrollTo().assertIsEnabled().performClick()
        val body = sent.single()
        assertEquals("b1", body.beatId)
        assertEquals(1, body.taps?.size)
    }

    @Test
    fun anAnswerShowsHowItWentWithoutGivingAwayWhatWasMissed() {
        val hunt = Interaction("hunt", "Find the hazards")
        val answer = BeatAnswerResult(
            "b1", "2026-12-18T10:00:05+00:00",
            result = Grade(kind = "hunt", passed = false, xp = 10, found = listOf("t1"), missedCount = 2),
        )
        follow(snapshot(plan(hunt), answer = answer))
        compose.onNodeWithText("Not all of them").assertExists()
        compose.onNodeWithText("Found 1 of 3. Watch the big screen for the answer.").assertExists()
        compose.onNodeWithText("+10 XP").assertExists()
    }

    @Test
    fun aRevealBeatShowsWhatWasMissed() {
        val mine = BeatAnswerResult(
            "b0", "2026-12-18T10:00:05+00:00", revealed = true,
            result = Grade(kind = "hunt", passed = false, found = listOf("t1"), missed = listOf("t2", "t3")),
        )
        follow(snapshot(plan(null, reveal = "b0"), revealed = mapOf("b0" to mine)))
        compose.onNodeWithText("Here's what you missed").assertExists()
        compose.onNodeWithText("Missed 2 of 3. It's on the big screen now.").assertExists()
    }

    @Test
    fun aTimedQuestionClosesWhenTheServerSaysSo() {
        val vote = Interaction("vote", "Quick!", options = listOf(Choice("a", "Stop")), timeLimitS = 5)
        // Started at 10:00:00, five seconds allowed; the server clock says 10:00:10.
        follow(snapshot(plan(vote)).copy())
        compose.onNodeWithText("Time's up.").assertExists()
        compose.onNodeWithText("Stop").assertDoesNotExist()
    }

    @Test
    fun eyesUpPointsAtTheBigScreen() {
        follow(snapshot(plan(null), mode = "eyes_up"))
        compose.onNodeWithText("Eyes on the big screen").assertExists()
    }

    @Test
    fun beforeTheLessonAndAfterTheClass() {
        follow(snapshot(null, hasPointer = false))
        compose.onNodeWithText("You're in").assertExists()
    }

    @Test
    fun anEndedClassSaysThanks() {
        follow(snapshot(null, status = "ended"))
        compose.onNodeWithText("Class ended").assertExists()
    }

    // ---- Hazard Board and crew games ---------------------------------------------

    private val options = listOf(BoardClue.Option("o1", "Chock the wheels"), BoardClue.Option("o2", "Leave it running"))

    @Test
    fun hazardBoardTakesOneAnswer() {
        val picked = mutableListOf<String>()
        val clue = BoardClue(0, 0, "Docks", 200, "What first?", options, closesAt = "2026-12-18T10:00:30+00:00", status = "open")
        val board = BoardState("g", status = "playing", clue = clue, teams = listOf(BoardState.Team("t", "Crew A", 400)), myTeamId = "t")
        show { BoardClueView(board, clue, serverNow = { now }) { picked += it } }
        compose.onNodeWithText("Chock the wheels").performClick()
        assertEquals(listOf("o1"), picked)
        compose.onNodeWithText("Crew A").assertExists()
    }

    @Test
    fun hazardBoardRevealSaysHowTheCrewDid() {
        val clue = BoardClue(
            0, 0, "Docks", 200, "What first?", options, status = "revealed", correctOptionId = "o1",
            explain = "A rolling trailer kills.", myAnswer = BoardClue.MyAnswer("o1", correct = true, points = 200),
        )
        val board = BoardState("g", status = "playing", clue = clue)
        show { BoardClueView(board, clue, serverNow = { now }) {} }
        compose.onNodeWithText("Right! Your crew gets +200").assertExists()
        compose.onNodeWithText("A rolling trailer kills.").assertExists()
        compose.onNodeWithText("Leave it running").assertIsNotEnabled()
    }

    @Test
    fun bingoOnlyMarksCalledHazards() {
        val moves = mutableListOf<Pair<String?, Int?>>()
        val bingo = CrewGameState.Bingo(
            size = 2,
            called = listOf(BoardClue.Option("h2", "Blocked exit")),
            card = listOf(
                CrewGameState.Bingo.Cell("h1", "Frayed cord"),
                CrewGameState.Bingo.Cell("h2", "Blocked exit"),
                CrewGameState.Bingo.Cell("h3", "No guard"),
                CrewGameState.Bingo.Cell("h4", "Spill", marked = true),
            ),
        )
        val game = CrewGameState("g", kind = "hazard_bingo", status = "playing", bingo = bingo)
        show { CrewGamePlay(game, serverNow = { now }) { option, cell -> moves += option to cell } }
        compose.onNodeWithText("Frayed cord").performClick()
        assertTrue("not called yet: nothing sent", moves.isEmpty())
        compose.onNodeWithText("Just called").assertExists()
        // The called hazard shows twice (the "just called" line and the card): tap the card's.
        compose.onAllNodes(hasText("Blocked exit") and hasClickAction())[0].performClick()
        assertEquals(listOf<Pair<String?, Int?>>(null to 1), moves)
    }

    @Test
    fun tugOfWarAnswersOnceAndShowsTheRope() {
        val moves = mutableListOf<Pair<String?, Int?>>()
        val round = CrewGameState.Round(0, "Which is unsafe?", listOf(BoardClue.Option("a", "Hard hat"), BoardClue.Option("b", "No harness")), status = "open")
        val game = CrewGameState(
            "g", kind = "tug_of_war", status = "playing", round = 0, rounds = 5, roundState = round,
            tug = CrewGameState.Tug(listOf(CrewGameState.Team("1", "Crew A"), CrewGameState.Team("2", "Crew B")), position = 40),
        )
        show { CrewGamePlay(game, serverNow = { now }) { option, cell -> moves += option to cell } }
        compose.onNodeWithText("Round 1 of 5").assertExists()
        compose.onNodeWithText("No harness").performClick()
        assertEquals(listOf<Pair<String?, Int?>>("b" to null), moves)
        compose.onNodeWithContentDescription("Crew A is ahead by 40").assertExists()
    }
}
