package com.soteriaforge.forgelive

import com.soteriaforge.forgeapi.ApiException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch

/**
 * One phone's view of a live class: the lesson (downloaded once), the latest pointer,
 * and the beat plan to draw. Moves arrive over the event stream; while the stream is
 * down the session polls every 6 seconds instead, so a lost event only delays a move,
 * it never loses one.
 *
 * Everything the screen needs is in one [Snapshot], replaced as a whole on each change,
 * so the screen never sees a pointer from one moment and a plan from another.
 *
 * Mirrors apple/ForgeKit/Sources/ForgeLive/LiveSession.swift (learner side).
 *
 * @param scope where the event stream and the poller run; the app passes its view-model
 *   scope, so leaving the screen never leaves a stream open.
 * @param clock this phone's clock in ms. Tests pass a fixed one.
 */
class LiveSession(
    val sessionId: String,
    private val api: LiveApi,
    private val scope: CoroutineScope,
    private val planner: Planner = RustPlanner,
    private val clock: () -> Long = System::currentTimeMillis,
) {
    data class Snapshot(
        val state: LiveState? = null,
        val lessonJson: String? = null,
        val outline: LessonOutline? = null,
        val pointer: Pointer? = null,
        /** What the pointer shows, from the Rust core. */
        val plan: BeatPlan? = null,
        /** True while the event stream is open (the header shows "Live"). */
        val streaming: Boolean = false,
        val ended: Boolean = false,
        val error: String? = null,
        /** This phone's answer to the beat on screen, this round. */
        val currentAnswer: BeatAnswerResult? = null,
        /** Answers the trainer has revealed, by beat id, with what was missed. */
        val revealed: Map<String, BeatAnswerResult> = emptyMap(),
        /** Server clock minus this phone's clock, from the last state, in ms. */
        val clockOffsetMs: Long = 0,
        val submitting: Boolean = false,
    ) {
        val mode: FollowMode get() = pointer?.mode ?: FollowMode.Follow

        /** When the interaction on screen closes, by the server's clock (ms), if timed. */
        val deadline: Long?
            get() {
                val limit = plan?.interaction?.timeLimitS ?: return null
                val started = ServerTime.parse(pointer?.beatStartedAt) ?: return null
                return started + limit * 1000L
            }
    }

    private val _snapshot = MutableStateFlow(Snapshot())
    val snapshot: StateFlow<Snapshot> = _snapshot.asStateFlow()

    private var running: Job? = null

    /** Now, by the server's clock. Countdowns use this so every phone shows the same second. */
    fun serverNow(): Long = clock() + _snapshot.value.clockOffsetMs

    /**
     * Downloads the state and the lesson, then follows the class until [stop]. Returns
     * false (with [Snapshot.error] set) if the class couldn't be opened.
     */
    suspend fun start(): Boolean {
        try {
            val fresh = api.state(sessionId)
            apply(fresh)
            if (fresh.pointer != null) {
                val lesson = api.lesson(sessionId)
                _snapshot.update { it.copy(lessonJson = lesson.lessonJson, outline = LessonOutline.decode(lesson.lessonJson)) }
                replan()
            }
        } catch (e: ApiException) {
            _snapshot.update { it.copy(error = e.message) }
            return false
        } catch (e: IllegalArgumentException) {
            // The lesson didn't parse (an app much older than the lesson format).
            _snapshot.update { it.copy(error = "This lesson needs a newer version of the app.") }
            return false
        }
        running?.cancel()
        running = scope.launch { follow() }
        return true
    }

    fun stop() {
        running?.cancel()
        running = null
    }

    /** Answer the interaction on screen. */
    suspend fun submit(body: BeatAnswerBody) {
        _snapshot.update { it.copy(submitting = true) }
        try {
            val result = api.answer(sessionId, body)
            _snapshot.update { it.copy(currentAnswer = result, error = null) }
        } catch (e: ApiException) {
            _snapshot.update { it.copy(error = e.message) }
        } finally {
            _snapshot.update { it.copy(submitting = false) }
        }
    }

    /** Answer the open Hazard Board question. */
    suspend fun answerClue(option: String) = act { api.answerClue(sessionId, option) }

    /** Answer the crew game's open round, or mark a bingo square. */
    suspend fun gameMove(option: String? = null, cell: Int? = null) = act { api.gameMove(sessionId, option, cell) }

    /** Raise or lower this learner's hand, then pick up the state that shows it. */
    suspend fun setHand(raised: Boolean) {
        try {
            api.hand(sessionId, raised)
            refresh()
        } catch (e: ApiException) {
            _snapshot.update { it.copy(error = e.message) }
        }
    }

    fun clearError() = _snapshot.update { it.copy(error = null) }

    /** The plan for any beat of the lesson, for stepping through it in free mode. */
    fun previewPlan(scene: String, beat: Int): BeatPlan? {
        val lesson = _snapshot.value.lessonJson ?: return null
        return runCatching { planner.plan(lesson, scene, beat) }.getOrNull()
    }

    private suspend fun act(work: suspend () -> LiveState) {
        try {
            apply(work())
            _snapshot.update { it.copy(error = null) }
        } catch (e: ApiException) {
            _snapshot.update { it.copy(error = e.message) }
        }
    }

    // ---- following ----------------------------------------------------------------

    private suspend fun follow() {
        val poller = scope.launch {
            var ticks = 0
            while (isActive) {
                delay(2_000)
                ticks++
                // The stream carries every move. Without it, ask every 6 seconds.
                if (!_snapshot.value.streaming && ticks % 3 == 0) refresh()
                // Attendance: once every 30 seconds while in the class.
                if (ticks % 15 == 0) runCatching { api.heartbeat(sessionId) }
            }
        }
        try {
            runCatching { api.heartbeat(sessionId) }
            api.events(sessionId) { up -> _snapshot.update { it.copy(streaming = up) } }.collect { event ->
                event.pointer?.let { take(it) }
                if (event.version > (_snapshot.value.state?.version ?: 0)) refresh()
            }
            // The stream ended for good (removed, session over): one last look says which.
            refresh()
        } finally {
            poller.cancel()
            _snapshot.update { it.copy(streaming = false) }
        }
    }

    private suspend fun refresh() {
        val fresh = try {
            api.state(sessionId)
        } catch (e: ApiException) {
            if (e.status == 404 || e.status == 403) _snapshot.update { it.copy(ended = true) }
            return
        }
        apply(fresh)
    }

    private fun apply(fresh: LiveState) {
        var accepted = false
        _snapshot.update { now ->
            val current = now.state
            // A slow answer from before a newer one must not move the class backwards.
            if (current != null && fresh.version < current.version) return@update now
            accepted = true
            val offset = ServerTime.parse(fresh.serverTime)?.let { it - clock() } ?: now.clockOffsetMs
            now.copy(state = fresh, ended = !fresh.isLive || fresh.me.removed, clockOffsetMs = offset)
        }
        if (!accepted) return
        fresh.pointer?.let { take(it) }
        if (_snapshot.value.ended) stop()
    }

    /** Takes a pointer unless it's older than the one we have; replans if the beat moved. */
    private fun take(next: Pointer) {
        var moved = false
        _snapshot.update { now ->
            val pointer = now.pointer
            if (pointer != null && next.seq < pointer.seq) return@update now
            moved = pointer == null || pointer.sceneId != next.sceneId || pointer.beatIndex != next.beatIndex ||
                pointer.beatStartedAt != next.beatStartedAt || now.plan == null
            now.copy(pointer = next)
        }
        if (moved) replan()
    }

    private fun replan() {
        val now = _snapshot.value
        val pointer = now.pointer ?: return
        val lesson = now.lessonJson ?: return
        val plan = try {
            planner.plan(lesson, pointer.sceneId, pointer.beatIndex)
        } catch (e: Exception) {
            _snapshot.update { it.copy(error = e.message) }
            return
        }
        _snapshot.update { it.copy(plan = plan, currentAnswer = null) }
        scope.launch { afterMove(plan, pointer) }
    }

    /**
     * After a move: pick up an answer this phone already gave this round (after a
     * reconnect, or the app was in the background), and fetch how it did on a beat
     * the trainer is now revealing.
     */
    private suspend fun afterMove(plan: BeatPlan, pointer: Pointer) {
        if (plan.interaction != null) {
            val mine = runCatching { api.myAnswer(sessionId, plan.beatId) }.getOrNull()
            val roundStart = ServerTime.parse(pointer.beatStartedAt) ?: Long.MIN_VALUE
            if (mine != null && (ServerTime.parse(mine.answeredAt) ?: Long.MIN_VALUE) >= roundStart) {
                _snapshot.update { if (it.plan?.beatId == plan.beatId) it.copy(currentAnswer = mine) else it }
            }
        }
        val revealed = plan.reveal ?: return
        val mine = runCatching { api.myAnswer(sessionId, revealed) }.getOrNull() ?: return
        _snapshot.update { it.copy(revealed = it.revealed + (revealed to mine)) }
    }
}
