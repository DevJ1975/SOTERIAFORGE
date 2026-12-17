package com.soteriaforge.forgelearn

import com.soteriaforge.forgeapi.ApiClient
import com.soteriaforge.forgeapi.Tokens
import com.soteriaforge.forgeapi.forgeJson
import com.soteriaforge.forgeauth.MemoryTokenStore
import kotlinx.coroutines.runBlocking
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import java.io.File

// Opening and finishing a lesson, online and off: the lesson screen trusts these rules.
class LessonSessionTest {
    @TempDir lateinit var root: File

    private fun json(body: String, code: Int = 200) =
        MockResponse.Builder().code(code).addHeader("Content-Type", "application/json").body(body).build()

    private val detailJson = """{"id":"l1","courseId":"c1","title":"Walkaround","contentType":"slides"}"""
    private val publishedJson = """{"lessonId":"l1","version":1,"deck":{"format":1,"slides":[{"id":"s","title":"S","blocks":[]}]}}"""

    private fun learn(server: MockWebServer) = LearnApi(ApiClient(server.url("/").toString(), store = MemoryTokenStore(Tokens("a", "r"))))

    @Test
    fun `online load brings the page and its slides`() = runBlocking {
        MockWebServer().use { server ->
            server.start()
            server.enqueue(json(detailJson))
            server.enqueue(json(publishedJson))
            val session = LessonSession(learn(server), OfflineLibrary(root, "acme", "ana"), "l1")
            session.load()
            val s = session.state.value
            assertEquals("Walkaround", s.detail?.title)
            assertEquals(1, s.published?.slideDeck?.slides?.size)
            assertFalse(s.offline)
            assertFalse(s.showsMarkComplete, "slides finish on the last slide")
        }
    }

    @Test
    fun `offline load uses the saved copy, or says it isn't saved`() = runBlocking {
        val lib = OfflineLibrary(root, "acme", "ana")
        // A dead address: every call fails the way no signal does.
        val api = LearnApi(ApiClient("http://127.0.0.1:1/", store = MemoryTokenStore(Tokens("a", "r"))))
        val missing = LessonSession(api, lib, "l1").apply { load() }.state.value
        assertEquals(LessonSession.OFFLINE_NOT_SAVED, missing.error)

        lib.save(forgeJson.decodeFromString(LessonDetail.serializer(), detailJson))
        lib.save(PublishedLesson.parse(publishedJson))
        val saved = LessonSession(api, lib, "l1").apply { load() }.state.value
        assertTrue(saved.offline)
        assertNull(saved.error)
        assertEquals("l1", saved.published?.lessonId)
    }

    @Test
    fun `finishing offline queues the completion`() = runBlocking {
        MockWebServer().use { server ->
            server.start()
            server.enqueue(json("""{"id":"l1","courseId":"c1","title":"Link","contentType":"link"}"""))
            val lib = OfflineLibrary(root, "acme", "ana")
            val session = LessonSession(learn(server), lib, "l1")
            session.load()
            assertTrue(session.state.value.showsMarkComplete)
            server.close() // the signal drops before the learner taps the button
            session.complete()
            assertTrue(session.state.value.queued)
            assertTrue(session.state.value.isDone)
            assertFalse(session.state.value.showsMarkComplete)
            assertEquals(listOf("l1"), lib.pending().map { it.lessonId })
        }
    }

    @Test
    fun `a first completion shows its award, a refusal shows why`() = runBlocking {
        MockWebServer().use { server ->
            server.start()
            server.enqueue(json("""{"progressPct":100,"completed":true,"firstCompletion":true,"award":{"awarded":20,"totalXp":220,"level":3}}"""))
            server.enqueue(json("""{"detail":"Finish the video first."}""", 400))
            val session = LessonSession(learn(server), null, "l1")
            session.complete()
            assertEquals(20, session.state.value.award?.awarded)
            session.dismissAward()
            assertNull(session.state.value.award)
            val second = LessonSession(learn(server), null, "l1").apply { complete() }.state.value
            assertEquals("Finish the video first.", second.completeError)
            assertFalse(second.completing)
        }
    }

    @Test
    fun `only an unanswered slide question holds Next`() {
        val deck = SlideDeck.parse(
            """{"format":1,"slides":[
                {"id":"a","title":"A","blocks":[{"type":"acknowledge","id":"ok","text":"I understand"},
                  {"type":"video","id":"v","url":"https://vimeo.com/1","mustFinish":true},
                  {"type":"question","id":"q","prompt":"Ready?","choices":[{"id":"y","text":"Yes"}]}]},
                {"id":"b","title":"B","blocks":[{"type":"check","id":"c","questionId":"q1"}]}]}""",
        )!!
        var p = SlideProgress(deck.visibleSlides)
        assertEquals(listOf("q"), p.waitingOn.map { it.id })
        assertEquals(0, p.next().index)
        p = p.solve("q").next()
        assertEquals(1, p.index)
        assertTrue(p.finished, "a check only points at the quiz below")
        assertEquals(0, p.previous().index)
    }
}
