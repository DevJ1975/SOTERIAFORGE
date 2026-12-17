package com.soteriaforge.forgelearn

import com.soteriaforge.forgeapi.ApiException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

/**
 * One open lesson: loading it (from the server, or the copy saved on this device when
 * there's no signal), and finishing it (sent now, or queued in the outbox when offline).
 *
 * This is the logic half of the lesson screen, kept in plain Kotlin so it's tested on the
 * JVM without an emulator; the Compose screen only draws [state] and calls these methods.
 * The rules follow the iPad's LessonScreen.swift and the web lesson page
 * (apps/learner/src/app/pages/lesson/lesson.component.ts).
 */
class LessonSession(
    private val api: LearnApi,
    private val library: OfflineLibrary?,
    val lessonId: String,
) {
    data class State(
        val detail: LessonDetail? = null,
        /** Slide lessons: the published deck with its narration and clips. */
        val published: PublishedLesson? = null,
        /** Showing the copy saved on this device because there's no connection. */
        val offline: Boolean = false,
        val error: String? = null,
        val slidesError: String? = null,
        val completion: LessonCompletion? = null,
        /** Finished offline: the completion waits in the outbox until we're back online. */
        val queued: Boolean = false,
        val completeError: String? = null,
        val completing: Boolean = false,
        /** A first completion's XP, level and badges, until the learner closes the overlay. */
        val award: Award? = null,
    ) {
        val isDone: Boolean get() = completion != null || queued || detail?.completed == true

        /**
         * Same rule as the web page: lessons with a quiz or a game finish through them,
         * slides finish on the last slide (the button only comes back if that failed), a
         * supervisor's floor check is signed off by the supervisor, everything else has a
         * "Mark as complete" button.
         */
        val showsMarkComplete: Boolean
            get() {
                val d = detail ?: return false
                if (isDone || d.quiz != null) return false
                return when {
                    d.contentType == "game" && d.gameId != null -> false
                    d.contentType == "signoff" -> false
                    d.contentType == "slides" -> completeError != null
                    else -> true
                }
            }
    }

    private val _state = MutableStateFlow(State())
    val state: StateFlow<State> = _state.asStateFlow()

    suspend fun load() {
        try {
            val fresh = api.lesson(lessonId)
            _state.value = _state.value.copy(detail = fresh, offline = false, error = null)
            if (fresh.contentType == "slides") loadSlides()
        } catch (e: ApiException) {
            if (e.isOffline) {
                // Saved with "Save for offline", or nothing.
                val detail = library?.detail(lessonId)
                _state.value = _state.value.copy(
                    detail = detail,
                    published = library?.lesson(lessonId),
                    offline = true,
                    error = if (detail == null) OFFLINE_NOT_SAVED else null,
                )
            } else {
                _state.value = _state.value.copy(error = e.message.ifBlank { LOAD_FAILED })
            }
        }
    }

    suspend fun loadSlides() {
        _state.value = _state.value.copy(slidesError = null)
        try {
            _state.value = _state.value.copy(published = api.published(lessonId))
        } catch (e: ApiException) {
            _state.value = when {
                // The connection dropped between the two calls: use the saved deck if any.
                e.isOffline -> library?.lesson(lessonId).let { saved ->
                    _state.value.copy(published = saved, offline = true, slidesError = if (saved == null) "These slides aren't saved on this device." else null)
                }
                e.status == 404 -> _state.value.copy(slidesError = "This lesson's slides aren't published yet.")
                else -> _state.value.copy(slidesError = "Couldn't load the slides. Please try again.")
            }
        }
    }

    /** "Mark as complete", or the end of the slides. */
    suspend fun complete() {
        if (_state.value.completing) return
        _state.value = _state.value.copy(completing = true, completeError = null)
        try {
            finished(api.completeLesson(lessonId))
        } catch (e: ApiException) {
            _state.value = if (e.isOffline && library != null) {
                // No connection: keep it in the outbox; it goes out on the next sync.
                try {
                    library.enqueueCompletion(lessonId)
                    _state.value.copy(queued = true)
                } catch (saveFailed: ApiException) {
                    _state.value.copy(completeError = "Couldn't save your completion on this device. Please try again.")
                }
            } else {
                _state.value.copy(completeError = e.message.ifBlank { "Couldn't save your completion. Please try again." })
            }
        } finally {
            _state.value = _state.value.copy(completing = false)
        }
    }

    /** A quiz, game or the button finished the lesson. */
    fun finished(result: LessonCompletion?) {
        result ?: return
        _state.value = _state.value.copy(completion = result, award = result.award)
    }

    fun dismissAward() {
        _state.value = _state.value.copy(award = null)
    }

    companion object {
        const val OFFLINE_NOT_SAVED = "This lesson isn't saved on this device. Connect to the internet to open it."
        const val LOAD_FAILED = "Couldn't load the lesson. Please try again."
    }
}

/**
 * Slide-by-slide progress through a deck. Same rule as the web and the iPad: a question
 * written on the slide holds Next until it's answered right (the server grades it). A
 * "check" or "game" block only points at the lesson's quiz or game lesson, and "Must
 * finish" can't be checked inside Vimeo's or YouTube's own player, so neither holds Next;
 * the lesson's quiz is what proves the learner watched. Plain state so it's tested
 * without a screen.
 */
data class SlideProgress(
    val slides: List<Slide>,
    val index: Int = 0,
    /** Ids of slide questions the learner has solved. */
    val solved: Set<String> = emptySet(),
) {
    val slide: Slide? get() = slides.getOrNull(index)
    val isLast: Boolean get() = index >= slides.lastIndex

    /** The questions on this slide still to answer before Next. */
    val waitingOn: List<SlideBlock.Question>
        get() = slide?.blocks.orEmpty().filterIsInstance<SlideBlock.Question>().filter { it.id !in solved }

    val canAdvance: Boolean get() = waitingOn.isEmpty()

    fun solve(blockId: String) = copy(solved = solved + blockId)
    fun next() = if (canAdvance && !isLast) copy(index = index + 1) else this
    fun previous() = if (index > 0) copy(index = index - 1) else this

    /** On the last slide with nothing left to answer: "I've finished the slides" is allowed. */
    val finished: Boolean get() = isLast && canAdvance
}
