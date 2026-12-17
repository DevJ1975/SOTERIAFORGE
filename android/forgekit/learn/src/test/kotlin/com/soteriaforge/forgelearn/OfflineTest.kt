package com.soteriaforge.forgelearn

import com.soteriaforge.forgeapi.ApiClient
import com.soteriaforge.forgeapi.Tokens
import com.soteriaforge.forgeauth.MemoryTokenStore
import kotlinx.coroutines.runBlocking
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import java.io.File

// Saved lessons, the offline outbox and stored files, against a fake server. These are the
// paths where a bug loses someone's progress, so each rule gets its own test.
class OfflineTest {
    @TempDir lateinit var root: File

    private fun json(body: String, code: Int = 200) =
        MockResponse.Builder().code(code).addHeader("Content-Type", "application/json").body(body).build()

    private fun api(server: MockWebServer) = LearnApi(ApiClient(server.url("/").toString(), store = MemoryTokenStore(Tokens("a", "r"))))

    @Test
    fun `each member has their own outbox, and a completion is queued once`() = runBlocking {
        val ana = OfflineLibrary(root, "acme", "ana")
        val ben = OfflineLibrary(root, "acme", "ben")
        ana.enqueueCompletion("l1")
        ana.enqueueCompletion("l1")
        ana.enqueueCompletion("l2")
        assertEquals(listOf("l1", "l2"), ana.pending().map { it.lessonId })
        assertTrue(ben.pending().isEmpty(), "the next person on a shared tablet never sends Ana's progress")
    }

    @Test
    fun `flush sends in order, drops refusals and stops when offline`() = runBlocking {
        MockWebServer().use { server ->
            server.start()
            val lib = OfflineLibrary(root, "acme", "ana")
            listOf("l1", "l2", "l3", "l4").forEach { lib.enqueueCompletion(it) }
            server.enqueue(json("""{"progressPct":50}"""))
            server.enqueue(json("""{"detail":"lesson removed"}""", 404))
            server.enqueue(json("""{"detail":"busy"}""", 503))
            val report = lib.flush(api(server))
            assertEquals(OfflineLibrary.FlushReport(sent = 1, dropped = 1, remaining = 2), report)
            assertEquals(listOf("l3", "l4"), lib.pending().map { it.lessonId })
            assertEquals("/api/lessons/l1/complete", server.takeRequest().target)
        }
    }

    @Test
    fun `sign-out keeps unsent progress but forgets the course list`() = runBlocking {
        val lib = OfflineLibrary(root, "acme", "ana")
        lib.save(listOf(MyEnrollment(id = "e", courseId = "c", course = MyEnrollment.CourseRef("c", "C"))))
        lib.enqueueCompletion("l1")
        lib.forgetMember()
        assertEquals(null, lib.enrollments())
        assertEquals(1, OfflineLibrary(root, "acme", "ana").pending().size)
    }

    @Test
    fun `no member means nothing can be queued`() = runBlocking {
        val lib = OfflineLibrary(root, "acme", null)
        assertTrue(runCatching { lib.enqueueCompletion("l1") }.isFailure)
        assertEquals(OfflineLibrary.FlushReport(), lib.flush(LearnApi(ApiClient("http://localhost/", store = MemoryTokenStore(null)))))
    }

    @Test
    fun `unsafe ids never become paths`() {
        assertEquals("etcpasswd", OfflineLibrary.safeName("../../etc/passwd"))
        assertEquals(null, OfflineLibrary.safeName("../"))
    }

    @Test
    fun `downloading a course saves decks, pages and their files`() = runBlocking {
        MockWebServer().use { server ->
            server.start()
            val pic = "11111111-2222-3333-4444-555555555555"
            val course = CourseOutline(
                id = "c1", title = "Forklift", availableOffline = true,
                modules = listOf(
                    CourseOutline.Module(
                        "m", "M",
                        listOf(
                            CourseOutline.LessonSummary(id = "l1", title = "Slides", contentType = "slides"),
                            CourseOutline.LessonSummary(id = "l2", title = "Vimeo", contentType = "video"),
                        ),
                    ),
                ),
            )
            server.enqueue(json("""{"lessonId":"l1","version":1,"deck":{"format":1,"slides":[{"id":"s","title":"S","blocks":[{"type":"picture","id":"p","assetRef":"asset:$pic"}]}]}}"""))
            server.enqueue(json("""{"id":"l1","courseId":"c1","title":"Slides","contentType":"slides"}"""))
            server.enqueue(MockResponse.Builder().code(200).body("JPEGBYTES").build())
            server.enqueue(json("""{"id":"l2","courseId":"c1","title":"Vimeo","contentType":"video","externalUrl":"https://vimeo.com/1"}"""))
            val learn = api(server)
            val lib = OfflineLibrary(root, "acme", "ana")
            val assets = AssetStore(root, "acme", learn)
            assertEquals(1, lib.download(course, learn, assets), "a Vimeo link can't be kept offline")
            assertEquals(setOf("l1"), lib.savedLessonIds())
            assertTrue(assets.isSaved("asset:$pic"))
            assertTrue(assets.url("asset:$pic")!!.startsWith("file:"))
            assertEquals(9, assets.savedBytes())
            assertEquals("Forklift", lib.course("c1")?.title)
        }
    }

    @Test
    fun `a course the author keeps online is not downloaded`() = runBlocking {
        val lib = OfflineLibrary(root, "acme", "ana")
        val learn = LearnApi(ApiClient("http://localhost/", store = MemoryTokenStore(null)))
        assertTrue(runCatching { lib.download(CourseOutline("c", "C"), learn, AssetStore(root, "acme", learn)) }.isFailure)
    }

    @Test
    fun `signed links are reused until a minute before they expire`() = runBlocking {
        MockWebServer().use { server ->
            server.start()
            var now = 0L
            val id = "11111111-2222-3333-4444-555555555555"
            server.enqueue(json("""{"url":"https://files/one","expiresIn":300}"""))
            server.enqueue(json("""{"url":"https://files/two","expiresIn":300}"""))
            val assets = AssetStore(root, "acme", api(server)) { now }
            assertEquals("https://files/one", assets.url("asset:$id"))
            now = 200_000
            assertEquals("https://files/one", assets.url("asset:$id"))
            now = 241_000
            assertEquals("https://files/two", assets.url("asset:$id"))
            assertEquals(2, server.requestCount)
            assertEquals(null, assets.url("https://not-ours"))
            assertFalse(assets.isSaved("asset:$id"))
        }
    }
}
