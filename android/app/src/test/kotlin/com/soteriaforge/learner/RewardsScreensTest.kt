package com.soteriaforge.learner

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Color
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.hasClickAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import com.soteriaforge.forgeapi.ApiClient
import com.soteriaforge.forgeapi.Me
import com.soteriaforge.forgeauth.MemoryTokenStore
import com.soteriaforge.forgelearn.ArcadeDaily
import com.soteriaforge.forgelearn.ArcadeGames
import com.soteriaforge.forgelearn.ArcadePlace
import com.soteriaforge.forgelearn.ArcadeProfile
import com.soteriaforge.forgelearn.ArcadeStandings
import com.soteriaforge.forgelearn.Badge
import com.soteriaforge.forgelearn.CourseRelease
import com.soteriaforge.forgelearn.CrewBoard
import com.soteriaforge.forgelearn.CrewBoardPeriod
import com.soteriaforge.forgelearn.LearnApi
import com.soteriaforge.forgelearn.MyEnrollment
import com.soteriaforge.forgelearn.ScoreCard
import com.soteriaforge.learner.ui.AccountScreen
import com.soteriaforge.learner.ui.ArcadeContent
import com.soteriaforge.learner.ui.ArcadeData
import com.soteriaforge.learner.ui.BoardState
import com.soteriaforge.learner.ui.ForgeTheme
import com.soteriaforge.learner.ui.LearnEnv
import com.soteriaforge.learner.ui.LocalLearn
import com.soteriaforge.learner.ui.ProgressContent
import com.soteriaforge.learner.ui.ProgressData
import com.soteriaforge.learner.ui.Sharing
import com.soteriaforge.learner.ui.WhatsNew
import com.soteriaforge.learner.ui.squareJpeg
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

// Phase 3 screens on the JVM, drawn from fixed data (each screen's "content" half takes
// its data as a parameter, so no server is needed). What's checked is what a learner
// would notice going wrong: the wrong button, a missing privacy note, a game that can't
// be started.
@RunWith(RobolectricTestRunner::class)
@Config(qualifiers = "w411dp-h891dp")
class RewardsScreensTest {
    @get:Rule
    val compose = createComposeRule()

    private val env = LearnEnv(
        learn = LearnApi(ApiClient("http://127.0.0.1:1/", store = MemoryTokenStore(null))),
        library = null,
        assets = null,
        sharedDevice = false,
        webOrigin = null,
    )

    private fun show(content: @Composable () -> Unit) {
        compose.setContent {
            ForgeTheme(dark = false) { CompositionLocalProvider(LocalLearn provides env) { content() } }
        }
    }

    // ---- My progress --------------------------------------------------------------

    private val finished = MyEnrollment(
        id = "e1", courseId = "c1", completedAt = "2026-12-02T15:00:00Z",
        course = MyEnrollment.CourseRef("c1", "Forklift Operator"),
    )
    private val earned = Badge(
        id = "b1", key = "recruit", name = "Recruit", description = "Finished a first lesson",
        kind = "credential", earnedAt = "2026-12-01T10:00:00Z", awardId = "a1",
    )
    private val next = Badge(id = "b2", key = "streak", name = "Seven-day streak", progress = Badge.Progress(5, 7))

    @Test
    fun `my progress shows the level, crews only, certificates and badges`() {
        var opened: MyEnrollment? = null
        var shared: Badge? = null
        show {
            ProgressContent(
                data = ProgressData(
                    card = ScoreCard(level = 4, xpIntoLevel = 30, xpToNext = 120, totalXp = 930, todayXp = 15, streakDays = 3, strip = List(14) { it > 10 }),
                    finished = listOf(finished),
                    badges = listOf(earned, next),
                ),
                period = CrewBoardPeriod.Weekly,
                board = BoardState.Loaded(CrewBoard(crews = listOf(CrewBoard.Row(1, "c1", "Night shift", 812.4, 6, mine = true)))),
                busy = null,
                notice = null,
                onPeriod = {},
                onCertificate = { opened = it },
                onShareLink = { shared = it },
                onSaveFile = {},
            )
        }
        compose.onNodeWithText("Level 4").assertIsDisplayed()
        compose.onNodeWithText("30 / 120 XP").assertIsDisplayed()
        compose.onNodeWithText("Crews only. Your own score is private to you and your instructor.").assertExists()
        compose.onNodeWithText("Your crew").assertExists()
        compose.onNodeWithText("812 XP").assertExists()

        compose.onNodeWithContentDescription("Certificate for Forklift Operator").performScrollTo().performClick()
        assertEquals("e1", opened?.id)

        compose.onNodeWithText("Credential").performScrollTo().assertIsDisplayed()
        compose.onNodeWithText("Share link").performScrollTo().performClick()
        assertEquals("b1", shared?.id)
        compose.onNodeWithText("Almost there").performScrollTo().assertIsDisplayed()
        compose.onNodeWithText("5 of 7").assertExists()
    }

    @Test
    fun `while a certificate opens, the buttons wait`() {
        show {
            ProgressContent(
                data = ProgressData(card = ScoreCard(), finished = listOf(finished), badges = emptyList()),
                period = CrewBoardPeriod.Daily,
                board = BoardState.Loaded(CrewBoard()),
                busy = "e1",
                notice = null,
                onPeriod = {}, onCertificate = {}, onShareLink = {}, onSaveFile = {},
            )
        }
        compose.onNodeWithText("Opening…").assertExists()
        compose.onNodeWithContentDescription("Certificate for Forklift Operator").assertIsNotEnabled()
        compose.onNodeWithText("You're not on a crew yet. Your instructor assigns crews, and standings show here once you're on one.").assertExists()
        compose.onNodeWithText("You haven't earned a badge yet. Finish lessons to earn your first one.").assertExists()
    }

    @Test
    @Config(qualifiers = "es-w411dp-h891dp")
    fun `my progress in spanish`() {
        show {
            ProgressContent(
                data = ProgressData(card = ScoreCard(level = 2), badges = emptyList()),
                period = CrewBoardPeriod.Weekly,
                board = BoardState.Failed,
                busy = null, notice = null,
                onPeriod = {}, onCertificate = {}, onShareLink = {}, onSaveFile = {},
            )
        }
        compose.onNodeWithText("Mi progreso").assertIsDisplayed()
        compose.onNodeWithText("No se pudo cargar la clasificación.").assertExists()
    }

    // ---- Arcade -------------------------------------------------------------------

    private val games = ArcadeGames(
        season = "2026-W51",
        games = listOf(
            ArcadeGames.Game(
                key = "fire", title = "Fire extinguisher", category = "general-industry", ranked = true, daily = true,
                lessonId = "l1", courseId = "c1", enrolled = true, best = ArcadeGames.Best(score = 1820.0, clean = true),
            ),
            ArcadeGames.Game(key = "fork", title = "Forklift", category = "equipment", lessonId = "l2", courseId = "c2", enrolled = false),
        ),
    )

    @Test
    fun `arcade plays the daily run and opens a course it can't play yet`() {
        val played = mutableListOf<String>()
        var course: String? = null
        show {
            ArcadeContent(
                data = ArcadeData(
                    games = games,
                    daily = ArcadeDaily(day = "2026-12-18", game = ArcadeDaily.Game("fire", "Fire extinguisher"), lessonId = "l1"),
                    standings = ArcadeStandings(top = listOf(ArcadeStandings.Row(1, "J. Lee", "Acme", 4200.0)), me = ArcadePlace(rank = 7, of = 40)),
                ),
                category = ArcadeGames.ALL,
                opening = false,
                boardsError = null,
                onCategory = {},
                onPlay = { id, _, challenge -> played += "$id/${challenge ?: "-"}" },
                onOpenCourse = { course = it },
                onJoin = {},
                onLeave = {},
            )
        }
        compose.onNodeWithText("Press start").performClick()
        compose.onNodeWithText("Play").performScrollTo().performClick()
        assertEquals(listOf("l1/daily", "l1/-"), played)
        compose.onNodeWithContentDescription("Best score 1820").performScrollTo().assertIsDisplayed()
        compose.onNodeWithText("Clean run").assertExists()
        compose.onNodeWithText("Open the course").performScrollTo().performClick()
        assertEquals("c2", course)
        compose.onNodeWithText("You: #7 of 40").performScrollTo().assertIsDisplayed()
    }

    @Test
    fun `joining the boards needs the 18-or-over box ticked`() {
        var joined = false
        show {
            ArcadeContent(
                data = ArcadeData(games = games, profile = ArcadeProfile(name = "P. Lee", tenantAllowsBoards = true)),
                category = "equipment",
                opening = false,
                boardsError = null,
                onCategory = {}, onPlay = { _, _, _ -> }, onOpenCourse = {},
                onJoin = { joined = true },
                onLeave = {},
            )
        }
        // The category filter hides the fire extinguisher.
        compose.onNodeWithText("Fire extinguisher").assertDoesNotExist()
        val join = compose.onNode(hasText("Show me as P. Lee") and hasClickAction())
        join.performScrollTo().assertIsNotEnabled()
        compose.onNodeWithText("I am 18 or over").performScrollTo().performClick()
        join.assertIsEnabled().performClick()
        assertTrue(joined)
    }

    @Test
    fun `boards switched off by the company say so`() {
        show {
            ArcadeContent(
                data = ArcadeData(games = games, profile = ArcadeProfile(name = "P. Lee", tenantAllowsBoards = false, tenantInLeague = true)),
                category = ArcadeGames.ALL, opening = false, boardsError = null,
                onCategory = {}, onPlay = { _, _, _ -> }, onOpenCourse = {}, onJoin = {}, onLeave = {},
            )
        }
        compose.onNodeWithText(
            "Your organization hasn't turned on public boards. Your scores still count for your crew's league standing, and you see your own rank here.",
        ).performScrollTo().assertIsDisplayed()
        compose.onNodeWithText("I am 18 or over").assertDoesNotExist()
    }

    // ---- What's new ---------------------------------------------------------------

    private val changelog = listOf(
        CourseRelease("1.2.0", "2026-12-10", "minor", listOf(CourseRelease.Change("Added", listOf("Dock plate check")))),
        CourseRelease("1.1.0", "2026-11-01", "minor", listOf(CourseRelease.Change("Fixed", listOf("Typo in the quiz")))),
    )

    @Test
    fun `a learner on an older version sees everything since, already open`() {
        show { WhatsNew("1.2.0", changelog, completedVersion = "1.0.0") }
        compose.onNodeWithText("You finished version 1.0.0. Here's what changed since then.").assertIsDisplayed()
        compose.onNodeWithText("•  Dock plate check").assertIsDisplayed()
        compose.onNodeWithText("•  Typo in the quiz").assertIsDisplayed()
    }

    @Test
    fun `everyone else sees the newest notes folded away`() {
        show { WhatsNew("1.2.0", changelog, completedVersion = "") }
        compose.onNodeWithText("Version 1.2.0").assertIsDisplayed()
        compose.onNodeWithText("•  Dock plate check").assertDoesNotExist()
        compose.onNodeWithText("See what changed").performClick()
        compose.onNodeWithText("•  Dock plate check").assertIsDisplayed()
        compose.onNodeWithText("•  Typo in the quiz").assertDoesNotExist()
    }

    @Test
    fun `a course without a version shows no card`() {
        show { WhatsNew("", emptyList(), "") }
        compose.onNodeWithText("What's new").assertDoesNotExist()
    }

    // ---- Profile picture ----------------------------------------------------------

    @Test
    fun `account offers the preset pictures and marks the chosen one`() {
        val me = Me(member = Me.Member(uid = "m1", displayName = "Pat Lee", role = "learner", avatar = "preset:welder"))
        show { AccountScreen(me, "0.3.0", onSignOut = {}, onAvatarChanged = {}) }
        compose.onNodeWithText("Profile picture").assertIsDisplayed()
        compose.onNodeWithContentDescription("Welder").performScrollTo().assertIsDisplayed()
        compose.onNodeWithContentDescription("Fire extinguisher").performScrollTo().assertIsDisplayed()
        compose.onNodeWithText("Use my initials instead").performScrollTo().assertIsDisplayed()
    }

    @Test
    fun `every preset has a picture in the app`() {
        val context = androidx.test.core.app.ApplicationProvider.getApplicationContext<android.content.Context>()
        com.soteriaforge.forgelearn.AvatarPreset.all.forEach { preset ->
            val id = context.resources.getIdentifier(preset.drawableName, "drawable", context.packageName)
            assertTrue("missing drawable ${preset.drawableName}", id != 0)
        }
    }

    @Test
    fun `photos are cropped square and shrunk before upload`() {
        val wide = Bitmap.createBitmap(2000, 1000, Bitmap.Config.ARGB_8888).apply { eraseColor(Color.RED) }
        val jpeg = squareJpeg(wide)
        val back = BitmapFactory.decodeByteArray(jpeg, 0, jpeg.size)
        assertEquals(512, back.width)
        assertEquals(512, back.height)
        assertTrue("well under the server's 512 KB limit", jpeg.size < 512 * 1024)
    }

    @Test
    fun `shared file names can't break out of their folder`() {
        assertEquals("Certificate - Forklift - Reach truck.pdf", Sharing.safeName("Certificate - Forklift / Reach truck.pdf"))
        assertEquals("..-..-etc-passwd", Sharing.safeName("../../etc/passwd"))
        assertEquals("file", Sharing.safeName("   "))
    }
}
