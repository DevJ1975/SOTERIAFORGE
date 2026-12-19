package com.soteriaforge.forgelive

import com.soteriaforge.forgeapi.ApiClient
import com.soteriaforge.forgeapi.ApiException
import com.soteriaforge.forgeapi.Endpoint
import com.soteriaforge.forgeapi.forgeJson
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.flowOn
import kotlinx.coroutines.isActive
import kotlinx.coroutines.job
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import okhttp3.OkHttpClient
import okhttp3.Request
import java.io.IOException
import java.net.URLEncoder
import java.util.concurrent.TimeUnit

// The Engage endpoints a learner's phone calls in a live class (backend/apps/engage/
// urls.py). Mirrors the learner half of apple/ForgeKit/Sources/ForgeLive/LiveAPI.swift.

class LiveApi(
    private val client: ApiClient,
    /**
     * For the event stream only. The server sends a keepalive comment every few seconds,
     * so a minute without a byte means the connection is dead, not just quiet.
     */
    private val streamHttp: OkHttpClient = OkHttpClient.Builder()
        .readTimeout(60, TimeUnit.SECONDS)
        .build(),
) {
    @Serializable
    private data class CodeBody(val code: String)

    @Serializable
    private data class OptionBody(val optionId: String)

    @Serializable
    private data class MoveBody(val optionId: String? = null, val cell: Int? = null)

    @Serializable
    private data class HandBody(val raised: Boolean)

    /** Join a live class by the code on the big screen. */
    suspend fun join(code: String): JoinAnswer = client.send(Endpoint.post("engage/join", CodeBody(code)))

    suspend fun state(session: String): LiveState = client.send(Endpoint.get("engage/sessions/$session/state"))

    /** The learner copy of the lesson the class follows, downloaded once at join. */
    suspend fun lesson(session: String): SessionLesson {
        val body = forgeJson.parseToJsonElement(client.sendRaw(Endpoint.get("engage/sessions/$session/lesson"))).jsonObject
        val lesson = body["lesson"] as? JsonObject ?: throw ApiException(0, "The lesson didn't download correctly.")
        return SessionLesson(
            lessonId = body["lessonId"]?.jsonPrimitive?.content.orEmpty(),
            deckVersionId = body["deckVersionId"]?.jsonPrimitive?.content.orEmpty(),
            deckVersion = body["deckVersion"]?.jsonPrimitive?.int ?: 0,
            lessonJson = lesson.toString(),
        )
    }

    suspend fun eventsTicket(session: String): EventsTicket =
        client.send(Endpoint("POST", "engage/sessions/$session/events-ticket"))

    /** Attendance. The class calls it every 30 seconds while the learner is in it. */
    suspend fun heartbeat(session: String) = client.sendIgnoringBody(Endpoint("POST", "engage/sessions/$session/heartbeat"))

    /** Answer the beat the class is on. The first answer of a round is the one that counts. */
    suspend fun answer(session: String, body: BeatAnswerBody): BeatAnswerResult =
        client.send(Endpoint.post("engage/sessions/$session/answers", body))

    /** This learner's answer to a beat (with what was missed, once revealed), or null. */
    suspend fun myAnswer(session: String, beat: String): BeatAnswerResult? = try {
        client.send<BeatAnswerResult>(Endpoint.get("engage/sessions/$session/answers?beatId=${query(beat)}"))
    } catch (e: ApiException) {
        if (e.status == 404) null else throw e
    }

    /** Answer the open Hazard Board question. The answer is the fresh session state. */
    suspend fun answerClue(session: String, option: String): LiveState =
        client.send(Endpoint.post("engage/sessions/$session/board/answer", OptionBody(option)))

    /** Answer a crew game's open round, or mark a bingo square (by its place on the card). */
    suspend fun gameMove(session: String, option: String? = null, cell: Int? = null): LiveState =
        client.send(Endpoint.post("engage/sessions/$session/game/move", MoveBody(option, cell)))

    /** Raise or lower a hand. The trainer sees hands in the order they went up. */
    suspend fun hand(session: String, raised: Boolean) =
        client.sendIgnoringBody(Endpoint.post("engage/sessions/$session/hand", HandBody(raised)))

    /** The Zoom meeting, when the class runs on Zoom. */
    suspend fun zoom(session: String): ZoomJoin = client.send(Endpoint.get("engage/sessions/$session/zoom"))

    /** Class video credentials (see [MediaJoin] for the lobby and lock rules). */
    suspend fun mediaJoin(classroom: String): MediaJoin =
        client.send(Endpoint("POST", "engage/classrooms/$classroom/join"))

    /** Credentials for "Check this device": a private room of one, never a class. */
    suspend fun connectionCheck(): MediaJoin = client.send(Endpoint("POST", "engage/connection-check"))

    /**
     * The session's server-sent events. Each ticket is good for one connection, and the
     * server closes a stream after a while with a `reconnect` event, so this loops: get a
     * ticket, read events, and start again, backing off 1, 2, 4... up to 30 seconds after
     * a failure. It stops for good when the session is gone or the learner is out (401,
     * 403, 404, 409). [onConnection] says whether a stream is open, so the caller can
     * poll while it isn't.
     */
    fun events(session: String, onConnection: suspend (Boolean) -> Unit = {}): Flow<LiveEvent> = flow {
        var wait = 1L
        while (currentCoroutineContext().isActive) {
            try {
                val ticket = eventsTicket(session)
                val request = Request.Builder()
                    .url(client.absoluteUrl(ticket.path))
                    .header("Accept", "text/event-stream")
                    .build()
                val call = streamHttp.newCall(request)
                // Reading a line blocks; cancelling the call is what wakes it up when the
                // learner leaves the class.
                val stop = currentCoroutineContext().job.invokeOnCompletion { call.cancel() }
                try {
                    call.execute().use { response ->
                        if (response.code != 200) throw ApiException(response.code, "No event stream.")
                        onConnection(true)
                        wait = 1
                        val source = response.body.source()
                        var event = "message"
                        while (true) {
                            val line = source.readUtf8Line() ?: break
                            when {
                                line.startsWith("event:") -> event = line.removePrefix("event:").trim()
                                line.startsWith("data:") -> {
                                    if (event == "state") {
                                        val data = line.removePrefix("data:").trim()
                                        runCatching { forgeJson.decodeFromString(LiveEvent.serializer(), data) }
                                            .getOrNull()?.let { emit(it) }
                                    }
                                    if (event == "reconnect") break
                                    event = "message"
                                }
                                // Blank lines end an event; lines starting ":" are keepalives.
                            }
                        }
                    }
                } finally {
                    stop.dispose()
                }
            } catch (e: CancellationException) {
                throw e
            } catch (e: ApiException) {
                if (e.status in STOP_STATUSES) {
                    onConnection(false)
                    return@flow
                }
            } catch (e: IOException) {
                // The network dropped. Wait, then try again with a fresh ticket.
            }
            onConnection(false)
            delay(wait * 1000)
            wait = minOf(wait * 2, 30)
        }
    }.flowOn(Dispatchers.IO)

    private companion object {
        /** Signed out, removed from the class, or the session is over: stop streaming. */
        val STOP_STATUSES = setOf(401, 403, 404, 409)

        fun query(value: String): String = URLEncoder.encode(value, Charsets.UTF_8)
    }
}
