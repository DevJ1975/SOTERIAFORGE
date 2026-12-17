package com.soteriaforge.learner

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import com.soteriaforge.learner.ui.ForgeTheme
import com.soteriaforge.learner.ui.WelcomeScreen
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

// Robolectric runs these on the JVM in CI (no emulator). The qualifiers pick a screen:
// a phone, and an open Galaxy Z Fold, so the layout is checked at both sizes.
@RunWith(RobolectricTestRunner::class)
class WelcomeScreenTest {
    @get:Rule
    val compose = createComposeRule()

    @Test
    @Config(qualifiers = "w411dp-h891dp")
    fun `phone shows the welcome and sign in`() {
        var tapped = false
        compose.setContent { ForgeTheme(dark = false) { WelcomeScreen(coreFormat = 2) { tapped = true } } }
        compose.onNodeWithText("Safety training that goes where you work").assertIsDisplayed()
        compose.onNodeWithText("Lesson engine ready (format 2)").assertIsDisplayed()
        compose.onNodeWithText("Sign in").performClick()
        assertTrue(tapped)
    }

    @Test
    @Config(qualifiers = "w884dp-h832dp")
    fun `open foldable says when the lesson engine is missing`() {
        compose.setContent { ForgeTheme(dark = true) { WelcomeScreen(coreFormat = null) {} } }
        compose.onNodeWithText("Lesson engine not found on this device").assertIsDisplayed()
    }

    @Test
    @Config(qualifiers = "es-w411dp-h891dp")
    fun `spanish strings load`() {
        compose.setContent { ForgeTheme(dark = false) { WelcomeScreen(coreFormat = 2) {} } }
        compose.onNodeWithText("Iniciar sesión").assertIsDisplayed()
    }
}
