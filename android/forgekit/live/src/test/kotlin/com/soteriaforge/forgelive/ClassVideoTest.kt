package com.soteriaforge.forgelive

import com.soteriaforge.forgeapi.ApiClient
import com.soteriaforge.forgeapi.ApiException
import com.soteriaforge.forgeauth.MemoryTokenStore
import com.soteriaforge.forgeapi.Tokens
import kotlinx.coroutines.runBlocking
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import org.junit.jupiter.api.AfterEach
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertThrows
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.BeforeEach
import org.junit.jupiter.api.Test

// The class video's rules, without a camera: roles from token metadata, tile order,
// what the learner may turn on, and the lobby.
class ClassVideoTest {
    private lateinit var server: MockWebServer
    private lateinit var api: LiveApi

    @BeforeEach
    fun start() {
        server = MockWebServer()
        server.start()
        api = LiveApi(ApiClient(server.url("/").toString(), tenant = "acme", store = MemoryTokenStore(Tokens("a", "r"))))
    }

    @AfterEach
    fun stop() = server.close()

    private fun json(body: String, code: Int = 200) =
        MockResponse.Builder().code(code).addHeader("Content-Type", "application/json").body(body).build()

    @Test
    fun `roles come from token metadata, and unknown metadata is not a learner`() {
        assertEquals(SeatRole.Host, SeatRole.fromMetadata("""{"role":"host"}"""))
        assertTrue(SeatRole.fromMetadata("""{"role":"cohost","x":1}""")!!.isTrainer)
        assertFalse(SeatRole.Learner.isTrainer)
        assertNull(SeatRole.fromMetadata(null), "older servers sent none")
        assertNull(SeatRole.fromMetadata("not json"))
        assertNull(SeatRole.fromMetadata("""{"role":"janitor"}"""))
        assertNull(SeatRole.fromMetadata("""["host"]"""))
    }

    @Test
    fun `rights follow the source names the API sends`() {
        val rights = MediaRights.of(listOf("microphone", "screen_share"))
        assertTrue(rights.microphone)
        assertFalse(rights.camera)
        assertTrue(rights.screen)
        assertEquals(MediaRights.None, MediaRights.of(emptyList()))
    }

    @Test
    fun `a shared screen goes first, then trainers, then the class, and me last`() {
        val me = VideoTile("me", "Ana", trainer = false, screen = false, local = true, hasVideo = true)
        val learnerOff = VideoTile("b", "Bo", trainer = false, screen = false, local = false, hasVideo = false)
        val learnerOn = VideoTile("c", "Cy", trainer = false, screen = false, local = false, hasVideo = true)
        val trainer = VideoTile("t", "Ray", trainer = true, screen = false, local = false, hasVideo = true)
        val screen = VideoTile("t-screen", "Ray", trainer = true, screen = true, local = false, hasVideo = true)
        val order = VideoTiles.ordered(listOf(me, learnerOff, learnerOn, trainer, screen)).map { it.id }
        assertEquals(listOf("t-screen", "t", "c", "b", "me"), order)
    }

    @Test
    fun `the big picture is the shared screen, else the trainer talking`() {
        val a = VideoTile("a", "Ray", trainer = true, screen = false, local = false, hasVideo = true)
        val b = VideoTile("b", "Lee", trainer = true, screen = false, local = false, hasVideo = true, speaking = true)
        assertEquals("b", VideoTiles.spotlight(listOf(a, b))!!.id)
        val share = VideoTile("s", "Ray", trainer = true, screen = true, local = false, hasVideo = true)
        assertEquals("s", VideoTiles.spotlight(listOf(a, b, share))!!.id)
        val me = VideoTile("me", "Ana", trainer = true, screen = false, local = true, hasVideo = true)
        assertNull(VideoTiles.spotlight(listOf(me)), "never your own camera")
    }

    @Test
    fun `the lobby asks again until a trainer lets the learner in`() = runBlocking {
        server.enqueue(json("""{"provider":"livekit","waiting":true,"canScreenShare":false}"""))
        server.enqueue(json("""{"provider":"livekit","waiting":true,"canScreenShare":false}"""))
        server.enqueue(json("""{"provider":"livekit","serverUrl":"wss://v","token":"t","canScreenShare":false,"sessionId":"S"}"""))
        val seen = mutableListOf<Boolean>()
        val join = MediaLobby(api, pollMs = 1).admit("C") { seen += it }
        assertTrue(join.ready)
        assertEquals(listOf(true, true, false), seen)
        assertEquals("/api/engage/classrooms/C/join", server.takeRequest().target)
        assertEquals(3, server.requestCount)
    }

    @Test
    fun `turned away in the lobby comes out as an error`() {
        server.enqueue(json("""{"provider":"livekit","waiting":true,"canScreenShare":false}"""))
        server.enqueue(json("""{"detail":"Not admitted."}""", 403))
        val error = assertThrows(ApiException::class.java) { runBlocking { MediaLobby(api, pollMs = 1).admit("C") } }
        assertEquals(403, error.status)
    }
}
