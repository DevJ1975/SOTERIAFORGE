package com.soteriaforge.learner

import androidx.compose.runtime.Composable
import androidx.compose.ui.test.assertCountEquals
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onAllNodesWithContentDescription
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import com.soteriaforge.forgelive.MediaRights
import com.soteriaforge.forgelive.VideoTile
import com.soteriaforge.learner.ui.ClassVideoPanel
import com.soteriaforge.learner.ui.DeviceCheckResult
import com.soteriaforge.learner.ui.DeviceCheckResult.Mark
import com.soteriaforge.learner.ui.ForgeTheme
import com.soteriaforge.learner.ui.VideoUi
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

// The class video strip and "Check this device", fed plain VideoUi values. No camera,
// no LiveKit server: these check what the learner sees and can press in each moment
// (lobby, connected, allowed to talk or not, failed), not the video itself.
@RunWith(RobolectricTestRunner::class)
@Config(qualifiers = "w411dp-h891dp")
class ClassVideoScreensTest {
    @get:Rule
    val compose = createComposeRule()

    private fun show(content: @Composable () -> Unit) {
        compose.setContent { ForgeTheme(dark = false) { content() } }
    }

    private val trainer = VideoTile("t", "Ray", trainer = true, screen = false, local = false, hasVideo = false)
    private val me = VideoTile("me", "Ana", trainer = false, screen = false, local = true, hasVideo = false)

    @Test
    fun `the lobby says the trainer will let you in, and the hand still works`() {
        var hand: Boolean? = null
        show { ClassVideoPanel(VideoUi(phase = VideoUi.Phase.Waiting), video = null, handRaised = false, onHand = { hand = it }, onRetry = {}) }
        compose.onNodeWithText("Waiting for the trainer to let you in…").assertExists()
        compose.onNodeWithText("Raise hand").performClick()
        assertEquals(true, hand)
    }

    @Test
    fun `a raised hand offers to lower it`() {
        var hand: Boolean? = null
        show { ClassVideoPanel(VideoUi(), video = null, handRaised = true, onHand = { hand = it }, onRetry = {}) }
        compose.onNodeWithText("Lower hand").performClick()
        assertEquals(false, hand)
    }

    @Test
    fun `microphone and camera buttons only appear once the trainer allows them`() {
        val connected = VideoUi(phase = VideoUi.Phase.Connected, tiles = listOf(trainer, me))
        show { ClassVideoPanel(connected, video = null, handRaised = false, onHand = {}, onRetry = {}) }
        compose.onAllNodesWithContentDescription("Turn on microphone").assertCountEquals(0)
        compose.onAllNodesWithContentDescription("Turn on camera").assertCountEquals(0)
        compose.onNodeWithContentDescription("Ray (trainer)").assertExists()
        compose.onNodeWithContentDescription("You").assertExists()
    }

    @Test
    fun `allowed to talk shows the microphone, and an open microphone offers to mute`() {
        val talking = VideoUi(phase = VideoUi.Phase.Connected, tiles = listOf(trainer, me), rights = MediaRights(microphone = true, camera = false, screen = false), microphoneOn = true)
        show { ClassVideoPanel(talking, video = null, handRaised = false, onHand = {}, onRetry = {}) }
        compose.onNodeWithContentDescription("Turn off microphone").assertExists()
        compose.onAllNodesWithContentDescription("Turn on camera").assertCountEquals(0)
    }

    @Test
    fun `the strip can be hidden and shown again`() {
        show { ClassVideoPanel(VideoUi(phase = VideoUi.Phase.Connected, tiles = listOf(trainer)), video = null, handRaised = false, onHand = {}, onRetry = {}) }
        compose.onNodeWithContentDescription("Ray (trainer)").assertExists()
        compose.onNodeWithText("Hide video").performClick()
        compose.onAllNodesWithContentDescription("Ray (trainer)").assertCountEquals(0)
        compose.onNodeWithText("Show video").performClick()
        compose.onNodeWithContentDescription("Ray (trainer)").assertExists()
    }

    @Test
    fun `a failed video says why and offers to try again`() {
        var retried = false
        show { ClassVideoPanel(VideoUi(phase = VideoUi.Phase.Failed, error = "This class is locked."), video = null, handRaised = false, onHand = {}, onRetry = { retried = true }) }
        compose.onNodeWithText("This class is locked.").assertExists()
        compose.onNodeWithText("Try video again").performClick()
        assertEquals(true, retried)
    }

    @Test
    fun `the device check reads the room as three plain answers`() {
        val connecting = DeviceCheckResult.of(VideoUi(phase = VideoUi.Phase.Connecting), cameraAllowed = true, microphoneAllowed = true, heard = false)
        assertEquals(DeviceCheckResult(Mark.Waiting, Mark.Waiting, Mark.Waiting), connecting)

        val working = VideoUi(phase = VideoUi.Phase.Connected, tiles = listOf(me.copy(hasVideo = true)), cameraOn = true, microphoneOn = true)
        assertEquals(DeviceCheckResult(Mark.Good, Mark.Good, Mark.Good), DeviceCheckResult.of(working, cameraAllowed = true, microphoneAllowed = true, heard = true))

        val noPicture = VideoUi(phase = VideoUi.Phase.Connected, tiles = listOf(me), cameraOn = false)
        assertEquals(Mark.Problem, DeviceCheckResult.of(noPicture, cameraAllowed = true, microphoneAllowed = true, heard = false).camera)

        val refused = DeviceCheckResult.of(working, cameraAllowed = false, microphoneAllowed = false, heard = false)
        assertEquals(Mark.Skipped, refused.camera)
        assertEquals(Mark.Skipped, refused.microphone)

        val offline = DeviceCheckResult.of(VideoUi(phase = VideoUi.Phase.Failed), cameraAllowed = true, microphoneAllowed = true, heard = false)
        assertEquals(DeviceCheckResult(Mark.Problem, Mark.Problem, Mark.Problem), offline)
    }
}
