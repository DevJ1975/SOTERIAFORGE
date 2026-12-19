package com.soteriaforge.learner.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Checkbox
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.soteriaforge.forgebrand.BrandToken
import com.soteriaforge.forgelive.BeatAnswerBody
import com.soteriaforge.forgelive.BeatAnswerResult
import com.soteriaforge.forgelive.BeatPlan
import com.soteriaforge.forgelive.BoardClue
import com.soteriaforge.forgelive.LiveSession
import com.soteriaforge.forgelive.BoardState
import com.soteriaforge.forgelive.Grade
import com.soteriaforge.forgelive.Interaction
import com.soteriaforge.forgelive.ServerTime
import com.soteriaforge.forgelive.Step
import com.soteriaforge.forgelive.Tap
import com.soteriaforge.forgelive.centerTap
import com.soteriaforge.learner.R
import kotlinx.coroutines.delay

// Answering in a live class: the panel under (or beside) the scene for the beat's
// question, how this phone did, and the Hazard Board question screen. The server grades
// every answer; these screens only collect one and show the result.
//
// Mirrors apple/Apps/iOS/InteractionViews.swift.

/**
 * Seconds left before [deadlineMs] (server clock), ticking once a second. Every phone in
 * the room counts down by the server's clock, not its own, so they all hit 0 together.
 */
@Composable
fun rememberSecondsLeft(serverNow: () -> Long, deadlineMs: Long?): Long? {
    if (deadlineMs == null) return null
    var left by remember(deadlineMs) { mutableLongStateOf(secondsUntil(serverNow, deadlineMs)) }
    LaunchedEffect(deadlineMs) {
        while (true) {
            left = secondsUntil(serverNow, deadlineMs)
            if (left <= 0) break
            delay(250)
        }
    }
    return left
}

private fun secondsUntil(serverNow: () -> Long, deadlineMs: Long): Long =
    ((deadlineMs - serverNow() + 999) / 1000).coerceAtLeast(0)

@Composable
fun Countdown(secondsLeft: Long?) {
    if (secondsLeft == null) return
    val urgent = secondsLeft <= 5
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
        Icon(painterResource(R.drawable.ic_timer), contentDescription = null, modifier = Modifier.size(18.dp))
        Text(
            stringResource(R.string.live_seconds, secondsLeft),
            fontWeight = FontWeight.SemiBold,
            color = if (urgent) MaterialTheme.colorScheme.error else MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

/**
 * The answer area for the beat's question: vote, put in order, open each part, or find
 * hazards. [serverNow] is the class's clock ([LiveSession.serverNow]); [onSubmit] sends
 * the answer.
 */
@Composable
fun InteractionPanel(
    serverNow: () -> Long,
    onSubmit: (BeatAnswerBody) -> Unit,
    plan: BeatPlan,
    interaction: Interaction,
    answer: BeatAnswerResult?,
    deadlineMs: Long?,
    submitting: Boolean,
    error: String?,
    taps: MutableList<Tap>,
) {
    val secondsLeft = rememberSecondsLeft(serverNow, deadlineMs)
    // A couple of seconds' grace: the server allows the same, for a slow network.
    val timeUp = deadlineMs != null && serverNow() > deadlineMs + 2_000 && secondsLeft == 0L
    val send = onSubmit

    ForgeCard(Modifier.fillMaxWidth().padding(horizontal = 8.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(interaction.prompt, style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f))
            Countdown(secondsLeft)
        }
        when {
            answer != null -> ResultCard(answer.result, interaction)
            timeUp -> Text(stringResource(R.string.live_time_up), color = MaterialTheme.colorScheme.onSurfaceVariant)
            else -> when (interaction.type) {
                "vote" -> VoteArea(interaction, enabled = !submitting) { send(BeatAnswerBody.vote(plan.beatId, it)) }
                "sequence" -> SequenceArea(plan.beatId, interaction.steps.orEmpty(), enabled = !submitting) {
                    send(BeatAnswerBody.sequence(plan.beatId, it))
                }
                "inspect" -> InspectArea(plan, interaction, enabled = !submitting) {
                    send(BeatAnswerBody.inspect(plan.beatId, it))
                }
                "hunt" -> HuntArea(plan, taps, enabled = !submitting) { send(BeatAnswerBody.hunt(plan.beatId, taps.toList())) }
                // A question kind added after this build: the big screen still shows it.
                else -> Text(stringResource(R.string.live_watch_big_screen), color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
        ErrorText(error)
    }
}

@Composable
private fun VoteArea(interaction: Interaction, enabled: Boolean, onVote: (String) -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        interaction.options.orEmpty().forEach { option ->
            OutlinedButton(
                onClick = { onVote(option.id) },
                enabled = enabled,
                modifier = Modifier.fillMaxWidth().heightIn(min = 52.dp),
            ) {
                Text(option.text, modifier = Modifier.fillMaxWidth(), textAlign = TextAlign.Start)
            }
        }
    }
}

/**
 * Put the steps in order. Up and down buttons rather than dragging: they work with one
 * thumb in gloves, with TalkBack and Switch Access, and nobody drops a step by accident.
 */
@Composable
private fun SequenceArea(beatId: String, steps: List<Step>, enabled: Boolean, onLock: (List<String>) -> Unit) {
    val order = remember(beatId) { mutableStateListOf<Step>().apply { addAll(steps) } }
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        order.forEachIndexed { index, step ->
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text("${index + 1}.", fontWeight = FontWeight.Bold, modifier = Modifier.padding(end = 8.dp))
                Text(step.text, modifier = Modifier.weight(1f))
                IconButton(onClick = { order.add(index - 1, order.removeAt(index)) }, enabled = index > 0) {
                    Icon(painterResource(R.drawable.ic_arrow_up), contentDescription = stringResource(R.string.live_move_up, step.text))
                }
                IconButton(onClick = { order.add(index + 1, order.removeAt(index)) }, enabled = index < order.lastIndex) {
                    Icon(painterResource(R.drawable.ic_arrow_down), contentDescription = stringResource(R.string.live_move_down, step.text))
                }
            }
            if (index < order.lastIndex) HorizontalDivider()
        }
        PrimaryButton(stringResource(R.string.live_lock_order), enabled = enabled) { onLock(order.map { it.id }) }
    }
}

/** Open each part to read about it; the answer is which parts were opened. */
@Composable
private fun InspectArea(plan: BeatPlan, interaction: Interaction, enabled: Boolean, onDone: (List<String>) -> Unit) {
    val spots = plan.visible.filter { it.id in interaction.hotspots.orEmpty() }
    val opened = remember(plan.beatId) { mutableStateListOf<String>() }
    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        spots.forEach { spot ->
            val isOpen = spot.id in opened
            Column(
                Modifier
                    .fillMaxWidth()
                    .clickable(role = Role.Button) { if (!isOpen) opened += spot.id }
                    .padding(vertical = 6.dp)
                    .semantics { stateDescription = if (isOpen) "✓" else "" },
            ) {
                Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Icon(
                        painterResource(if (isOpen) R.drawable.ic_check_circle else R.drawable.ic_circle),
                        contentDescription = null,
                        tint = if (isOpen) brandColor(BrandToken.Success) else MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    Text(spot.label ?: spot.id, fontWeight = FontWeight.SemiBold)
                }
                if (isOpen) {
                    Text(spot.detail ?: spot.text.orEmpty(), color = MaterialTheme.colorScheme.onSurfaceVariant, modifier = Modifier.padding(start = 32.dp))
                }
            }
        }
        PrimaryButton(stringResource(R.string.live_done_inspecting), enabled = enabled && opened.size >= spots.size) { onDone(opened.toList()) }
    }
}

/**
 * A hazard hunt. Taps go on the scene itself; this area counts them, offers the list of
 * places instead (for TalkBack and anyone who can't use the picture), and sends them.
 */
@Composable
private fun HuntArea(plan: BeatPlan, taps: MutableList<Tap>, enabled: Boolean, onSend: () -> Unit) {
    val kit = rememberKit(plan.stage.kitRef)
    var listOpen by remember(plan.beatId) { mutableStateOf(false) }
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text(
            if (taps.isEmpty()) stringResource(R.string.live_hunt_hint) else pluralStringResource(R.plurals.live_taps, taps.size, taps.size),
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite },
        )
        if (kit != null && kit.anchors.isNotEmpty()) {
            TextButton(onClick = { listOpen = !listOpen }) {
                Text(stringResource(if (listOpen) R.string.live_hide_list else R.string.live_choose_from_list))
            }
            if (listOpen) {
                kit.anchors.forEach { anchor ->
                    val tap = centerTap(anchor.region)
                    val on = tap in taps
                    Row(
                        Modifier
                            .fillMaxWidth()
                            .toggleable(on, role = Role.Checkbox) { checked ->
                                if (checked && taps.size < MAX_TAPS) taps += tap else taps.remove(tap)
                            }
                            .padding(vertical = 2.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Checkbox(checked = on, onCheckedChange = null)
                        Text(anchor.description ?: anchor.name)
                    }
                }
            }
        }
        Row(verticalAlignment = Alignment.CenterVertically) {
            TextButton(onClick = { taps.clear() }, enabled = taps.isNotEmpty()) { Text(stringResource(R.string.live_clear)) }
            Spacer(Modifier.weight(1f))
            PrimaryButton(stringResource(R.string.live_send_hazards), enabled = enabled && taps.isNotEmpty(), onClick = onSend)
        }
    }
}

/** The server refuses more than this many taps on one hunt; so does the app. */
const val MAX_TAPS = 60

/** How this phone did. A hunt says how many were missed, not which, until the reveal. */
@Composable
fun ResultCard(grade: Grade, interaction: Interaction) {
    val (icon, color) = when (grade.passed) {
        true -> R.drawable.ic_check_circle to brandColor(BrandToken.Success)
        false -> R.drawable.ic_warning to brandColor(BrandToken.Ember)
        null -> R.drawable.ic_thumb_up to brandColor(BrandToken.Flame)
    }
    val headline = when (grade.kind) {
        "vote" -> stringResource(R.string.live_vote_in)
        "hunt" -> stringResource(if (grade.passed == true) R.string.live_found_all else R.string.live_not_all)
        "sequence" -> stringResource(if (grade.passed == true) R.string.live_right_order else R.string.live_wrong_order)
        else -> stringResource(if (grade.passed == true) R.string.done else R.string.live_keep_going)
    }
    val detail = when (grade.kind) {
        "hunt" -> stringResource(R.string.live_found_of, grade.foundCount, grade.totalCount)
        "sequence" -> stringResource(R.string.live_in_place, grade.inPlace ?: 0, interaction.steps?.size ?: 0)
        "vote" -> interaction.options?.firstOrNull { it.id == grade.optionId }?.text?.let { stringResource(R.string.live_you_chose, it) }
        else -> null
    }
    Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp),
        modifier = Modifier.semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite },
    ) {
        Icon(painterResource(icon), contentDescription = null, tint = color, modifier = Modifier.size(32.dp))
        Column(Modifier.weight(1f)) {
            Text(headline, style = MaterialTheme.typography.titleMedium)
            detail?.let { Text(it, color = MaterialTheme.colorScheme.onSurfaceVariant) }
        }
        if (grade.xp > 0) Tag(stringResource(R.string.live_xp, grade.xp))
    }
}

/** On a beat that reveals an earlier one: how this phone did, now with what it missed. */
@Composable
fun RevealCard(answer: BeatAnswerResult) {
    val grade = answer.result
    ForgeCard(Modifier.fillMaxWidth().padding(horizontal = 8.dp)) {
        Text(
            stringResource(if (grade.passed == true) R.string.live_you_got_it else R.string.live_what_you_missed),
            style = MaterialTheme.typography.titleMedium,
        )
        val missed = grade.missed.orEmpty()
        if (missed.isNotEmpty()) {
            Text(stringResource(R.string.live_missed_of, missed.size, grade.totalCount), color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        if (grade.xp > 0) Tag(stringResource(R.string.live_xp, grade.xp))
    }
}

/** Hazard Board on a phone: the open question, full screen, with this crew's score. */
@Composable
fun BoardClueView(board: BoardState, clue: BoardClue, serverNow: () -> Long, onAnswer: (String) -> Unit) {
    val secondsLeft = if (clue.isOpen) rememberSecondsLeft(serverNow, ServerTime.parse(clue.closesAt)) else null
    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Eyebrow("${clue.categoryTitle} · ${clue.points}")
            Spacer(Modifier.weight(1f))
            Countdown(secondsLeft)
        }
        Text(clue.prompt, style = MaterialTheme.typography.headlineSmall, textAlign = TextAlign.Center)
        clue.options.forEach { option ->
            AnswerButton(
                text = option.text,
                chosen = clue.myAnswer?.optionId == option.id,
                right = clue.isRevealed && clue.correctOptionId == option.id,
                wrong = clue.isRevealed && clue.myAnswer?.optionId == option.id && clue.correctOptionId != option.id,
                enabled = clue.isOpen && clue.myAnswer == null,
            ) { onAnswer(option.id) }
        }
        Outcome(revealed = clue.isRevealed, mine = clue.myAnswer, open = clue.isOpen, crewWord = true)
        if (clue.isRevealed && !clue.explain.isNullOrBlank()) {
            Text(clue.explain!!, textAlign = TextAlign.Center)
        }
        Spacer(Modifier.height(8.dp))
        board.myTeam?.let { team ->
            Row(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(team.name, fontWeight = FontWeight.SemiBold)
                Text("${team.score}", style = MaterialTheme.typography.titleLarge, color = brandColor(BrandToken.Ember))
            }
        }
        Text(stringResource(R.string.live_your_points, board.myPoints), style = MaterialTheme.typography.bodySmall)
    }
}

/**
 * A big answer button that shows, after the reveal, which was right (gold star) and
 * whether this phone's pick was wrong. Used by Hazard Board and the crew games.
 */
@Composable
fun AnswerButton(text: String, chosen: Boolean, right: Boolean, wrong: Boolean, enabled: Boolean, onClick: () -> Unit) {
    val tint = when {
        right -> brandColor(BrandToken.Success)
        wrong -> MaterialTheme.colorScheme.error
        else -> brandColor(BrandToken.Ember)
    }
    val state = when {
        right -> stringResource(R.string.live_right_answer)
        chosen -> stringResource(R.string.live_your_answer)
        else -> ""
    }
    OutlinedButton(
        onClick = onClick,
        enabled = enabled,
        colors = ButtonDefaults.outlinedButtonColors(contentColor = tint, disabledContentColor = if (right || wrong) tint else Color.Unspecified),
        modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp).semantics { stateDescription = state },
    ) {
        Text(text, modifier = Modifier.weight(1f), textAlign = TextAlign.Start)
        if (chosen) Icon(painterResource(R.drawable.ic_check), contentDescription = null)
        if (right) Icon(painterResource(R.drawable.ic_star), contentDescription = null, tint = brandColor(BrandToken.Gold))
    }
}

/** "Locked in", "Right! +200", "Not this time", "Time's up": the line under the answers. */
@Composable
fun Outcome(revealed: Boolean, mine: BoardClue.MyAnswer?, open: Boolean, crewWord: Boolean = false) {
    val (text, color) = when {
        revealed && mine?.correct == true -> stringResource(
            if (crewWord) R.string.live_right_crew else R.string.live_right_points,
            mine.points ?: 0,
        ) to brandColor(BrandToken.Success)
        revealed && mine != null -> stringResource(R.string.live_not_this_time) to brandColor(BrandToken.Ember)
        revealed -> stringResource(R.string.live_no_answer) to MaterialTheme.colorScheme.onSurfaceVariant
        mine != null -> stringResource(R.string.live_locked_in) to MaterialTheme.colorScheme.onSurfaceVariant
        !open -> stringResource(R.string.live_time_up) to MaterialTheme.colorScheme.onSurfaceVariant
        else -> return
    }
    Text(
        text,
        color = color,
        style = MaterialTheme.typography.titleMedium,
        modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite },
    )
}
