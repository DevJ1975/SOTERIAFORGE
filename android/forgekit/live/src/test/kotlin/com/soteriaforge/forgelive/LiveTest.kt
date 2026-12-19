package com.soteriaforge.forgelive

import com.soteriaforge.forgeapi.ApiClient
import com.soteriaforge.forgeapi.Tokens
import com.soteriaforge.forgeauth.MemoryTokenStore
import com.soteriaforge.forgecore.Lessons
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.take
import kotlinx.coroutines.flow.toList
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import mockwebserver3.Dispatcher
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import mockwebserver3.RecordedRequest
import org.junit.jupiter.api.AfterEach
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertNotNull
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.BeforeEach
import org.junit.jupiter.api.Test
import java.io.File
import java.util.concurrent.CopyOnWriteArrayList

// Phase 4: a learner in a live class. The fake server plays the Engage API; beats are
// planned by the real Rust core from the forklift demo lesson every other platform's
// tests use, so a plan that draws on Android is the plan the web and iPad draw.
class LiveTest {
    private lateinit var server: MockWebServer
    private lateinit var api: LiveApi
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.Default)

    private val fixtures = File(System.getProperty("forge.fixtures"))
    private val learnerLesson by lazy { Lessons.learnerCopy(fixtures.resolve("forklift-preop.lesson.json").readText()) }

    @BeforeEach
    fun start() {
        server = MockWebServer()
        server.start()
        api = LiveApi(ApiClient(server.url("/").toString(), tenant = "acme", store = MemoryTokenStore(Tokens("a", "r"))))
    }

    @AfterEach
    fun stop() {
        scope.cancel()
        server.close()
    }

    private fun json(body: String, code: Int = 200) =
        MockResponse.Builder().code(code).addHeader("Content-Type", "application/json").body(body).build()

    private fun pointer(scene: String, beat: Int, seq: Int, mode: String = "follow", started: String = "2026-12-18T10:00:00.123456+00:00") =
        """{"lessonId":"L","deckVersionId":"V","deckVersion":3,"sceneId":"$scene","beatIndex":$beat,
            "beatStartedAt":"$started","followMode":"$mode","seq":$seq}"""

    private fun state(version: Int, pointer: String? = null, extra: String = "", status: String = "live") =
        """{"id":"S","classroomId":"C","title":"Forklift pre-op","status":"$status","provider":"livekit",
            "version":$version,"serverTime":"2026-12-18T10:00:05.000000+00:00",
            "me":{"isHost":false,"removed":false,"handRaised":false,"waiting":false,"sources":["microphone"]},
            "pointer":${pointer ?: "null"}$extra,"people":[],"room":{"locked":false}}"""

    private val lessonBody: String get() = """{"lessonId":"L","deckVersionId":"V","deckVersion":3,"full":false,"lesson":$learnerLesson}"""

    // ---- join links --------------------------------------------------------------

    @Test
    fun `join links, scanned QR codes and typed codes all give the code`() {
        assertEquals(JoinLink.Parsed("K7M2QX", "acme"), JoinLink.parse("forgeimmersive://join?code=K7M2QX&tenant=acme"))
        assertEquals(JoinLink.Parsed("K7M2QX", null), JoinLink.parse("forgeimmersive://join?code=k7m2qx"))
        assertEquals(JoinLink.Parsed("K7M2QX", null), JoinLink.parse("  k7m 2qx "), "the big screen shows a space")
        assertEquals(JoinLink.Parsed("K7M2QX", null), JoinLink.parse("K7M-2QX"))
        assertNull(JoinLink.parse("K7M2"), "too short")
        assertNull(JoinLink.parse("forgeimmersive://join?tenant=acme"), "a link without a code")
        assertNull(JoinLink.parse("https://example.com/K7M2QX"))
        assertEquals("forgeimmersive://join?code=K7M2QX&tenant=acme", JoinLink.url("K7M2QX", "acme"))
        assertEquals(JoinLink.parse(JoinLink.url("ABC123", "a b")), JoinLink.Parsed("ABC123", "a b"))
    }

    @Test
    fun `server times keep their microseconds and offset`() {
        assertEquals(1_766_052_000_123L, ServerTime.parse("2025-12-18T10:00:00.123456+00:00"))
        assertEquals(1_766_052_000_000L, ServerTime.parse("2025-12-18T02:00:00-08:00"))
        assertNull(ServerTime.parse("not a time"))
        assertNull(ServerTime.parse(null))
    }

    @Test
    fun `unknown follow modes and games don't break an older app`() {
        assertEquals(FollowMode.EyesUp, FollowMode.of("eyes_up"))
        assertEquals(FollowMode.Follow, FollowMode.of("spotlight"), "a mode from a newer server")
        val game = CrewGameState(id = "g", kind = "hazard_relay", status = "playing")
        assertNull(game.type)
        assertEquals(0.5f, CrewGameState.Tug(position = 0).knot)
        assertEquals(0f, CrewGameState.Tug(position = 100).knot, "the first crew pulls the knot all the way left")
        assertEquals(1f, CrewGameState.Tug(position = -150).knot, "clamped")
    }

    @Test
    fun `the Zoom link goes digits only and escapes the name`() {
        val zoom = ZoomJoin(meetingNumber = "123 4567 890", passcode = "a b", userName = "María José")
        assertEquals("zoomus://zoom.us/join?action=join&confno=1234567890&pwd=a+b&uname=Mar%C3%ADa+Jos%C3%A9", zoom.appUrl())
    }

    // ---- the API -----------------------------------------------------------------

    @Test
    fun `join sends the code and answers decode`() = runBlocking {
        server.enqueue(json("""{"sessionId":"S","classroomId":"C","title":"Forklift","hasLesson":true}"""))
        val answer = api.join("K7M2QX")
        val request = server.takeRequest()
        assertEquals("/api/engage/join", request.target)
        assertEquals("""{"code":"K7M2QX"}""", request.body!!.utf8())
        assertEquals("acme", request.headers["X-Forge-Tenant"])
        assertTrue(answer.hasLesson)

        server.enqueue(json("""{"beatId":"preop-b4","answeredAt":"2026-12-18T10:00:09+00:00","revealed":false,
            "result":{"kind":"hunt","passed":false,"xp":10,"found":["t1"],"missedCount":2,"wrongTaps":1}}"""))
        val result = api.answer("S", BeatAnswerBody.hunt("preop-b4", listOf(Tap(120, 640))))
        assertEquals("""{"beatId":"preop-b4","taps":[{"x":120,"y":640}]}""", server.takeRequest().body!!.utf8(), "only the taps go")
        assertEquals(3, result.result.totalCount, "found 1, missed 2")

        server.enqueue(json("""{"detail":"Not found."}""", 404))
        assertNull(api.myAnswer("S", "preop-b4"), "no answer yet is not an error")
        assertEquals("/api/engage/sessions/S/answers?beatId=preop-b4", server.takeRequest().target)
    }

    @Test
    fun `the lobby answer has no token, and a ready one does`() = runBlocking {
        server.enqueue(json("""{"provider":"livekit","waiting":true,"canScreenShare":false,"sessionId":"S"}"""))
        assertFalse(api.mediaJoin("C").ready)
        server.enqueue(json("""{"provider":"livekit","serverUrl":"wss://video.example","token":"jwt","canScreenShare":false,"sessionId":"S"}"""))
        assertTrue(api.mediaJoin("C").ready)
        server.enqueue(json("""{"provider":"zoom","canScreenShare":false,"sessionId":null}"""))
        assertFalse(api.mediaJoin("C").ready, "Zoom classes join through the Zoom app")
    }

    @Test
    fun `game moves, clue answers and hands go to the right place`() = runBlocking {
        repeat(2) { server.enqueue(json(state(5))) }
        server.enqueue(MockResponse.Builder().code(204).build())
        api.gameMove("S", cell = 7)
        assertEquals("""{"cell":7}""", server.takeRequest().body!!.utf8())
        api.answerClue("S", "o2")
        val clue = server.takeRequest()
        assertEquals("/api/engage/sessions/S/board/answer", clue.target)
        assertEquals("""{"optionId":"o2"}""", clue.body!!.utf8())
        api.hand("S", true)
        assertEquals("""{"raised":true}""", server.takeRequest().body!!.utf8())
    }

    // ---- the event stream ----------------------------------------------------------

    @Test
    fun `events stream with a fresh ticket each time, skipping keepalives`() = runBlocking {
        val tickets = CopyOnWriteArrayList<String>()
        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse = when {
                request.target.endsWith("events-ticket") -> {
                    val n = tickets.size + 1
                    tickets += "t$n"
                    json("""{"ticket":"t$n","path":"/api/engage/events?ticket=t$n","expiresIn":30}""")
                }
                request.target.startsWith("/api/engage/events") -> MockResponse.Builder()
                    .addHeader("Content-Type", "text/event-stream")
                    .body(
                        ": keepalive\n\n" +
                            "event: state\ndata: {\"sessionId\":\"S\",\"version\":${tickets.size}}\n\n" +
                            "event: reconnect\ndata: {}\n\n",
                    )
                    .build()
                else -> json("{}", 404)
            }
        }
        val events = withTimeout(10_000) { api.events("S").take(2).toList() }
        assertEquals(listOf(1, 2), events.map { it.version }, "after a reconnect event it takes a new ticket")
        assertEquals(listOf("t1", "t2"), tickets.take(2))
    }

    @Test
    fun `the stream stops for good when the learner was removed`() = runBlocking {
        server.enqueue(json("""{"detail":"The host removed you from this session."}""", 403))
        val seen = withTimeout(5_000) { api.events("S").toList() }
        assertTrue(seen.isEmpty())
    }

    // ---- following a class -------------------------------------------------------

    /** A server that answers state and lesson, and holds the event stream open. */
    private fun serve(stateBody: () -> String, answers: Map<String, String> = emptyMap()) {
        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                val target = request.target
                answers.entries.firstOrNull { target.contains(it.key) }?.let { return json(it.value) }
                return when {
                    target.endsWith("/state") -> json(stateBody())
                    target.endsWith("/lesson") -> json(lessonBody)
                    target.endsWith("/heartbeat") -> MockResponse.Builder().code(204).build()
                    target.endsWith("events-ticket") -> json("""{"detail":"Not now."}""", 503)
                    else -> json("""{"detail":"Not found."}""", 404)
                }
            }
        }
    }

    @Test
    fun `joining plans the trainer's beat with the Rust core`() = runBlocking {
        serve({ state(4, pointer("preop", 3, seq = 9)) })
        val live = LiveSession("S", api, scope, clock = { ServerTime.parse("2026-12-18T10:00:00+00:00")!! })
        assertTrue(live.start())
        val now = live.snapshot.value
        val plan = now.plan
        assertNotNull(plan)
        plan!!
        assertEquals("preop-b4", plan.beatId)
        assertEquals("hunt", plan.interaction?.type)
        assertEquals("kit:forklift-bay", plan.stage.kitRef)
        assertTrue(plan.visible.none { it.type == "hotspot" && it.label == null }, "hunt targets never reach a learner")
        assertTrue(live.previewPlan("preop", 2)!!.visible.isNotEmpty(), "the inspect beat shows its hotspots")
        assertEquals(FollowMode.Follow, now.mode)
        assertEquals(6, now.outline!!.playable.size)
        assertEquals(5_000L, now.clockOffsetMs, "the server is five seconds ahead of this fake clock")
    }

    @Test
    fun `an older pointer or state never moves the class back`() = runBlocking {
        var current = state(7, pointer("order", 0, seq = 12))
        serve({ current })
        val live = LiveSession("S", api, scope)
        live.start()
        assertEquals("order-b1", live.snapshot.value.plan?.beatId)

        // A slow answer from an earlier poll.
        current = state(6, pointer("preop", 0, seq = 11))
        live.setHand(true)
        assertEquals("order-b1", live.snapshot.value.plan?.beatId)
        assertEquals(7, live.snapshot.value.state?.version)
    }

    @Test
    fun `an answer this phone gave before a reconnect comes back`() = runBlocking {
        serve(
            { state(4, pointer("decide", 0, seq = 3)) },
            answers = mapOf(
                "answers?beatId=decide-b1" to
                    """{"beatId":"decide-b1","answeredAt":"2026-12-18T10:00:02+00:00","revealed":false,
                        "result":{"kind":"vote","xp":5,"optionId":"stop"}}""",
            ),
        )
        val live = LiveSession("S", api, scope)
        live.start()
        val answer = withTimeout(5_000) { live.snapshot.first { it.currentAnswer != null }.currentAnswer }
        assertEquals("stop", answer?.result?.optionId)
    }

    @Test
    fun `an answer from an earlier round of the same beat doesn't count`() = runBlocking {
        serve(
            { state(4, pointer("decide", 0, seq = 3, started = "2026-12-18T10:05:00+00:00")) },
            answers = mapOf(
                "answers?beatId=decide-b1" to
                    """{"beatId":"decide-b1","answeredAt":"2026-12-18T10:00:02+00:00","revealed":false,
                        "result":{"kind":"vote","xp":5,"optionId":"stop"}}""",
            ),
        )
        val live = LiveSession("S", api, scope)
        live.start()
        delay(500)
        assertNull(live.snapshot.value.currentAnswer, "the trainer replayed the beat: answer again")
    }

    @Test
    fun `a reveal beat fetches how this phone did`() = runBlocking {
        serve(
            { state(4, pointer("preop", 4, seq = 3)) },
            answers = mapOf(
                "answers?beatId=preop-b4" to
                    """{"beatId":"preop-b4","answeredAt":"2026-12-18T10:00:02+00:00","revealed":true,
                        "result":{"kind":"hunt","passed":false,"xp":10,"found":["a"],"missed":["b","c"]}}""",
            ),
        )
        val live = LiveSession("S", api, scope)
        live.start()
        assertEquals("preop-b4", live.snapshot.value.plan?.reveal)
        val revealed = withTimeout(5_000) { live.snapshot.first { it.revealed.isNotEmpty() }.revealed }
        assertEquals(listOf("b", "c"), revealed["preop-b4"]?.result?.missed)
    }

    @Test
    fun `timed beats count down by the server's clock`() = runBlocking {
        serve({ state(4, pointer("decide", 0, seq = 3, started = "2026-12-18T10:00:00+00:00")) })
        val live = LiveSession("S", api, scope, clock = { 0L })
        live.start()
        val now = live.snapshot.value
        val limit = now.plan?.interaction?.timeLimitS
        if (limit != null) {
            assertEquals(ServerTime.parse("2026-12-18T10:00:00+00:00")!! + limit * 1000L, now.deadline)
        } else {
            assertNull(now.deadline, "untimed beats have no deadline")
        }
    }

    @Test
    fun `a class with no lesson yet, and one that has ended`() = runBlocking {
        serve({ state(1) })
        val waiting = LiveSession("S", api, scope)
        assertTrue(waiting.start())
        assertNull(waiting.snapshot.value.plan)
        assertFalse(waiting.snapshot.value.ended)

        serve({ state(9, pointer("wrap", 0, seq = 20), status = "ended") })
        val over = LiveSession("S", api, scope)
        over.start()
        assertTrue(over.snapshot.value.ended)
    }

    @Test
    fun `a wrong code or a closed class says why`() = runBlocking {
        serve({ """{"detail":"This class has ended."}""" })
        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest) = json("""{"detail":"This class has ended."}""", 404)
        }
        val live = LiveSession("S", api, scope)
        assertFalse(live.start())
        assertEquals("This class has ended.", live.snapshot.value.error)
    }

    @Test
    fun `free mode steps through the lesson on its own`() = runBlocking {
        serve({ state(4, pointer("preop", 4, seq = 3, mode = "free")) })
        val live = LiveSession("S", api, scope)
        live.start()
        val now = live.snapshot.value
        assertEquals(FollowMode.Free, now.mode)
        val outline = now.outline!!
        assertEquals(LessonOutline.Spot("order", 0), outline.after("preop", 4), "crosses into the next scene")
        assertEquals(LessonOutline.Spot("preop", 4), outline.before("order", 0), "and back to its last beat")
        assertEquals(LessonOutline.Spot("intro", 0), outline.after("nowhere", 0))
        assertNull(outline.after("wrap", 0), "the end of the lesson")
        assertNull(outline.before("intro", 0))
        assertEquals("order-b1", live.previewPlan("order", 0)?.beatId)
    }

    // ---- the stage maths ----------------------------------------------------------

    @Test
    fun `a tap goes back through the camera to scene thousandths`() {
        val whole = Framing.of(SceneKit.Camera.Wide, 1000f, 500f)
        assertEquals(Tap(250, 500), whole.sceneTap(250f, 250f, 1000f, 500f))

        // Twice as close, centred on (750, 250): the middle of the screen is that point.
        val close = Framing.of(SceneKit.Camera("c", 750, 250, 2000), 1000f, 500f)
        assertEquals(Tap(750, 250), close.sceneTap(500f, 250f, 1000f, 500f))
        assertNull(close.sceneTap(-5000f, 250f, 1000f, 500f), "off the scene")
    }

    @Test
    fun `panoramas wrap the short way round`() {
        val p = PanoramaProjection.of(SceneKit.Camera("c", 950, 500, 1000), dragYaw = 0.0, width = 1000.0, height = 500.0)
        // Facing 950: something at 50 is 100 thousandths to the right, not 900 to the left.
        assertEquals(500.0 + 100 * p.pixelsPerUnit, p.point(50.0, 500.0).first, 0.001)
        assertEquals(Tap(950, 500), p.tap(500.0, 250.0))
        assertEquals(Tap(50, 500), p.tap(500.0 + 100 * p.pixelsPerUnit, 250.0))
        assertNull(p.tap(500.0, -5000.0), "above the sky")
        assertEquals(10.0, PanoramaProjection.wrap(-990.0), 0.001)
    }

    @Test
    fun `the bundled kits read, and the hunt list taps each place's centre`() {
        val kit = SceneKit.decode(fixtures.resolve("forklift-bay.kit.json").readText())
        assertEquals("forklift-bay", kit.slug)
        assertTrue(kit.anchors.isNotEmpty())
        assertEquals(SceneKit.Camera.Wide, kit.camera("no-such-camera"))
        assertEquals("forklift-bay", SceneKit.slugOf("kit:forklift-bay"))
        assertNull(SceneKit.slugOf("forklift-bay"))
        assertEquals(Tap(150, 250), centerTap(Region(100, 200, 100, 100)))
        assertEquals(Tap(0, 250), centerTap(Region(950, 200, 100, 100)), "wraps round a panorama's seam")
        val pano = SceneKit.decode(fixtures.resolve("loading-dock-360.kit.json").readText())
        assertEquals("panorama", pano.kind)
    }
}
