package com.soteriaforge.learner.ui

import android.content.res.Configuration
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.focusable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Button
import androidx.compose.material3.Checkbox
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedCard
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.key.Key
import androidx.compose.ui.input.key.KeyEventType
import androidx.compose.ui.input.key.key
import androidx.compose.ui.input.key.onPreviewKeyEvent
import androidx.compose.ui.input.key.type
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.soteriaforge.forgeapi.ApiException
import com.soteriaforge.forgelearn.PublishedLesson
import com.soteriaforge.forgelearn.Question
import com.soteriaforge.forgelearn.Slide
import com.soteriaforge.forgelearn.SlideAnswer
import com.soteriaforge.forgelearn.SlideBlock
import com.soteriaforge.forgelearn.SlideDeck
import com.soteriaforge.forgelearn.SlideProgress
import com.soteriaforge.forgelearn.VideoLink
import com.soteriaforge.forgelearn.answerSlide
import com.soteriaforge.forgelearn.slideAnswers
import com.soteriaforge.learner.R
import kotlinx.coroutines.launch

/**
 * A slide lesson (deck format 1), read straight from the published deck: the native
 * version of the web's slides-lesson component and the iPad's SlideDeckView.
 *
 * One slide at a time with Back / Next, recorded narration that plays as each slide
 * opens (with an auto-play switch and the script as "Read along" captions), the
 * uploaded clip in place of the slide's picture, and slide questions graded by the
 * server. A question holds Next until it's answered right; finishing the last slide
 * finishes the lesson.
 */
@Composable
fun SlideDeckView(
    lessonId: String,
    deck: SlideDeck,
    published: PublishedLesson,
    questions: List<Question>,
    offline: Boolean,
    onFinished: () -> Unit,
) {
    val env = learnEnv()
    val slides = deck.visibleSlides
    var index by rememberSaveable(lessonId) { mutableIntStateOf(0) }
    val answers = remember { mutableStateMapOf<String, SlideAnswer>() }
    val progress = SlideProgress(slides, index.coerceIn(0, (slides.size - 1).coerceAtLeast(0)), answers.values.filter { it.solved }.map { it.blockId }.toSet())
    val narrator = rememberNarrator()
    var autoPlay by rememberSaveable { mutableStateOf(true) }

    LaunchedEffect(lessonId) {
        // Not enrolled yet (403) or nothing answered: start fresh, as on the web.
        if (!offline) runCatching { env.learn.slideAnswers(lessonId) }.getOrNull()?.forEach { answers[it.blockId] = it }
    }
    val slide = progress.slide
    val narrationUrl = rememberSource(slide?.let { published.narration[it.id] })
    LaunchedEffect(slide?.id, narrationUrl, autoPlay) {
        narrator.stop()
        if (autoPlay && narrationUrl != null) narrator.play(narrationUrl)
    }

    if (slide == null) {
        Text(stringResource(R.string.no_slides))
        return
    }
    // A keyboard (Chromebook, DeX, a tablet's keyboard case) or a presenter clicker moves
    // through the slides. Focus is only taken when a hardware keyboard is there, so
    // TalkBack on a plain phone starts on the slide's text as before.
    val keys = remember { FocusRequester() }
    val keyboard = LocalConfiguration.current.keyboard != Configuration.KEYBOARD_NOKEYS
    LaunchedEffect(keyboard) { if (keyboard) runCatching { keys.requestFocus() } }
    Column(
        verticalArrangement = Arrangement.spacedBy(12.dp),
        modifier = Modifier
            .widthIn(max = 920.dp)
            .onPreviewKeyEvent { event ->
                if (event.type != KeyEventType.KeyDown) return@onPreviewKeyEvent false
                when (slideStep(event.key)) {
                    1 -> { if (!progress.isLast && progress.canAdvance) index = progress.next().index; true }
                    -1 -> { if (index > 0) index = progress.previous().index; true }
                    else -> false
                }
            }
            .focusRequester(keys)
            .focusable(),
    ) {
        SlideCard(lessonId, slide, published.clips[slide.id], questions, answers, offline)
        // Narration bar: play/pause, auto-play, and the script as captions.
        val script = slide.narration?.script.orEmpty()
        if (narrationUrl != null || script.isNotBlank()) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                if (narrationUrl != null) {
                    OutlinedButton(onClick = { if (narrator.playing) narrator.pause() else narrator.play(narrationUrl) }) {
                        Text(stringResource(if (narrator.playing) R.string.pause_narration else R.string.play_narration))
                    }
                    Row(
                        Modifier.toggleable(value = autoPlay, role = Role.Switch) { autoPlay = it },
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(6.dp),
                    ) {
                        Switch(checked = autoPlay, onCheckedChange = null)
                        Text(stringResource(R.string.auto_play), style = MaterialTheme.typography.bodySmall)
                    }
                } else {
                    ListenButton(script)
                }
            }
            if (script.isNotBlank()) ReadAlong(script)
        }
        // Back / Next.
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            OutlinedButton(onClick = { index = progress.previous().index }, enabled = index > 0, modifier = Modifier.heightIn(min = 48.dp)) {
                Text(stringResource(R.string.back))
            }
            Text(
                stringResource(R.string.slide_of, index + 1, slides.size),
                style = MaterialTheme.typography.labelMedium,
                modifier = Modifier.weight(1f),
            )
            if (!progress.isLast) {
                Button(onClick = { index = progress.next().index }, enabled = progress.canAdvance, modifier = Modifier.heightIn(min = 48.dp)) {
                    Text(stringResource(R.string.next))
                }
            } else {
                Button(onClick = { narrator.stop(); onFinished() }, enabled = progress.canAdvance, modifier = Modifier.heightIn(min = 48.dp)) {
                    Text(stringResource(R.string.finished_slides))
                }
            }
        }
        LinearProgressIndicator(progress = { (index + 1f) / slides.size }, modifier = Modifier.fillMaxWidth())
        if (!progress.canAdvance) Text(stringResource(R.string.answer_to_continue), style = MaterialTheme.typography.bodySmall)
        val xp = answers.values.sumOf { it.xpAwarded }
        if (xp > 0) Text(stringResource(R.string.xp_earned, xp), style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary)
    }
}

@Composable
private fun ReadAlong(script: String) {
    var open by rememberSaveable { mutableStateOf(false) }
    TextButton(onClick = { open = !open }) { Text(stringResource(if (open) R.string.hide_read_along else R.string.read_along)) }
    if (open) Text(script, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
}

/** One slide: its background, title and blocks, with text in the colour that reads on it. */
@Composable
private fun SlideCard(
    lessonId: String,
    slide: Slide,
    clipRef: String?,
    questions: List<Question>,
    answers: MutableMap<String, SlideAnswer>,
    offline: Boolean,
) {
    val env = learnEnv()
    val light = slide.prefersLightText
    val ink = when (light) {
        true -> Color.White
        false -> Color(0xFF111827)
        null -> MaterialTheme.colorScheme.onSurface
    }
    val background = (slide.background as? Slide.Background.Color)?.hex?.let(::parseHex) ?: MaterialTheme.colorScheme.surface
    val clipUrl = rememberSource(clipRef)
    Box(Modifier.fillMaxWidth().clip(RoundedCornerShape(16.dp)).background(background)) {
        (slide.background as? Slide.Background.Picture)?.let { pic ->
            AssetImage(pic.assetRef, "", Modifier.matchParentSize(), contentScale = ContentScale.Crop)
            if (pic.dim) Box(Modifier.matchParentSize().background(Color.Black.copy(alpha = 0.55f)))
        }
        Column(Modifier.padding(20.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Text(slide.title, style = MaterialTheme.typography.headlineSmall, color = ink, modifier = Modifier.semantics { heading() })
            // An uploaded clip stands in for the slide's first video or picture; with
            // neither, it plays under the blocks.
            val clipFor = if (clipUrl != null) slide.clipBlockId else null
            slide.blocks.forEach { block ->
                if (clipUrl != null && block.id == clipFor) {
                    VideoPlayer(clipUrl)
                } else {
                    Block(lessonId, block, ink, questions, answers, offline)
                }
            }
            if (clipUrl != null && clipFor == null) VideoPlayer(clipUrl)
        }
    }
}

@Composable
private fun Block(
    lessonId: String,
    block: SlideBlock,
    ink: Color,
    questions: List<Question>,
    answers: MutableMap<String, SlideAnswer>,
    offline: Boolean,
) {
    val env = learnEnv()
    when (block) {
        is SlideBlock.Text -> Text(block.text, style = MaterialTheme.typography.bodyLarge, color = ink)
        is SlideBlock.Bullets -> Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
            block.items.forEach { Text("•  $it", style = MaterialTheme.typography.bodyLarge, color = ink) }
        }
        is SlideBlock.Picture -> AssetImage(block.assetRef, block.alt, Modifier.fillMaxWidth().heightIn(max = 420.dp))
        is SlideBlock.Video -> {
            // Vimeo and YouTube play in their own player. "Must finish" can't be checked
            // inside another company's player, so like the web it doesn't hold Next.
            val embed = VideoLink.embedUrl(block.url)
            when {
                offline -> Text(stringResource(R.string.video_needs_connection), color = ink)
                embed != null -> WebEmbed(embed, env.webOrigin)
                VideoLink.isFile(block.url) -> VideoPlayer(block.url)
                else -> Text(block.url, color = ink)
            }
        }
        is SlideBlock.Callout -> OutlinedCard(border = BorderStroke(2.dp, calloutColor(block.tone))) {
            Text(block.text, Modifier.padding(14.dp), style = MaterialTheme.typography.bodyLarge)
        }
        is SlideBlock.Check -> Text(
            stringResource(R.string.check_pointer, questions.firstOrNull { it.id == block.questionId }?.prompt ?: stringResource(R.string.question)),
            color = ink,
            style = MaterialTheme.typography.bodyLarge,
        )
        // Same as the web: the game lives in its own lesson; the slide only points at it.
        is SlideBlock.Game -> Text(stringResource(R.string.game_pointer), color = ink, style = MaterialTheme.typography.bodyLarge)
        is SlideBlock.Acknowledge -> {
            var checked by rememberSaveable(block.id) { mutableStateOf(false) }
            Row(
                Modifier.fillMaxWidth().heightIn(min = 48.dp).toggleable(value = checked, role = Role.Checkbox) { checked = it },
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Checkbox(checked = checked, onCheckedChange = null)
                Text(block.text, color = ink, style = MaterialTheme.typography.bodyLarge)
            }
        }
        is SlideBlock.Question -> SlideQuestion(lessonId, block, answers, offline)
        is SlideBlock.Unknown -> Unit
    }
}

/** A question written on the slide, graded by the server (it never sends the key early). */
@Composable
private fun SlideQuestion(lessonId: String, block: SlideBlock.Question, answers: MutableMap<String, SlideAnswer>, offline: Boolean) {
    val env = learnEnv()
    val scope = rememberCoroutineScope()
    val picked = remember(block.id) { mutableStateListOf<String>() }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    val state = answers[block.id]
    val solved = state?.solved == true
    ForgeCard {
        Text(block.prompt, style = MaterialTheme.typography.titleMedium)
        ListenButton(listOf(block.prompt, block.choices.mapIndexed { i, c -> "${'A' + i}: ${c.text}" }.joinToString(". ")).joinToString(". "))
        block.choices.forEach { choice ->
            val on = choice.id in picked || (solved && choice.id in state.correctChoiceIds)
            OutlinedCard(
                border = if (on) BorderStroke(2.dp, MaterialTheme.colorScheme.primary) else BorderStroke(1.dp, MaterialTheme.colorScheme.outline),
                modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp).selectable(selected = on, enabled = !solved, role = if (block.multiple) Role.Checkbox else Role.RadioButton) {
                    if (block.multiple) {
                        if (choice.id in picked) picked.remove(choice.id) else picked.add(choice.id)
                    } else {
                        picked.clear(); picked.add(choice.id)
                    }
                },
            ) { Text((if (on) "● " else "○ ") + choice.text, Modifier.padding(12.dp)) }
        }
        if (state != null) {
            // Just answered: right or wrong, with the explanation once it's solved. Solved
            // on an earlier visit: just the explanation.
            when {
                state.correct != null -> FeedbackText(state.correct == true, state.explain.takeIf { solved })
                solved -> FeedbackText(true, state.explain)
            }
        }
        ErrorText(error)
        if (!solved) {
            PrimaryButton(stringResource(R.string.check_answer), enabled = picked.isNotEmpty() && !busy && !offline) {
                scope.launch {
                    busy = true
                    error = null
                    try {
                        answers[block.id] = env.learn.answerSlide(lessonId, block.id, picked.toList())
                    } catch (e: ApiException) {
                        error = e.message
                    } finally {
                        busy = false
                    }
                }
            }
            if (offline) Text(stringResource(R.string.question_offline), style = MaterialTheme.typography.bodySmall)
        }
    }
}

@Composable
private fun calloutColor(tone: String): Color = when (tone) {
    "danger", "warning" -> MaterialTheme.colorScheme.error
    "success", "tip" -> MaterialTheme.colorScheme.tertiary
    else -> MaterialTheme.colorScheme.primary
}

private fun parseHex(hex: String): Color? {
    val text = hex.removePrefix("#")
    val value = text.takeIf { it.length == 6 }?.toLongOrNull(16) ?: return null
    return Color(0xFF000000 or value)
}

/**
 * Which way a key moves the deck: +1 forward, -1 back, 0 not ours. Right arrow, Page
 * Down and Space go forward (Page Down is what most presenter clickers send); left arrow
 * and Page Up go back. Same keys as the web player and the Mac presenter.
 */
internal fun slideStep(key: Key): Int = when (key) {
    Key.DirectionRight, Key.PageDown, Key.Spacebar -> 1
    Key.DirectionLeft, Key.PageUp -> -1
    else -> 0
}
