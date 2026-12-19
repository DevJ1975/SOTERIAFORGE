package com.soteriaforge.learner.ui

import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.spring
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.IntOffset
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.soteriaforge.forgebrand.BrandToken
import com.soteriaforge.forgelive.CrewGameState
import com.soteriaforge.forgelive.ServerTime
import com.soteriaforge.learner.R
import kotlin.math.roundToInt

// The crew games on a learner's phone, full screen while the trainer runs one: Hazard
// Bingo (a card of hazards to mark as they're called), Two Safe One Not (spot the unsafe
// one) and Safety Tug-of-War (each right answer pulls for your crew). Mirrors
// apple/Apps/iOS/CrewGameViews.swift.

/**
 * @param onMove answers the open round (an option) or marks a bingo square (its place).
 */
@Composable
fun CrewGamePlay(game: CrewGameState, serverNow: () -> Long, onMove: (option: String?, cell: Int?) -> Unit) {
    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Eyebrow(gameTitle(game))
        when (game.type) {
            CrewGameState.Kind.HazardBingo -> game.bingo?.let { BingoCard(it, onMove) }
            CrewGameState.Kind.TwoSafeOneNot, CrewGameState.Kind.TugOfWar -> {
                val round = game.roundState
                if (round != null) GameRound(game, round, serverNow, onMove) else Waiting(stringResource(R.string.live_first_round))
            }
            null -> Waiting(stringResource(R.string.live_watch_big_screen))
        }
        Spacer(Modifier.height(8.dp))
        game.tug?.let { Rope(it) }
        if (game.tug == null) {
            game.teams?.firstOrNull()?.let { top ->
                Text(stringResource(R.string.live_leading, top.name, top.score ?: 0), style = MaterialTheme.typography.bodySmall)
            }
        }
        if (game.myPoints != null && game.type != CrewGameState.Kind.HazardBingo) {
            Text(stringResource(R.string.live_your_points, game.myPoints!!), style = MaterialTheme.typography.bodySmall)
        }
    }
}

@Composable
private fun gameTitle(game: CrewGameState): String = when (game.type) {
    CrewGameState.Kind.HazardBingo -> stringResource(R.string.game_hazard_bingo)
    CrewGameState.Kind.TwoSafeOneNot -> stringResource(R.string.game_two_safe)
    CrewGameState.Kind.TugOfWar -> stringResource(R.string.game_tug)
    null -> game.title
}

@Composable
private fun Waiting(text: String) {
    Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(12.dp)) {
        CircularProgressIndicator()
        Text(text, textAlign = TextAlign.Center, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

/** Two Safe One Not and Tug-of-War: the open question, answered once. */
@Composable
private fun GameRound(game: CrewGameState, round: CrewGameState.Round, serverNow: () -> Long, onMove: (String?, Int?) -> Unit) {
    val secondsLeft = if (round.isOpen) rememberSecondsLeft(serverNow, ServerTime.parse(round.closesAt)) else null
    Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
        Text(stringResource(R.string.live_round_of, round.index + 1, game.rounds), style = MaterialTheme.typography.bodySmall)
        Spacer(Modifier.weight(1f))
        Countdown(secondsLeft)
    }
    Text(round.prompt, style = MaterialTheme.typography.headlineSmall, textAlign = TextAlign.Center)
    round.options.forEach { option ->
        // In Two Safe One Not the "right" answer is the unsafe one; it still gets the star.
        AnswerButton(
            text = option.text,
            chosen = round.myAnswer?.optionId == option.id,
            right = round.isRevealed && round.correct == option.id,
            wrong = round.isRevealed && round.myAnswer?.optionId == option.id && round.correct != option.id,
            enabled = round.isOpen && round.myAnswer == null,
        ) { onMove(option.id, null) }
    }
    Outcome(revealed = round.isRevealed, mine = round.myAnswer, open = round.isOpen)
    if (round.isRevealed && !round.explain.isNullOrBlank()) {
        Text(round.explain!!, textAlign = TextAlign.Center, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

/** Hazard Bingo: this learner's card. A hazard can be marked once it has been called. */
@Composable
private fun BingoCard(bingo: CrewGameState.Bingo, onMove: (String?, Int?) -> Unit) {
    val last = bingo.called.lastOrNull()
    if (last != null) {
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            Text(stringResource(R.string.live_just_called), style = MaterialTheme.typography.bodySmall)
            Text(last.text, style = MaterialTheme.typography.titleLarge, textAlign = TextAlign.Center)
        }
    } else {
        Text(stringResource(R.string.live_bingo_hint), textAlign = TextAlign.Center, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
    val card = bingo.card.orEmpty()
    val size = bingo.size.coerceAtLeast(1)
    val ember = brandColor(BrandToken.Ember)
    val gold = brandColor(BrandToken.Gold)
    val line = MaterialTheme.colorScheme.outlineVariant
    val calledWord = stringResource(R.string.live_called)
    val markedWord = stringResource(R.string.live_marked)
    val notYetWord = stringResource(R.string.live_not_called)
    Column(Modifier.widthIn(max = 560.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
        card.chunked(size).forEachIndexed { row, cells ->
            Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                cells.forEachIndexed { column, cell ->
                    val index = row * size + column
                    val called = bingo.called.any { it.id == cell.id }
                    Box(
                        Modifier
                            .weight(1f)
                            .heightIn(min = 64.dp)
                            .background(if (cell.marked) ember else MaterialTheme.colorScheme.surface, RoundedCornerShape(8.dp))
                            .border(2.dp, if (called && !cell.marked) gold else line, RoundedCornerShape(8.dp))
                            .clickable(enabled = bingo.canMark(cell), role = Role.Button) { onMove(null, index) }
                            .semantics {
                                stateDescription = when {
                                    cell.marked -> markedWord
                                    called -> calledWord
                                    else -> notYetWord
                                }
                            }
                            .padding(4.dp),
                        contentAlignment = Alignment.Center,
                    ) {
                        Text(
                            cell.text,
                            fontSize = if (size >= 5) 11.sp else 13.sp,
                            fontWeight = FontWeight.SemiBold,
                            textAlign = TextAlign.Center,
                            color = if (cell.marked) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onSurface,
                        )
                    }
                }
            }
        }
    }
    val place = bingo.myPlace
    when {
        place == 1 -> Text(stringResource(R.string.live_bingo_first), color = gold, style = MaterialTheme.typography.titleMedium)
        place != null -> Text(stringResource(R.string.live_bingo_place, place), color = gold, style = MaterialTheme.typography.titleMedium)
        bingo.myLines > 0 -> Text(pluralStringResource(R.plurals.live_lines, bingo.myLines, bingo.myLines), color = brandColor(BrandToken.Success))
    }
}

/** The Tug-of-War rope: the knot moves toward the crew pulling ahead. */
@Composable
private fun Rope(tug: CrewGameState.Tug) {
    val a = tug.teams.getOrNull(0)
    val b = tug.teams.getOrNull(1)
    val knot by animateFloatAsState(tug.knot, spring(), label = "rope")
    val ahead = when {
        tug.position == 0 -> stringResource(R.string.live_rope_even)
        else -> stringResource(R.string.live_rope_ahead, (if (tug.position > 0) a?.name else b?.name).orEmpty(), kotlin.math.abs(tug.position))
    }
    Column(Modifier.fillMaxWidth().semantics(mergeDescendants = true) { contentDescription = ahead }) {
        Row(Modifier.fillMaxWidth()) {
            Text(a?.name.orEmpty(), fontWeight = FontWeight.Bold)
            Spacer(Modifier.weight(1f))
            Text(b?.name.orEmpty(), fontWeight = FontWeight.Bold)
        }
        BoxWithConstraints(Modifier.fillMaxWidth().height(24.dp), contentAlignment = Alignment.CenterStart) {
            Box(Modifier.fillMaxWidth().height(6.dp).background(brandColor(BrandToken.Amber).copy(alpha = 0.5f), RoundedCornerShape(3.dp)))
            Box(Modifier.offset(x = maxWidth / 2 - 1.dp).width(2.dp).height(20.dp).background(MaterialTheme.colorScheme.outline))
            val track = with(LocalDensity.current) { maxWidth.toPx() }
            val half = with(LocalDensity.current) { 9.dp.toPx() }
            Box(
                Modifier
                    .offset { IntOffset((track * knot - half).roundToInt(), 0) }
                    .size(18.dp)
                    .background(brandColor(BrandToken.Ember), CircleShape),
            )
        }
    }
}
