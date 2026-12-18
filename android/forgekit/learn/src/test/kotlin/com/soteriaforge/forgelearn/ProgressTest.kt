package com.soteriaforge.forgelearn

import com.soteriaforge.forgeapi.ApiClient
import com.soteriaforge.forgeapi.Tokens
import com.soteriaforge.forgeauth.MemoryTokenStore
import kotlinx.coroutines.runBlocking
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import org.junit.jupiter.api.AfterEach
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.BeforeEach
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import java.io.File

// Phase 3 data: My progress (badges, crew board, certificates), the arcade, profile
// pictures and course versions. The rules are tested here, on the JVM, so the screens
// only have to lay things out.
class ProgressTest {
    private lateinit var server: MockWebServer
    private lateinit var learn: LearnApi

    @BeforeEach
    fun start() {
        server = MockWebServer()
        server.start()
        learn = LearnApi(ApiClient(server.url("/").toString(), tenant = "acme", store = MemoryTokenStore(Tokens("a", "r"))))
    }

    @AfterEach
    fun stop() = server.close()

    private fun json(body: String, code: Int = 200) =
        MockResponse.Builder().code(code).addHeader("Content-Type", "application/json").body(body).build()

    // ---- My progress --------------------------------------------------------------

    @Test
    fun `badges decode, and only awarded ones count as earned`() = runBlocking {
        server.enqueue(
            json(
                """[{"id":"b1","key":"recruit","name":"Recruit","description":"First lesson","icon":"badge-recruit","kind":"mission","state":"earned","earnedAt":"2026-12-01T10:00:00Z","awardId":"a1"},
                    {"id":"b2","key":"forklift","name":"Forklift operator","kind":"credential","state":"progress","progress":{"current":3,"target":4}},
                    {"id":"b3","key":"x","name":"Locked","state":"locked","newField":true}]""",
            ),
        )
        val badges = learn.badges()
        assertEquals("/api/me/badges", server.takeRequest().target)
        assertTrue(badges[0].isEarned)
        assertFalse(badges[1].isEarned, "progress alone isn't an award")
        assertTrue(badges[1].isCredential)
        assertEquals(0.75f, badges[1].progress!!.fraction)
        assertEquals(listOf("b2"), badges.almostThere().map { it.id }, "only unearned badges with progress")
    }

    @Test
    fun `almost there puts the nearest badge first`() {
        fun badge(id: String, current: Int) = Badge(id = id, key = id, name = id, progress = Badge.Progress(current, 10))
        val list = listOf(badge("a", 2), badge("b", 9), badge("c", 5), badge("d", 1), badge("e", 7))
        assertEquals(listOf("b", "e", "c", "a"), list.almostThere().map { it.id })
        assertEquals(0f, Badge.Progress(3, 0).fraction, "a target of 0 shows an empty bar")
    }

    @Test
    fun `crew board asks for the chosen period`() = runBlocking {
        server.enqueue(json("""{"period":"allTime","scoring":"Average XP per member","crews":[{"rank":1,"crewId":"c1","name":"Night shift","score":812.4,"memberCount":6,"mine":true}]}"""))
        val board = learn.crewBoard(CrewBoardPeriod.AllTime)
        assertEquals("/api/leaderboard/crews?period=allTime", server.takeRequest().target)
        assertTrue(board.crews.single().mine)
    }

    @Test
    fun `credential and certificate`(@TempDir dir: File) = runBlocking {
        server.enqueue(json("""{"jwt":"eyJ.a.b","verifyUrl":"https://soteriaforge.online/verify/x"}"""))
        assertEquals("eyJ.a.b", learn.credential("b1").jwt)
        assertEquals("/api/me/badges/b1/credential", server.takeRequest().target)

        server.enqueue(MockResponse.Builder().code(200).addHeader("Content-Type", "application/pdf").body("%PDF-1.7 test").build())
        val pdf = dir.resolve("cert.pdf")
        learn.saveCertificate("e1", pdf)
        assertEquals("/api/reports/certificates/e1", server.takeRequest().target)
        assertEquals("%PDF-1.7 test", pdf.readText())
    }

    @Test
    fun `finished courses come newest first`() {
        fun e(id: String, done: String?) = MyEnrollment(id = id, courseId = id, completedAt = done, course = MyEnrollment.CourseRef(id, id))
        val list = listOf(e("a", "2026-10-01T00:00:00Z"), e("b", null), e("c", "2026-12-01T00:00:00Z"))
        assertEquals(listOf("c", "a"), list.finishedNewestFirst().map { it.id })
    }

    // ---- Arcade -------------------------------------------------------------------

    @Test
    fun `arcade games filter by category and know when they can be played`() = runBlocking {
        server.enqueue(
            json(
                """{"season":"2026-W51","games":[
                  {"key":"fire","title":"Fire extinguisher","category":"general-industry","ranked":true,"daily":true,"lessonId":"l1","courseId":"c1","enrolled":true,"best":{"score":1820,"clean":true,"passed":true,"rankedAttempts":3}},
                  {"key":"fork","title":"Forklift","category":"equipment","ranked":true,"lessonId":"l2","courseId":"c2","enrolled":false}]}""",
            ),
        )
        val games = learn.arcadeGames()
        assertEquals(2, games.inCategory(ArcadeGames.ALL).size)
        assertEquals(listOf("fork"), games.inCategory("equipment").map { it.key })
        assertTrue(games.games[0].canPlay)
        assertFalse(games.games[1].canPlay, "not enrolled: open the course instead")
    }

    @Test
    fun `a place reads as a rank or a band`() {
        assertEquals("#3 of 40", ArcadePlace(rank = 3, of = 40).summary)
        assertEquals("#3", ArcadePlace(rank = 3).summary)
        assertEquals("Top 10%", ArcadePlace(band = "Top 10%").summary)
        assertNull(ArcadePlace().summary)
    }

    @Test
    fun `joining and leaving the boards`() = runBlocking {
        server.enqueue(json("""{"name":"J. Lee","joined":true,"handle":"J. Lee","onBoards":true,"tenantAllowsBoards":true}"""))
        server.enqueue(MockResponse.Builder().code(204).build())
        assertEquals("J. Lee", learn.joinArcade(confirmAdult = true).handle)
        val join = server.takeRequest()
        assertEquals("PUT", join.method)
        assertEquals("""{"confirmAdult":true}""", join.body?.utf8())
        learn.leaveArcade(erase = true)
        val leave = server.takeRequest()
        assertEquals("DELETE", leave.method)
        assertEquals("/api/arcade/me?erase=1", leave.target)
    }

    // ---- Profile pictures ---------------------------------------------------------

    @Test
    fun `presets are read from the member's avatar value`() {
        assertEquals("welder", AvatarPreset.from("preset:welder")?.slug)
        assertEquals("avatar_forklift_operator", AvatarPreset.from("preset:forklift-operator")?.drawableName)
        assertNull(AvatarPreset.from("photo"))
        assertNull(AvatarPreset.from("preset:from-a-newer-server"), "unknown slugs fall back to initials")
        assertNull(AvatarPreset.from(null))
        assertEquals(18, AvatarPreset.all.size)
        assertEquals(AvatarPreset.all.size, AvatarPreset.all.map { it.slug }.toSet().size)
    }

    @Test
    fun `initials`() {
        assertEquals("JL", initialsOf("Jay Lee"))
        assertEquals("MD", initialsOf("  maria  de la  cruz "))
        assertEquals("J", initialsOf("jlee"))
        assertEquals("?", initialsOf(""))
        assertEquals("?", initialsOf(null))
    }

    @Test
    fun `choosing a preset and uploading a photo`() = runBlocking {
        server.enqueue(json("""{"avatar":"preset:miner"}"""))
        server.enqueue(json("""{"avatar":"photo","avatarUrl":"https://cdn.example/p.jpg"}"""))
        assertEquals("preset:miner", learn.choosePreset("miner").avatar)
        val put = server.takeRequest()
        assertEquals("PUT", put.method)
        assertEquals("""{"preset":"miner"}""", put.body?.utf8())

        val state = learn.uploadPhoto(byteArrayOf(1, 2, 3))
        assertEquals("https://cdn.example/p.jpg", state.avatarUrl)
        val upload = server.takeRequest()
        assertEquals("/api/me/avatar/photo", upload.target)
        assertTrue(upload.headers["Content-Type"]!!.startsWith("multipart/form-data; boundary="))
        val body = upload.body!!.utf8()
        assertTrue(body.contains("""name="file"; filename="avatar.jpg""""))
        assertTrue(body.contains("Content-Type: image/jpeg"))
        assertEquals("Bearer a", upload.headers["Authorization"])
        assertEquals("acme", upload.headers["X-Forge-Tenant"])
    }

    // ---- Course versions ----------------------------------------------------------

    private val changelog = listOf(
        CourseRelease("1.2.0", "2026-12-10", "minor", listOf(CourseRelease.Change("Added", listOf("Dock plate check")))),
        CourseRelease("1.1.0", "2026-11-01", "minor"),
        CourseRelease("1.0.0", "2026-10-01", "major"),
    )

    @Test
    fun `versions compare number by number, and odd ones are never older`() {
        assertTrue(CourseVersions.isOlder("1.9.0", "1.10.0"))
        assertFalse(CourseVersions.isOlder("1.2.0", "1.2.0"))
        assertFalse(CourseVersions.isOlder("", "1.0.0"))
        assertFalse(CourseVersions.isOlder("v1", "1.0.0"))
        assertTrue(CourseVersions.isDraft("0.4.0"))
        assertFalse(CourseVersions.isDraft("1.0.0"))
        assertFalse(CourseVersions.isDraft(""))
    }

    @Test
    fun `what's new shows the newest release, or everything since the learner's version`() {
        assertEquals(listOf("1.2.0"), CourseVersions.releasesToShow(changelog).map { it.version })
        assertEquals(listOf("1.2.0"), CourseVersions.releasesToShow(changelog, "1.2.0").map { it.version })
        assertEquals(listOf("1.2.0", "1.1.0"), CourseVersions.releasesToShow(changelog, "1.0.0").map { it.version })
        assertTrue(CourseVersions.releasesToShow(emptyList(), "1.0.0").isEmpty())
        assertEquals("1.0.0", CourseVersions.finishedOlder("1.2.0", "1.0.0"))
        assertNull(CourseVersions.finishedOlder("1.2.0", ""))
    }

    @Test
    fun `the outline carries the version and changelog`() = runBlocking {
        server.enqueue(
            json(
                """{"id":"c1","title":"Dock to Rack","version":"1.2.0","changelog":[{"version":"1.2.0","date":"2026-12-10","kind":"minor","changes":[{"section":"Added","items":["Dock plate check"]}]}],
                   "enrollment":{"progressPct":100,"completedVersion":"1.1.0"},"modules":[]}""",
            ),
        )
        val outline = learn.course("c1")
        assertEquals("1.2.0", outline.version)
        assertEquals("1.1.0", outline.enrollment?.completedVersion)
        assertEquals("Dock plate check", outline.changelog.single().changes.single().items.single())
    }
}
