package com.soteriaforge.learner

import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertCountEquals
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.hasClickAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.onAllNodesWithText
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performTextInput
import androidx.test.core.app.ApplicationProvider
import com.soteriaforge.forgeapi.ApiClient
import com.soteriaforge.forgeapi.EmailVerifyAnswer
import com.soteriaforge.forgeapi.Me
import com.soteriaforge.forgeauth.DeviceTenant
import com.soteriaforge.forgeauth.MemoryTokenStore
import com.soteriaforge.forgeauth.PasskeyRequest
import com.soteriaforge.forgeauth.SignInState
import com.soteriaforge.forgelearn.AppUpdateStatus
import com.soteriaforge.forgelearn.LearnApi
import com.soteriaforge.forgelearn.MyEnrollment
import com.soteriaforge.forgelearn.ScoreCard
import com.soteriaforge.learner.ui.ForgeTheme
import com.soteriaforge.learner.ui.LearnEnv
import com.soteriaforge.learner.ui.IntroGate
import com.soteriaforge.learner.ui.LearnerShell
import com.soteriaforge.learner.ui.TourSeen
import com.soteriaforge.learner.ui.LocalLearn
import com.soteriaforge.learner.ui.SignInActions
import com.soteriaforge.learner.ui.SignInRoot
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

/** Records which buttons were pressed, instead of calling a server. */
private class FakeActions : SignInActions {
    val calls = mutableListOf<String>()
    override fun signIn(email: String, password: String, tenant: String) { calls += "signIn $email $tenant" }
    override fun sendCode(email: String) { calls += "sendCode $email" }
    override fun verifyCode(email: String, code: String) { calls += "verifyCode $code" }
    override fun verifyMfa(challenge: String, code: String) { calls += "mfa $code" }
    override fun chooseTenant(ticket: String, tenant: String) { calls += "choose $tenant" }
    override fun requestReset(email: String, tenant: String, sent: (Boolean) -> Unit) { calls += "reset"; sent(true) }
    override fun setUpDevice(number: String) { calls += "setUp $number" }
    override fun forgetDevice() { calls += "forget" }
    override fun signInWithPin(username: String, pin: String) { calls += "pin $username" }
    override fun passkey(prompt: suspend (PasskeyRequest) -> String?) { calls += "passkey" }
    override fun startOver() { calls += "startOver" }
    override fun clearError() {}
}

private val me = Me(
    member = Me.Member(uid = "m1", displayName = "Pat Lee", role = "learner"),
    tenant = Me.Tenant("acme", "Acme Foods"),
)

// Robolectric runs these on the JVM in CI (no emulator). The qualifiers pick a window: a
// phone, and an open Galaxy Z Fold / tablet, so both layouts are checked.
@RunWith(RobolectricTestRunner::class)
class ScreensTest {
    @get:Rule
    val compose = createComposeRule()

    private fun signIn(state: SignInState = SignInState.SignedOut, device: DeviceTenant? = null, error: String? = null): FakeActions {
        val actions = FakeActions()
        compose.setContent {
            ForgeTheme(dark = false) { SignInRoot(state, device, busy = false, error = error, lastTenant = "acme", actions = actions) }
        }
        return actions
    }

    @Test
    @Config(qualifiers = "w411dp-h891dp")
    fun `phone starts with passkey and email code`() {
        val actions = signIn()
        compose.onNodeWithText("Sign in with fingerprint or face").assertIsDisplayed()
        compose.onNodeWithText("Email me a code").assertIsNotEnabled()
        compose.onNodeWithText("Work email").performTextInput("pat@acme.com")
        compose.onNodeWithText("Email me a code").assertIsEnabled().performClick()
        assertEquals(listOf("sendCode pat@acme.com"), actions.calls)
        // A phone is personal: no shared-tablet link.
        compose.onNodeWithText("Set up a shared tablet").assertDoesNotExist()
    }

    @Test
    @Config(qualifiers = "w411dp-h891dp")
    fun `password sign-in uses the remembered organization`() {
        val actions = signIn()
        compose.onNodeWithText("Use my password instead").performClick()
        compose.onNodeWithText("Work email").performTextInput("pat@acme.com")
        compose.onNodeWithText("Password").performTextInput("pw-12345")
        compose.onNode(hasText("Sign in") and hasClickAction()).performClick()
        assertEquals(listOf("signIn pat@acme.com acme"), actions.calls)
    }

    @Test
    @Config(qualifiers = "w411dp-h891dp")
    fun `the server's error is shown`() {
        signIn(error = "That email and password don't match.")
        compose.onNodeWithText("That email and password don't match.").assertIsDisplayed()
    }

    @Test
    @Config(qualifiers = "w411dp-h891dp")
    fun `six digits of the email code sign in by themselves`() {
        val actions = signIn(SignInState.CodeSent("pat@acme.com"))
        compose.onNodeWithText("We emailed a 6-digit code to pat@acme.com.").assertIsDisplayed()
        compose.onNodeWithText("6-digit code").performTextInput("123 456")
        compose.waitForIdle()
        assertEquals("verifyCode 123456", actions.calls.first())
    }

    @Test
    @Config(qualifiers = "w411dp-h891dp")
    fun `choosing an organization`() {
        val actions = signIn(SignInState.ChoosingTenant("t1", listOf(EmailVerifyAnswer.TenantChoice("lake", "Lakewood"))))
        compose.onNodeWithText("Lakewood").performClick()
        assertEquals(listOf("choose lake"), actions.calls)
    }

    @Test
    @Config(qualifiers = "w884dp-h832dp")
    fun `tablet offers shared setup and takes a Tenant ID`() {
        val actions = signIn()
        compose.onNodeWithText("Set up a shared tablet").performClick()
        compose.onNodeWithText("Tenant ID").performTextInput("123456")
        compose.onNodeWithText("Continue").performClick()
        assertEquals(listOf("setUp 123456"), actions.calls)
    }

    @Test
    @Config(qualifiers = "w884dp-h832dp")
    fun `shared tablet signs in with username and PIN`() {
        val actions = signIn(device = DeviceTenant("acme", "Acme Foods", "123456"))
        compose.onNodeWithText("Acme Foods. Use your username and PIN.").assertIsDisplayed()
        compose.onNodeWithText("Username").performTextInput("pat")
        compose.onNodeWithText("PIN").performTextInput("4321")
        compose.onNode(hasText("Sign in") and hasClickAction()).performClick()
        assertEquals(listOf("pin pat"), actions.calls)
    }

    @Test
    @Config(qualifiers = "es-w411dp-h891dp")
    fun `spanish sign-in`() {
        signIn()
        compose.onNodeWithText("Iniciar sesión con huella o rostro").assertIsDisplayed()
    }

    private fun shell(home: HomeData, update: AppUpdateStatus = AppUpdateStatus.Current) {
        // These check Home and the sections, so skip the launch intro and the first-run
        // tour (SupportScreensTest covers the tour).
        IntroGate.played = true
        TourSeen.set(ApplicationProvider.getApplicationContext(), me.member.uid)
        compose.setContent {
            ForgeTheme(dark = false) {
                // No server: the API points at a dead address, so screens behave as offline.
                val env = LearnEnv(
                    learn = LearnApi(ApiClient("http://127.0.0.1:1/", store = MemoryTokenStore(null))),
                    library = null, assets = null, sharedDevice = false, webOrigin = null,
                )
                CompositionLocalProvider(LocalLearn provides env) {
                    LearnerShell(me, home, update, "Faster sign-in.", "0.2.0", onRefresh = {}, onOpenStore = {}, onSignOut = {}, onAvatarChanged = {})
                }
            }
        }
    }

    private val forklift = MyEnrollment(
        id = "e1", courseId = "c1", progressPct = 40, dueAt = "2027-01-15", lastActivityAt = "2026-12-16T10:00:00Z",
        course = MyEnrollment.CourseRef("c1", "Forklift Operator"),
        nextLesson = MyEnrollment.NextLesson("l2", "Pre-shift inspection", estimatedMinutes = 6),
    )

    @Test
    @Config(qualifiers = "w411dp-h891dp")
    fun `home on a phone shows continue, score and due soon`() {
        shell(HomeData(listOf(forklift), ScoreCard(level = 3, totalXp = 420, streakDays = 4, strip = List(14) { it > 9 }), loaded = true))
        // Once in "pick up where you left off" and once in "due soon".
        compose.onAllNodesWithText("Forklift Operator").assertCountEquals(2)
        compose.onNodeWithText("Next: Pre-shift inspection · 6 min").assertIsDisplayed()
        compose.onNodeWithText("Level 3").assertExists()
        compose.onNodeWithText("Due soon").assertExists()
    }

    @Test
    @Config(qualifiers = "w884dp-h832dp")
    fun `home on an open foldable offers the update and switches sections`() {
        shell(HomeData(emptyList(), null, loaded = true), AppUpdateStatus.Available("0.3.0"))
        compose.onNodeWithText("Version 0.3.0 of Forge is ready").assertIsDisplayed()
        compose.onNodeWithText("You're all caught up. New training your company assigns shows up here.").assertIsDisplayed()
        compose.onNodeWithText("Account").performClick()
        compose.onNodeWithText("Signed in as Pat Lee").assertIsDisplayed()
        compose.onNodeWithText("Profile picture").assertExists()
        // Further down the scrolling Account page, under the picture picker.
        compose.onNodeWithText("Forge Immersive 0.2.0").performScrollTo().assertIsDisplayed()
    }

    @Test
    @Config(qualifiers = "w1280dp-h720dp")
    fun `a DeX or Chromebook window gets the side rail, Messages and Help`() {
        shell(HomeData(emptyList(), null, loaded = true))
        // The bell sits by the greeting; Help is on Account.
        compose.onNodeWithContentDescription("Messages").assertIsDisplayed()
        compose.onNodeWithText("Account").performClick()
        compose.onNodeWithText("Help and support").performScrollTo().assertIsDisplayed()
    }

    @Test
    @Config(qualifiers = "es-w411dp-h891dp")
    fun `the Spanish phone shows Help in Spanish`() {
        shell(HomeData(emptyList(), null, loaded = true))
        compose.onNodeWithContentDescription("Mensajes").assertIsDisplayed()
        compose.onNodeWithText("Cuenta").performClick()
        compose.onNodeWithText("Ayuda y soporte").performScrollTo().assertIsDisplayed()
    }
}
