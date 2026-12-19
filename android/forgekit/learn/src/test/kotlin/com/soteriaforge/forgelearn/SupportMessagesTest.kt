package com.soteriaforge.forgelearn

import com.soteriaforge.forgeapi.ApiClient
import com.soteriaforge.forgeapi.Tokens
import com.soteriaforge.forgeauth.MemoryTokenStore
import kotlinx.coroutines.runBlocking
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import org.junit.jupiter.api.AfterEach
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.BeforeEach
import org.junit.jupiter.api.Test

// Phase 5: messages, push registration, links from notifications, support tickets and
// problem reports, against a fake server that answers like backend/apps/notify and
// backend/apps/support.
class SupportMessagesTest {
    private lateinit var server: MockWebServer
    private lateinit var api: LearnApi

    @BeforeEach
    fun start() {
        server = MockWebServer()
        server.start()
        api = LearnApi(ApiClient(server.url("/").toString(), tenant = "acme", store = MemoryTokenStore(Tokens("a", "r"))))
    }

    @AfterEach
    fun stop() = server.close()

    private fun json(body: String, code: Int = 200) =
        MockResponse.Builder().code(code).addHeader("Content-Type", "application/json").body(body).build()

    private fun ticket(number: String, status: String, last: String) =
        """{"id":"$number","number":"$number","subject":"s","category":"app","categoryLabel":"App",
           "priority":"normal","status":"$status","statusLabel":"$status","createdAt":"2026-12-01T00:00:00Z",
           "lastActivityAt":"$last","unread":false}"""

    private class MapStorage : ReadMessages.Storage {
        val map = mutableMapOf<String, String>()
        override fun get(key: String) = map[key]
        override fun set(key: String, value: String) {
            map[key] = value
        }
    }

    private fun message(id: String) = Announcement(id, "t", "b", createdAt = "2026-12-18T00:00:00Z")

    @Test
    fun `messages load newest first as the server sends them`() = runBlocking {
        server.enqueue(json("""{"announcements":[{"id":"a2","title":"Site closed Friday","body":"b","link":"",
            "fromForge":false,"audience":"everyone","createdAt":"2026-12-18T10:00:00Z"},
            {"id":"a1","title":"New app","body":"b","link":"https://play.google.com","fromForge":true,
            "audience":"everyone","createdAt":"2026-12-17T10:00:00Z","extra":"ignored"}]}"""))
        val inbox = api.announcements()
        assertEquals(listOf("a2", "a1"), inbox.map { it.id })
        assertTrue(inbox[1].fromForge)
        assertEquals("/api/announcements", server.takeRequest().target)
    }

    @Test
    fun `reads are kept per person and only for messages still in the inbox`() {
        val storage = MapStorage()
        val ann = ReadMessages("ann", storage)
        val inbox = listOf(message("a"), message("b"), message("c"))
        assertEquals(3, ann.unread(inbox))
        ann.markRead(listOf("a", "gone"), inbox)
        assertEquals(setOf("a"), ann.ids)
        assertEquals(2, ann.unread(inbox))
        // Someone else on the same shared tablet starts with nothing read.
        assertEquals(3, ReadMessages("bo", storage).unread(inbox))
        // "a" was taken down: it drops out of the kept list next time.
        ann.markRead(listOf("b"), listOf(message("b"), message("c")))
        assertEquals(setOf("b"), ann.ids)
    }

    @Test
    fun `links from notifications go to the right place`() {
        assertEquals(AppLink.Training("C1"), AppLink.parse("forgeimmersive://training?course=C1"))
        assertEquals(AppLink.Training(null), AppLink.parse("forgeimmersive://training"))
        assertEquals(AppLink.Messages("m 1"), AppLink.parse("forgeimmersive://messages?id=m%201"))
        val join = AppLink.parse("forgeimmersive://join?code=ABC123&tenant=acme")
        assertEquals(AppLink.Join("forgeimmersive://join?code=ABC123&tenant=acme"), join)
        assertNull(AppLink.parse("https://example.com/training"))
        assertNull(AppLink.parse("forgeimmersive://somewhere-new"), "a newer server's link is ignored, not a crash")
        assertNull(AppLink.parse(null))
    }

    @Test
    fun `the push token goes up as an Android device and comes down at sign-out`() = runBlocking {
        server.enqueue(MockResponse.Builder().code(204).build())
        server.enqueue(MockResponse.Builder().code(204).build())
        api.registerPush("fcm:Token_AbC", "com.soteriaforge.learner")
        val up = server.takeRequest()
        assertEquals("POST", up.method)
        assertEquals("/api/notify/devices", up.target)
        assertEquals("""{"token":"fcm:Token_AbC","bundleId":"com.soteriaforge.learner","platform":"android"}""", up.body!!.utf8())
        api.unregisterPush("fcm:Token_AbC")
        val down = server.takeRequest()
        assertEquals("DELETE", down.method)
        assertEquals("""{"token":"fcm:Token_AbC"}""", down.body!!.utf8())
    }

    @Test
    fun `a ticket names the phone it came from`() = runBlocking {
        server.enqueue(json(ticket("ACME-0007", "open", "2026-12-18T00:00:00Z"), 201))
        val opened = api.openTicket("Can't sign in", "It says wrong PIN", "account", "normal", device = "Forge Immersive Android 0.5.0 (5); Android 16; Galaxy Tab A9")
        assertEquals("ACME-0007", opened.number)
        val sent = server.takeRequest()
        assertEquals("Forge Immersive Android 0.5.0 (5); Android 16; Galaxy Tab A9", sent.headers["User-Agent"])
        assertEquals("""{"subject":"Can't sign in","body":"It says wrong PIN","category":"account","priority":"normal"}""", sent.body!!.utf8())
    }

    @Test
    fun `a problem report says where the learner was and leaves out what it doesn't know`() = runBlocking {
        server.enqueue(json(ticket("ACME-0008", "open", "2026-12-18T00:00:00Z"), 201))
        api.reportProblem(ProblemReason.Media, "  no sound ", blocking = true, ProblemContext(courseId = "C", lessonId = "L", slide = 3, appVersion = "0.5.0 (5)"))
        val sent = server.takeRequest()
        assertEquals("/api/support/problems", sent.target)
        assertEquals(
            """{"reason":"media","note":"no sound","blocking":true,"context":{"app":"android","courseId":"C","lessonId":"L","slide":3,"appVersion":"0.5.0 (5)"}}""",
            sent.body!!.utf8(),
        )
    }

    @Test
    fun `replies and the ticket list order`() = runBlocking {
        server.enqueue(json("""{"tickets":[${ticket("A-1", "closed", "2026-12-18T09:00:00Z")},${ticket("A-2", "open", "2026-12-10T00:00:00Z")},
            ${ticket("A-3", "waiting", "2026-12-01T00:00:00Z")},${ticket("A-4", "in_progress", "2026-12-17T00:00:00Z")}]}"""))
        assertEquals(listOf("A-3", "A-4", "A-2", "A-1"), api.myTickets().forList().map { it.number })
        server.takeRequest()
        server.enqueue(json("""{"ticket":${ticket("A-2", "closed", "2026-12-18T10:00:00Z")}}"""))
        assertTrue(api.reply("A-2", "", status = "closed").isDone)
        assertEquals("""{"body":"","status":"closed"}""", server.takeRequest().body!!.utf8())
    }

    @Test
    fun `options carry the problem reasons the sheet shows`() = runBlocking {
        server.enqueue(json("""{"categories":[{"value":"app","label":"Using the app"}],"priorities":[{"value":"normal","label":"Normal"}],
            "reasons":[{"value":"wrong_answer","label":"The answer is wrong"},{"value":"words","label":"Words"},{"value":"media","label":"m"},
            {"value":"stuck","label":"s"},{"value":"broken","label":"b"},{"value":"other","label":"o"}]}"""))
        val options = api.supportOptions()
        assertEquals(ProblemReason.entries.map { it.apiValue }, options.reasons.map { it.value }, "the app's picture buttons match the server's list")
    }
}
