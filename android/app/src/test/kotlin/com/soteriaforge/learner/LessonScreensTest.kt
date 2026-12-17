package com.soteriaforge.learner

import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.hasClickAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import com.soteriaforge.forgeapi.ApiClient
import com.soteriaforge.forgeauth.MemoryTokenStore
import com.soteriaforge.forgelearn.LearnApi
import com.soteriaforge.forgelearn.MyEnrollment
import com.soteriaforge.forgelearn.PublishedLesson
import com.soteriaforge.forgelearn.Question
import com.soteriaforge.forgelearn.QuestionAnswer
import com.soteriaforge.forgelearn.ScormLaunch
import com.soteriaforge.forgelearn.SlideDeck
import com.soteriaforge.learner.ui.ForgeTheme
import com.soteriaforge.learner.ui.LearnEnv
import com.soteriaforge.learner.ui.LocalLearn
import com.soteriaforge.learner.ui.QuestionInput
import com.soteriaforge.learner.ui.SlideDeckView
import com.soteriaforge.learner.ui.TrainingScreen
import com.soteriaforge.learner.ui.scormHostPage
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

// The lesson screens on the JVM. No server: the API points at a dead address, so anything
// that would call it behaves as if offline, which is also the case these screens must
// handle best.
@RunWith(RobolectricTestRunner::class)
@Config(qualifiers = "w411dp-h891dp")
class LessonScreensTest {
    @get:Rule
    val compose = createComposeRule()

    private val env = LearnEnv(
        learn = LearnApi(ApiClient("http://127.0.0.1:1/", store = MemoryTokenStore(null))),
        library = null,
        assets = null,
        sharedDevice = false,
        webOrigin = null,
    )

    private fun show(content: @androidx.compose.runtime.Composable () -> Unit) {
        compose.setContent {
            ForgeTheme(dark = false) { CompositionLocalProvider(LocalLearn provides env) { content() } }
        }
    }

    @Test
    fun `picking an answer sends that option`() {
        val q = Question(
            id = "q1", type = "mcq", prompt = "Which way do the forks go?",
            options = listOf(Question.Option("a", "Up"), Question.Option("b", "Down")),
        )
        var answer = QuestionAnswer("q1")
        show { QuestionInput(q, answer) { answer = it } }
        compose.onNodeWithText("○ Down").performClick()
        assertEquals(listOf("b"), answer.selectedOptionIds)
        compose.onNodeWithContentDescription("Listen").assertIsDisplayed()
    }

    @Test
    fun `ordering starts as an answer and the arrows move items`() {
        val q = Question(
            id = "q2", type = "ordering", prompt = "Put the steps in order",
            options = listOf(Question.Option("1", "Stop"), Question.Option("2", "Lower forks")),
        )
        show {
            var answer by remember { mutableStateOf(QuestionAnswer("q2")) }
            QuestionInput(q, answer) { answer = it }
            androidx.compose.material3.Text("order=" + answer.order?.joinToString(","))
        }
        compose.onNodeWithText("order=1,2").assertIsDisplayed()
        compose.onNodeWithContentDescription("Move Lower forks up").performClick()
        compose.onNodeWithText("order=2,1").assertIsDisplayed()
    }

    private val deckJson = """
        {"format":1,"slides":[
          {"id":"s1","title":"Before you drive","blocks":[{"type":"text","id":"t","text":"Walk around the truck."}]},
          {"id":"s2","title":"Ready?","blocks":[{"type":"question","id":"q","prompt":"Horn checked?","choices":[{"id":"y","text":"Yes"}]}]}
        ]}
    """.trimIndent()

    @Test
    fun `slides page with Back and Next, and a question holds the finish`() {
        val deck = SlideDeck.parse(deckJson)!!
        val published = PublishedLesson("l1", 1, deckJson)
        var finished = false
        show { SlideDeckView("l1", deck, published, emptyList(), offline = true) { finished = true } }
        compose.onNodeWithText("Before you drive").assertIsDisplayed()
        compose.onNodeWithText("Back").assertIsNotEnabled()
        compose.onNodeWithText("Slide 1 of 2").assertIsDisplayed()
        compose.onNode(hasText("Next") and hasClickAction()).performClick()
        compose.onNodeWithText("Ready?").assertIsDisplayed()
        // Offline: the question can't be graded, so the slides can't be finished yet.
        compose.onNodeWithText("I've finished the slides").assertIsNotEnabled()
        compose.onNodeWithText("Answer this when you're back online.").assertIsDisplayed()
        assertFalse(finished)
        compose.onNodeWithText("Back").assertIsEnabled().performClick()
        compose.onNodeWithText("Before you drive").assertIsDisplayed()
    }

    @Test
    fun `a course in My training opens its outline`() {
        val course = MyEnrollment(id = "e1", courseId = "c1", progressPct = 40, course = MyEnrollment.CourseRef("c1", "Forklift Operator"))
        var opened: String? = null
        show { TrainingScreen(HomeData(enrollments = listOf(course), loaded = true)) { opened = it } }
        compose.onNodeWithText("Forklift Operator").performClick()
        assertEquals("c1", opened)
    }

    @Test
    @Config(qualifiers = "es-w411dp-h891dp")
    fun `slides speak Spanish`() {
        val deck = SlideDeck.parse(deckJson)!!
        show { SlideDeckView("l1", deck, PublishedLesson("l1", 1, deckJson), emptyList(), offline = true) {} }
        compose.onNodeWithText("Diapositiva 1 de 2").assertIsDisplayed()
        compose.onNode(hasText("Siguiente") and hasClickAction()).assertIsEnabled()
    }

    @Test
    fun `the SCORM host page can't be broken out of by a hostile title or url`() {
        val page = scormHostPage(ScormLaunch(id = "x</script><script>alert(1)", url = "https://c.example/p", origin = "https://c.example"))
        assertFalse(page.contains("</script><script>alert(1)"))
        assertTrue(page.contains("forge.postMessage"))
    }
}
