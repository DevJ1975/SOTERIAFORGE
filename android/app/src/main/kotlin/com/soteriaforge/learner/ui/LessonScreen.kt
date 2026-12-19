package com.soteriaforge.learner.ui

import android.content.ActivityNotFoundException
import android.content.Intent
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.core.net.toUri
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.repeatOnLifecycle
import com.soteriaforge.forgeapi.ApiException
import com.soteriaforge.forgelearn.Award
import com.soteriaforge.forgelearn.CourseOutline
import com.soteriaforge.forgelearn.LessonDetail
import com.soteriaforge.forgelearn.LessonSession
import com.soteriaforge.forgelearn.VideoLink
import com.soteriaforge.forgelearn.seatTime
import com.soteriaforge.forgelearn.slideDeck
import com.soteriaforge.forgelearn.ProblemContext
import com.soteriaforge.learner.R
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

/**
 * One lesson, whatever its type: the Android version of the web lesson page and the
 * iPad's LessonScreen. What the lesson is about, the lesson itself (slides, a video, a card
 * game...), its key points and transcript, then its quiz or "Mark as complete". Finishing
 * shows what was earned and offers the next lesson, so a learner can work through a course
 * without going back to the list.
 *
 * The rules (offline copy, outbox, when the button shows) live in LessonSession, which is
 * unit tested; this screen only draws them.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun LessonScreen(
    lesson: CourseOutline.LessonSummary,
    next: CourseOutline.LessonSummary?,
    onNext: (CourseOutline.LessonSummary) -> Unit,
    onClose: () -> Unit,
) {
    val env = learnEnv()
    val scope = rememberCoroutineScope()
    val session = remember(lesson.id) { LessonSession(env.learn, env.library, lesson.id) }
    val state by session.state.collectAsStateWithLifecycle()
    LaunchedEffect(session) { session.load() }

    // Seat time: some courses need a set number of minutes, as on the web. Only while the
    // app is in front, in 30-second steps like the web timer (a part step is dropped, which
    // only ever undercounts).
    val lifecycle = LocalLifecycleOwner.current.lifecycle
    LaunchedEffect(lesson.id) {
        lifecycle.repeatOnLifecycle(Lifecycle.State.RESUMED) {
            while (true) {
                delay(30_000)
                try {
                    env.learn.seatTime(lesson.id, 30)
                } catch (e: ApiException) {
                    // Offline: seat time isn't queued, same as the web.
                }
            }
        }
    }
    BackHandler(onBack = onClose)

    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text(lesson.title, maxLines = 1) },
                navigationIcon = { TextButton(onClick = onClose) { Text(stringResource(R.string.close)) } },
                actions = { ReportProblemButton { ProblemContext(lessonId = lesson.id, pageTitle = lesson.title, screen = "lesson") } },
            )
        },
    ) { padding ->
        Column(
            Modifier.fillMaxSize().padding(padding).verticalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 12.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Column(Modifier.widthIn(max = 920.dp).fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(16.dp)) {
                if (state.offline) Text(stringResource(R.string.offline_copy), color = MaterialTheme.colorScheme.onSurfaceVariant)
                val detail = state.detail
                when {
                    detail != null -> {
                        Header(detail)
                        LessonBody(detail, state, session)
                        if (detail.keyPoints.isNotEmpty()) KeyPoints(detail)
                        detail.transcript?.takeIf { it.isNotBlank() }?.let { Transcript(it) }
                        detail.quiz?.let { quiz -> QuizView(detail.id, quiz, state.offline) { session.finished(it) } }
                        if (state.showsMarkComplete) {
                            ErrorText(state.completeError)
                            PrimaryButton(stringResource(if (state.completing) R.string.saving else R.string.mark_complete), enabled = !state.completing) {
                                scope.launch { session.complete() }
                            }
                        }
                        Status(state)
                        if (state.isDone && next != null) {
                            PrimaryButton(stringResource(R.string.next_lesson, next.title)) { onNext(next) }
                        }
                    }
                    state.error != null -> Text(state.error!!, style = MaterialTheme.typography.bodyLarge)
                    else -> CircularProgressIndicator(Modifier.align(Alignment.CenterHorizontally))
                }
            }
        }
    }
    state.award?.let { AwardDialog(it, state.completion?.completed == true) { session.dismissAward() } }
}

@Composable
private fun Header(detail: LessonDetail) {
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        detail.moduleTitle?.takeIf { it.isNotBlank() }?.let { Text(it, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant) }
        Text(detail.title, style = MaterialTheme.typography.headlineSmall, modifier = Modifier.semantics { heading() })
        val bits = listOfNotNull(
            detail.estimatedMinutes?.takeIf { it > 0 }?.let { stringResource(R.string.minutes, it) },
            detail.xpReward?.takeIf { it > 0 }?.let { stringResource(R.string.xp_total, it) },
        )
        if (bits.isNotEmpty()) Text(bits.joinToString(" · "), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

/** The lesson itself, by type. Mirrors the `@switch (view())` on the web page. */
@Composable
private fun LessonBody(detail: LessonDetail, state: LessonSession.State, session: LessonSession) {
    val scope = rememberCoroutineScope()
    when (detail.contentType) {
        "slides" -> {
            val published = state.published
            val deck = published?.slideDeck
            when {
                published != null && deck != null -> SlideDeckView(detail.id, deck, published, detail.quiz?.questions.orEmpty(), state.offline) {
                    // Finishing the slides completes the lesson, as on the web. If that fails,
                    // the Mark as complete button appears so it can be retried.
                    if (detail.quiz == null && !state.isDone) scope.launch { session.complete() }
                }
                // Forge Immersive (format 2) lessons need the scene player, which comes with
                // the live classroom phase; until then they open on the web.
                published != null -> WebFallback(detail, stringResource(R.string.immersive_on_web))
                state.slidesError != null -> {
                    Text(state.slidesError!!)
                    SecondaryButton(stringResource(R.string.retry)) { scope.launch { session.loadSlides() } }
                }
                else -> CircularProgressIndicator()
            }
        }
        "video" -> VideoLessonBody(detail, onEnded = { if (detail.quiz == null && !state.isDone) scope.launch { session.complete() } })
        "game" -> detail.gameId?.let { CardGameView(detail.id, it, state.offline) { result -> session.finished(result) } } ?: WebFallback(detail, null)
        // A supervisor's floor check: done on the job, signed off in the admin app.
        "signoff" -> Text(stringResource(if (detail.completed) R.string.signoff_done else R.string.signoff_todo))
        "quiz" -> Text(stringResource(R.string.quiz_lesson_intro))
        else -> WebFallback(detail, null)
    }
}

/**
 * A video lesson. Same order as the web page's `videoSrc`: an external link wins (Vimeo or
 * YouTube in their own player, a direct file in Media3), then a file stored on Forge (the
 * saved copy, or a fresh signed link). Playing an uploaded video to the end finishes it.
 */
@Composable
private fun VideoLessonBody(detail: LessonDetail, onEnded: () -> Unit) {
    val env = learnEnv()
    val external = detail.externalUrl.trim()
    val embed = remember(external) { if (external.lowercase().startsWith("http")) VideoLink.embedUrl(external) else null }
    when {
        embed != null -> WebEmbed(embed, env.webOrigin)
        external.lowercase().startsWith("http") && VideoLink.isFile(external) -> VideoPlayer(external, onEnded = onEnded)
        external.lowercase().startsWith("http") -> WebFallback(detail, null)
        else -> {
            val url by produceState<String?>(null, detail.assetRef) {
                value = try { env.assets?.url(detail.assetRef) } catch (e: ApiException) { null }
            }
            val shown = url
            if (shown != null) VideoPlayer(shown, onEnded = onEnded) else Text(stringResource(R.string.video_not_saved))
        }
    }
}

/** Lessons that live somewhere else (a document, a web page): open it, then come back and mark it complete. */
@Composable
private fun WebFallback(detail: LessonDetail, note: String?) {
    val context = LocalContext.current
    val href = listOf(detail.externalUrl, detail.assetRef).firstOrNull { it.startsWith("https://") || it.startsWith("http://") }
    note?.let { Text(it) }
    if (href != null) {
        SecondaryButton(stringResource(R.string.open_lesson_content)) {
            try {
                context.startActivity(Intent(Intent.ACTION_VIEW, href.toUri()))
            } catch (e: ActivityNotFoundException) {
                // A locked-down kiosk with no browser: nothing more to do here.
            }
        }
        Text(stringResource(R.string.open_lesson_help), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
    } else if (note == null) {
        Text(stringResource(R.string.lesson_not_in_app))
    }
}

@Composable
private fun KeyPoints(detail: LessonDetail) {
    ForgeCard {
        Text(stringResource(R.string.key_points), style = MaterialTheme.typography.titleMedium, modifier = Modifier.semantics { heading() })
        detail.keyPoints.forEach { point ->
            Text("✓ ${point.title}", style = MaterialTheme.typography.bodyLarge)
            point.body?.takeIf { it.isNotBlank() }?.let { Text(it, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant) }
        }
    }
}

@Composable
private fun Transcript(text: String) {
    var open by rememberSaveable { mutableStateOf(false) }
    ForgeCard {
        TextButton(onClick = { open = !open }) { Text(stringResource(R.string.transcript)) }
        if (open) Text(text, style = MaterialTheme.typography.bodyMedium)
    }
}

@Composable
private fun Status(state: LessonSession.State) {
    val completion = state.completion
    val text = when {
        completion != null -> stringResource(R.string.lesson_complete_progress, completion.progressPct) +
            (if (completion.completed) " " + stringResource(R.string.course_finished) else "")
        state.queued -> stringResource(R.string.completion_queued)
        state.detail?.completed == true -> stringResource(R.string.completed_earlier)
        else -> return
    }
    Text(text, style = MaterialTheme.typography.bodyLarge, color = MaterialTheme.colorScheme.primary)
}

/** What a first completion earned: the native version of the web award overlay. */
@Composable
private fun AwardDialog(award: Award, courseDone: Boolean, onDismiss: () -> Unit) {
    AlertDialog(
        onDismissRequest = onDismiss,
        confirmButton = { TextButton(onClick = onDismiss) { Text(stringResource(R.string.carry_on)) } },
        title = { Text(stringResource(if (courseDone) R.string.course_complete else R.string.nice_work)) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Text("+${award.awarded} XP", style = MaterialTheme.typography.titleLarge, color = MaterialTheme.colorScheme.primary)
                Text(
                    if (award.leveledUp) stringResource(R.string.reached_level, award.level)
                    else stringResource(R.string.level_total, award.level, award.totalXp),
                )
                if (award.streakDays > 0) Text(stringResource(R.string.streak, award.streakDays))
                award.badges.forEach { Text(stringResource(R.string.new_badge, it.name)) }
            }
        },
    )
}
