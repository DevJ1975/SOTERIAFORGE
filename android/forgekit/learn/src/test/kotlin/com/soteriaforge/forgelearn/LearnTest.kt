package com.soteriaforge.forgelearn

import com.soteriaforge.forgeapi.ApiClient
import com.soteriaforge.forgeapi.AppVersionInfo
import com.soteriaforge.forgeauth.MemoryTokenStore
import com.soteriaforge.forgeapi.Tokens
import kotlinx.coroutines.runBlocking
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Test

class LearnTest {
    private fun enrollment(id: String, done: Boolean = false, due: String? = null, last: String? = null, created: String? = null, next: Boolean = true) =
        MyEnrollment(
            id = id, courseId = "c$id", completedAt = if (done) "2026-12-01" else null, dueAt = due,
            lastActivityAt = last, createdAt = created, course = MyEnrollment.CourseRef("c$id", "Course $id"),
            nextLesson = if (next) MyEnrollment.NextLesson("l$id", "Lesson $id") else null,
        )

    @Test
    fun `continue picks the most recent unfinished course`() {
        val list = listOf(
            enrollment("1", last = "2026-12-10T09:00:00Z"),
            enrollment("2", last = "2026-12-12T09:00:00Z"),
            enrollment("3", done = true, last = "2026-12-15T09:00:00Z"),
        )
        assertEquals("2", list.continueCourse()?.id)
    }

    @Test
    fun `never-touched courses count from when they were enrolled, and need a next lesson`() {
        val list = listOf(enrollment("a", created = "2026-11-01"), enrollment("b", created = "2026-12-01"))
        assertEquals("b", list.continueCourse()?.id)
        assertNull(listOf(enrollment("a", done = true), enrollment("b", next = false)).continueCourse())
    }

    @Test
    fun `due soon is unfinished courses with a date, soonest first`() {
        val list = listOf(
            enrollment("a", due = "2027-03-01"),
            enrollment("b", due = "2027-01-01"),
            enrollment("c"),
            enrollment("d", done = true, due = "2026-12-01"),
        )
        assertEquals(listOf("b", "a"), list.dueSoon().map { it.id })
    }

    @Test
    fun `versions compare number by number`() {
        assertEquals(-1, AppVersion.compare("1.9", "1.10").coerceIn(-1, 1))
        assertEquals(0, AppVersion.compare("1.2", "1.2.0"))
        assertEquals(0, AppVersion.compare("1.2.0-beta", "1.2.0"))
        assertEquals(1, AppVersion.compare("2.0.0", "1.99.99").coerceIn(-1, 1))
    }

    @Test
    fun `update status`() {
        val info = AppVersionInfo(latestVersion = "0.3.0", minimumVersion = "0.2.0")
        assertEquals(AppUpdateStatus.Required, info.status("0.1.0"))
        assertEquals(AppUpdateStatus.Available("0.3.0"), info.status("0.2.5"))
        assertEquals(AppUpdateStatus.Current, info.status("0.3.0"))
        assertEquals(AppUpdateStatus.Current, AppVersionInfo().status("0.1.0"))
    }

    @Test
    fun `level bar never overflows`() {
        assertEquals(0.5f, ScoreCard(xpIntoLevel = 50, xpToNext = 100).levelFraction)
        assertEquals(1f, ScoreCard(xpIntoLevel = 150, xpToNext = 100).levelFraction)
        assertEquals(0f, ScoreCard(xpToNext = 0).levelFraction)
    }

    @Test
    fun `endpoints decode the server's answers`() = runBlocking {
        MockWebServer().use { server ->
            server.start()
            fun json(body: String) = MockResponse.Builder().code(200).addHeader("Content-Type", "application/json").body(body).build()
            server.enqueue(json("""[{"id":"e1","courseId":"c1","progressPct":40,"course":{"id":"c1","title":"Forklift"},"nextLesson":{"id":"l2","title":"Pre-shift check","estimatedMinutes":6},"extra":"ignored"}]"""))
            server.enqueue(json("""{"totalXp":120,"todayXp":10,"level":2,"xpIntoLevel":20,"xpToNext":100,"streakDays":3,"strip":[false,true]}"""))
            server.enqueue(json("""{"latestVersion":"0.2.0"}"""))
            val store = MemoryTokenStore(Tokens("a", "r"))
            val learn = LearnApi(ApiClient(server.url("/").toString(), store = store))
            val list = learn.enrollments()
            assertEquals("Pre-shift check", list.single().nextLesson?.title)
            assertEquals("/api/enrollments/me", server.takeRequest().target)
            assertEquals(3, learn.scoreCard().streakDays)
            assertEquals("0.2.0", learn.appVersion().latestVersion)
            server.takeRequest()
            val version = server.takeRequest()
            assertEquals("/api/app/android", version.target)
            assertNull(version.headers["Authorization"], "update check is asked before sign-in")
        }
    }
}
