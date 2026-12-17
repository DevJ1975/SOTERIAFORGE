package com.soteriaforge.learner.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedCard
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import coil3.compose.AsyncImage
import com.soteriaforge.forgeapi.ApiException
import com.soteriaforge.forgelearn.ActivityResponses
import com.soteriaforge.forgelearn.ActivityResult
import com.soteriaforge.forgelearn.CardGameConfig
import com.soteriaforge.forgelearn.CardGameConfig.Kind
import com.soteriaforge.forgelearn.LessonCompletion
import com.soteriaforge.forgelearn.game
import com.soteriaforge.forgelearn.submitActivity
import com.soteriaforge.learner.R
import kotlinx.coroutines.launch

/**
 * A game lesson: the five no-code card games (flip, match, sort, scenarios, inspect), the
 * native version of libs/games and the iPad's CardGameView.
 *
 * The learner's copy has no answer key, so the app only collects what the learner did and
 * sends it; the server grades it (rust/forge-deck activity.rs) and the result comes back
 * with what was right. Everything is tap-to-place rather than drag-only, so it works with
 * TalkBack, Switch Access and gloves; every card has its picture and its name read aloud.
 */
@Composable
fun CardGameView(lessonId: String, gameId: String, offline: Boolean, onFinished: (LessonCompletion?) -> Unit) {
    val env = learnEnv()
    val scope = rememberCoroutineScope()
    var config by remember { mutableStateOf<CardGameConfig?>(null) }
    var loadError by remember { mutableStateOf<String?>(null) }
    var result by remember { mutableStateOf<ActivityResult?>(null) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    // Bumped by "Play again" so every game's own state starts fresh.
    var round by remember { mutableIntStateOf(0) }

    LaunchedEffect(gameId) {
        try {
            config = CardGameConfig.from(env.learn.game(gameId).config)
            if (config == null) loadError = ""
        } catch (e: ApiException) {
            loadError = e.message
        }
    }

    fun submit(responses: ActivityResponses) {
        scope.launch {
            busy = true
            error = null
            try {
                val r = env.learn.submitActivity(lessonId, responses)
                result = r
                r.completion?.let(onFinished)
            } catch (e: ApiException) {
                error = e.message
            } finally {
                busy = false
            }
        }
    }

    ForgeCard(Modifier.widthIn(max = 920.dp)) {
        val game = config
        when {
            offline -> Text(stringResource(R.string.game_offline))
            loadError != null -> Text(loadError?.ifBlank { null } ?: stringResource(R.string.game_unknown))
            game == null -> Text(stringResource(R.string.loading))
            game.knownKind == null -> Text(stringResource(R.string.game_unknown))
            else -> {
                Text(game.title, style = MaterialTheme.typography.titleLarge, modifier = Modifier.semantics { heading() })
                ListenButton(game.speech, clip = game.audioUrl)
                val shown = result
                if (shown != null) {
                    GameResult(shown) { result = null; round += 1 }
                } else {
                    androidx.compose.runtime.key(round) {
                        when (game.knownKind) {
                            Kind.FlipReveal -> FlipReveal(game, busy, ::submit)
                            Kind.MatchPairs -> MatchPairs(game, busy, ::submit)
                            Kind.SortBuckets -> SortBuckets(game, busy, ::submit)
                            Kind.ScenarioCards -> Scenarios(game, busy, ::submit)
                            Kind.InspectHotspots -> Inspect(game, busy, ::submit)
                            null -> Unit
                        }
                    }
                }
                ErrorText(error)
            }
        }
    }
}

@Composable
private fun GameResult(result: ActivityResult, onAgain: () -> Unit) {
    val g = result.result
    val headline = when {
        g.unsafe -> stringResource(R.string.game_unsafe)
        g.passed -> stringResource(R.string.game_passed, g.correctCount, g.totalItems)
        else -> stringResource(R.string.game_not_passed, g.correctCount, g.totalItems)
    }
    Text(headline, style = MaterialTheme.typography.titleMedium, color = if (g.passed && !g.unsafe) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.error)
    g.items.filter { !it.feedback.isNullOrBlank() }.forEach { item ->
        Text("${if (item.correct) "✓" else "✗"} ${item.feedback}", style = MaterialTheme.typography.bodyMedium)
    }
    if (!g.passed || g.unsafe) SecondaryButton(stringResource(R.string.play_again), onClick = onAgain)
}

/** A card face: picture (if any) and its name; picture-only cards keep the name for TalkBack. */
@Composable
private fun CardFace(card: CardGameConfig.Card, modifier: Modifier = Modifier, selected: Boolean = false, onClick: (() -> Unit)? = null) {
    val border = if (selected) BorderStroke(3.dp, MaterialTheme.colorScheme.primary) else BorderStroke(1.dp, MaterialTheme.colorScheme.outline)
    OutlinedCard(
        border = border,
        modifier = modifier.widthIn(min = 120.dp, max = 220.dp).heightIn(min = 48.dp)
            .semantics { contentDescription = card.label }
            .then(if (onClick != null) Modifier.selectable(selected = selected, role = Role.Button, onClick = onClick) else Modifier),
    ) {
        Column(Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(6.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            card.imageUrl?.let { AssetImage(it, card.imageAlt ?: card.label, Modifier.size(120.dp)) }
            if (card.pictureOnly != true || card.imageUrl == null) Text(card.label, style = MaterialTheme.typography.bodyLarge)
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun FlipReveal(game: CardGameConfig, busy: Boolean, submit: (ActivityResponses) -> Unit) {
    val revealed = remember { mutableStateListOf<String>() }
    val cards = game.cards.orEmpty()
    FlowRow(horizontalArrangement = Arrangement.spacedBy(10.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        cards.forEach { card ->
            val open = card.id in revealed
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                CardFace(card, selected = open) { if (!open) revealed += card.id }
                if (open) Text(card.revealText.orEmpty(), style = MaterialTheme.typography.bodyMedium, modifier = Modifier.width(200.dp))
            }
        }
    }
    PrimaryButton(stringResource(R.string.done_game), enabled = !busy && revealed.size == cards.size) { submit(ActivityResponses(revealed = revealed.toList())) }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun MatchPairs(game: CardGameConfig, busy: Boolean, submit: (ActivityResponses) -> Unit) {
    // Each tile is one side of a pair; the learner's copy knows which tiles belong together
    // (pairs are shown, not graded), the score is how many turns it took.
    data class Tile(val pairId: String, val card: CardGameConfig.Card)
    val pairs = game.pairs.orEmpty()
    val tiles = remember { pairs.flatMap { listOf(Tile(it.id, it.question), Tile(it.id, it.answer)) }.let { if (game.shuffle != false) it.shuffled() else it } }
    val matched = remember { mutableStateListOf<String>() }
    var first by remember { mutableStateOf<Int?>(null) }
    var attempts by remember { mutableIntStateOf(0) }
    Text(stringResource(R.string.match_help, attempts), style = MaterialTheme.typography.bodySmall)
    FlowRow(horizontalArrangement = Arrangement.spacedBy(10.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        tiles.forEachIndexed { i, tile ->
            val done = tile.pairId in matched
            CardFace(tile.card, selected = done || first == i, modifier = Modifier.then(if (done) Modifier.background(MaterialTheme.colorScheme.secondaryContainer) else Modifier)) {
                if (done) return@CardFace
                val f = first
                if (f == null) {
                    first = i
                } else if (f != i) {
                    attempts += 1
                    if (tiles[f].pairId == tile.pairId) matched += tile.pairId
                    first = null
                }
            }
        }
    }
    PrimaryButton(stringResource(R.string.done_game), enabled = !busy && matched.size == pairs.size) { submit(ActivityResponses(attempts = attempts)) }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun SortBuckets(game: CardGameConfig, busy: Boolean, submit: (ActivityResponses) -> Unit) {
    val placements = remember { mutableStateMapOf<String, String>() }
    var picked by remember { mutableStateOf<String?>(null) }
    val cards = game.cards.orEmpty()
    Text(stringResource(R.string.sort_help), style = MaterialTheme.typography.bodySmall)
    // Cards still to place.
    FlowRow(horizontalArrangement = Arrangement.spacedBy(10.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
        cards.filter { it.id !in placements }.forEach { card ->
            CardFace(card, selected = picked == card.id) { picked = card.id }
        }
    }
    // The boxes: tap one to drop the picked card in it. A placed card can be tapped to pick it up again.
    game.buckets.orEmpty().forEach { bucket ->
        val dropLabel = stringResource(R.string.put_in, bucket.label)
        Column(
            Modifier.fillMaxWidth()
                .border(2.dp, MaterialTheme.colorScheme.outline, MaterialTheme.shapes.medium)
                .clickable(enabled = picked != null, onClickLabel = dropLabel) {
                    picked?.let { placements[it] = bucket.id }
                    picked = null
                }
                .padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                bucket.imageUrl?.let { AssetImage(it, bucket.imageAlt ?: bucket.label, Modifier.size(72.dp)) }
                Text(bucket.label, style = MaterialTheme.typography.titleMedium)
            }
            FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                cards.filter { placements[it.id] == bucket.id }.forEach { card ->
                    CardFace(card) { placements.remove(card.id); picked = card.id }
                }
            }
        }
    }
    PrimaryButton(stringResource(R.string.check_answer), enabled = !busy && placements.size == cards.size) { submit(ActivityResponses(placements = placements.toMap())) }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun Scenarios(game: CardGameConfig, busy: Boolean, submit: (ActivityResponses) -> Unit) {
    val choices = remember { mutableStateMapOf<String, String>() }
    val scenarios = game.scenarios.orEmpty()
    scenarios.forEachIndexed { i, scenario ->
        Text("${i + 1}. ${scenario.prompt}", style = MaterialTheme.typography.titleMedium)
        scenario.choices.forEach { choice ->
            val picked = choices[scenario.id] == choice.id
            OutlinedCard(
                border = if (picked) BorderStroke(2.dp, MaterialTheme.colorScheme.primary) else BorderStroke(1.dp, MaterialTheme.colorScheme.outline),
                modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)
                    .selectable(selected = picked, role = Role.RadioButton) { choices[scenario.id] = choice.id },
            ) { Text((if (picked) "● " else "○ ") + choice.text, Modifier.padding(12.dp)) }
        }
    }
    PrimaryButton(stringResource(R.string.check_answer), enabled = !busy && choices.size == scenarios.size) { submit(ActivityResponses(choices = choices.toMap())) }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun Inspect(game: CardGameConfig, busy: Boolean, submit: (ActivityResponses) -> Unit) {
    val verdicts = remember { mutableStateMapOf<String, String>() }
    var decision by remember { mutableStateOf<String?>(null) }
    val spots = game.spots.orEmpty()
    // The picture with a numbered marker on each spot. Spots are placed as percentages of
    // the picture, so the box takes the picture's own shape (known once it has loaded).
    game.imageUrl?.let { src ->
        val url = rememberSource(src)
        var aspect by remember { mutableFloatStateOf(16f / 9f) }
        BoxWithConstraints(Modifier.fillMaxWidth().aspectRatio(aspect)) {
            if (url != null) {
                AsyncImage(
                    model = url,
                    contentDescription = game.imageAlt ?: game.title,
                    contentScale = ContentScale.FillBounds,
                    onSuccess = { state ->
                        val size = state.painter.intrinsicSize
                        if (size.width > 0 && size.height > 0) aspect = size.width / size.height
                    },
                    modifier = Modifier.matchParentSize(),
                )
            } else {
                AssetImage(src, game.imageAlt ?: game.title, Modifier.matchParentSize())
            }
            spots.forEachIndexed { i, spot ->
                Box(
                    Modifier.offset(x = maxWidth * (spot.x / 100).toFloat() - 16.dp, y = maxHeight * (spot.y / 100).toFloat() - 16.dp)
                        .size(32.dp)
                        .background(MaterialTheme.colorScheme.primary, CircleShape),
                    contentAlignment = Alignment.Center,
                ) { Text("${i + 1}", color = MaterialTheme.colorScheme.onPrimary) }
            }
        }
    }
    spots.forEachIndexed { i, spot ->
        Text("${i + 1}. ${spot.label}", style = MaterialTheme.typography.titleMedium)
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            FilterChip(selected = verdicts[spot.id] == "ok", onClick = { verdicts[spot.id] = "ok" }, label = { Text(stringResource(R.string.verdict_ok)) }, modifier = Modifier.heightIn(min = 48.dp))
            FilterChip(selected = verdicts[spot.id] == "defect", onClick = { verdicts[spot.id] = "defect" }, label = { Text(stringResource(R.string.verdict_defect)) }, modifier = Modifier.heightIn(min = 48.dp))
        }
    }
    Text(stringResource(R.string.inspect_decide), style = MaterialTheme.typography.titleMedium)
    FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        FilterChip(selected = decision == "remove", onClick = { decision = "remove" }, label = { Text(game.removeLabel ?: stringResource(R.string.inspect_remove)) }, modifier = Modifier.heightIn(min = 48.dp))
        FilterChip(selected = decision == "proceed", onClick = { decision = "proceed" }, label = { Text(game.proceedLabel ?: stringResource(R.string.inspect_proceed)) }, modifier = Modifier.heightIn(min = 48.dp))
    }
    PrimaryButton(stringResource(R.string.check_answer), enabled = !busy && verdicts.size == spots.size && decision != null) {
        submit(ActivityResponses(verdicts = verdicts.toMap(), decision = decision))
    }
}
