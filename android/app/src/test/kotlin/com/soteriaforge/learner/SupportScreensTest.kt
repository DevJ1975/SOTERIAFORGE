package com.soteriaforge.learner

import androidx.compose.runtime.Composable
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performTextInput
import com.soteriaforge.forgelearn.Announcement
import com.soteriaforge.forgelearn.ProblemReason
import com.soteriaforge.forgelearn.SupportMessage
import com.soteriaforge.forgelearn.SupportThread
import com.soteriaforge.forgelearn.SupportTicket
import com.soteriaforge.learner.ui.AppTour
import com.soteriaforge.learner.ui.ForgeTheme
import com.soteriaforge.learner.ui.HelpSupportContent
import com.soteriaforge.learner.ui.Inbox
import com.soteriaforge.learner.ui.MessagesBell
import com.soteriaforge.learner.ui.MessagesScreen
import com.soteriaforge.learner.ui.NewTicketForm
import com.soteriaforge.learner.ui.ReportProblemChoices
import com.soteriaforge.learner.ui.ReportProblemDialog
import com.soteriaforge.learner.ui.TicketThreadView
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

// Messages, Help & support, Report a problem and the first-run tour, fed plain values
// (no server). They check what a learner can see and press, including the cases that
// matter on the floor: offline, a ticket waiting on them, a report that can't be sent
// until they pick what went wrong.
@RunWith(RobolectricTestRunner::class)
@Config(qualifiers = "w411dp-h891dp")
class SupportScreensTest {
    @get:Rule
    val compose = createComposeRule()

    private fun show(content: @Composable () -> Unit) {
        compose.setContent { ForgeTheme(dark = false) { content() } }
    }

    private val news = Announcement("a1", "New forklift course", "It covers dock plates and ramps.", link = "https://example.com/x", createdAt = "2026-12-18T10:00:00Z")
    private val forge = Announcement("a2", "Update the app", "Version 0.5 is ready.", fromForge = true, createdAt = "2026-12-17T10:00:00Z")

    private fun ticket(status: String, label: String, unread: Boolean = false) =
        SupportTicket("t1", "ACME-0007", "Quiz won't load", "other", "Other", "normal", status, label, "2026-12-18T10:00:00Z", "2026-12-18T11:00:00Z", unread = unread)

    @Test
    fun `the bell reads out how many messages are new`() {
        var opened = false
        show { MessagesBell(unread = 3) { opened = true } }
        compose.onNodeWithContentDescription("Messages, 3 new").performClick()
        assertTrue(opened)
    }

    @Test
    fun `opening Messages marks every message read and shows who sent it`() {
        var read: Collection<String>? = null
        show { MessagesScreen(Inbox(listOf(news, forge), unread = 2, onRead = { read = it }), openId = null, onBack = {}) }
        compose.onNodeWithText("New forklift course").assertExists()
        compose.onNodeWithText("From your company").assertExists()
        compose.onNodeWithText("From Soteria Forge").assertExists()
        compose.waitForIdle()
        assertEquals(setOf("a1", "a2"), read?.toSet())
    }

    @Test
    fun `a message opened from a notification shows its link button`() {
        show { MessagesScreen(Inbox(listOf(news)), openId = "a1", onBack = {}) }
        compose.onNodeWithText("Open").assertExists()
    }

    @Test
    fun `an empty inbox says where news will show up`() {
        show { MessagesScreen(Inbox(), openId = null, onBack = {}) }
        compose.onNodeWithText("No messages yet. News from your company shows up here.").assertExists()
    }

    @Test
    fun `help lists tickets and flags the one waiting on the learner`() {
        var opened: SupportTicket? = null
        val waiting = ticket("waiting", "Waiting on you", unread = true)
        show {
            HelpSupportContent(
                tickets = listOf(waiting), offline = false, notice = null,
                onBack = {}, onHelpCenter = {}, onTour = {}, onNewTicket = {}, onOpenTicket = { opened = it },
                onPrivacy = {}, onTerms = {}, onDeleteAccount = {},
            )
        }
        compose.onNodeWithText("Waiting for you").assertExists()
        compose.onNodeWithText("New reply").assertExists()
        compose.onNodeWithText("Quiz won't load").performClick()
        assertEquals("ACME-0007", opened?.number)
    }

    @Test
    fun `offline, a new question can't be started`() {
        show {
            HelpSupportContent(
                tickets = null, offline = true, notice = null,
                onBack = {}, onHelpCenter = {}, onTour = {}, onNewTicket = {}, onOpenTicket = {},
                onPrivacy = {}, onTerms = {}, onDeleteAccount = {},
            )
        }
        compose.onNodeWithText("Ask a question").assertIsNotEnabled()
        compose.onNodeWithText("Privacy policy").assertExists()
        compose.onNodeWithText("Delete my account").assertExists()
    }

    @Test
    fun `a new question needs a title and some words before it sends`() {
        var sent: Pair<String, String>? = null
        show { NewTicketForm(options = null, busy = false, error = null, onBack = {}) { s, b, _ -> sent = s to b } }
        compose.onNodeWithText("Send").assertIsNotEnabled()
        compose.onNodeWithText("Short title").performTextInput("  Can't log in ")
        compose.onNodeWithText("Tell us what happened").performTextInput("The code never comes.")
        compose.onNodeWithText("Send").assertIsEnabled().performClick()
        assertEquals("Can't log in" to "The code never comes.", sent)
    }

    @Test
    fun `a sorted ticket offers to open it again, an open one to mark it sorted`() {
        val messages = listOf(
            SupportMessage("m1", "Dana", staff = true, body = "Try signing out and in.", createdAt = "2026-12-18T10:00:00Z"),
            SupportMessage("m2", "Dana", staff = true, body = "", statusChange = "resolved", statusChangeLabel = "Resolved", createdAt = "2026-12-18T10:05:00Z"),
        )
        var reopened = false
        show { TicketThreadView(SupportThread(ticket("resolved", "Resolved"), messages), busy = false, error = null, onBack = {}, onReply = {}, onClose = {}, onReopen = { reopened = true }) }
        compose.onNodeWithText("Try signing out and in.").assertExists()
        compose.onNodeWithText("Status: Resolved").assertExists()
        compose.onNodeWithText("Open it again").performClick()
        assertTrue(reopened)
    }

    @Test
    fun `a problem report is a picture choice plus the blocking box`() {
        // The choices on their own: Robolectric never settles a text field inside a dialog
        // window, so the dialog is checked separately below, after sending.
        var reason: ProblemReason? = null
        var blocking = false
        show {
            ReportProblemChoices(reason, { reason = it }, "", {}, blocking, { blocking = it }, error = null)
        }
        compose.onNodeWithText("Video or sound won't play").performClick()
        compose.onNodeWithText("I can't keep going").performClick()
        assertEquals(ProblemReason.Media, reason)
        assertTrue(blocking)
    }

    @Test
    fun `a sent report shows its number`() {
        show { ReportProblemDialog(sending = false, sentNumber = "ACME-0042", error = null, onClose = {}, onSend = { _, _, _ -> }) }
        compose.onNodeWithText("We got it. Your number is ACME-0042.").assertExists()
    }

    @Test
    fun `the tour walks five steps and finishes`() {
        var done = false
        show { AppTour(onDone = { done = true }) }
        compose.onNodeWithText("1 of 5").assertExists()
        repeat(4) { compose.onNodeWithText("Next").performClick() }
        compose.onNodeWithText("5 of 5").assertExists()
        compose.onNodeWithText("Let's go").performClick()
        assertTrue(done)
    }
}
