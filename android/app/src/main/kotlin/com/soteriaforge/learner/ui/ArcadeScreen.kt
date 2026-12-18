package com.soteriaforge.learner.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Checkbox
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedCard
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.soteriaforge.forgeapi.ApiException
import com.soteriaforge.forgebrand.BrandToken
import com.soteriaforge.forgelearn.ArcadeDaily
import com.soteriaforge.forgelearn.ArcadeGames
import com.soteriaforge.forgelearn.ArcadeProfile
import com.soteriaforge.forgelearn.ArcadeStandings
import com.soteriaforge.forgelearn.CourseOutline
import com.soteriaforge.forgelearn.arcadeDaily
import com.soteriaforge.forgelearn.arcadeGames
import com.soteriaforge.forgelearn.arcadeProfile
import com.soteriaforge.forgelearn.arcadeStandings
import com.soteriaforge.forgelearn.joinArcade
import com.soteriaforge.forgelearn.leaveArcade
import com.soteriaforge.forgelearn.lesson
import com.soteriaforge.learner.R
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import kotlin.math.roundToInt

/** What the Arcade shows. Null parts are still loading (or failed quietly). */
data class ArcadeData(
    val games: ArcadeGames? = null,
    val daily: ArcadeDaily? = null,
    val standings: ArcadeStandings? = null,
    val profile: ArcadeProfile? = null,
    val error: String? = null,
)

/**
 * Forge Arcade: today's daily challenge, the cabinets (ranked training games) with this
 * season's best run, the season standings, and the learner's choice to appear on the
 * public boards. The Android version of the web's arcade page and the iPad ArcadeView.
 *
 * A game is a lesson, so Play hands it to [onPlay] and the shell opens the same player a
 * course would. Scores come from the server's replay of the run, never from a clock:
 * nothing here rewards rushing a safety procedure.
 *
 * @param onPlay the lesson to play, and "daily" when it's today's challenge run.
 * @param reloadKey changes when the learner comes back from a game, so best scores update.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ArcadeScreen(
    reloadKey: Int,
    onOpenCourse: (String) -> Unit,
    onPlay: (CourseOutline.LessonSummary, String?) -> Unit,
) {
    val env = learnEnv()
    val scope = rememberCoroutineScope()
    var data by remember { mutableStateOf(ArcadeData()) }
    var category by rememberSaveable { mutableStateOf(ArcadeGames.ALL) }
    var refreshing by remember { mutableStateOf(false) }
    var reload by remember { mutableIntStateOf(0) }
    var opening by remember { mutableStateOf(false) }
    var boardsError by remember { mutableStateOf<String?>(null) }

    val needsConnection = stringResource(R.string.arcade_needs_connection)
    val loadFailed = stringResource(R.string.arcade_load_failed)
    LaunchedEffect(reload, reloadKey) {
        coroutineScope {
            // Only the game list matters for an error; the rest are extras that simply
            // don't show when they can't be had.
            val today = async { runCatching { env.learn.arcadeDaily() }.getOrNull() }
            val board = async { runCatching { env.learn.arcadeStandings() }.getOrNull() }
            val me = async { runCatching { env.learn.arcadeProfile() }.getOrNull() }
            val games = try {
                Result.success(env.learn.arcadeGames())
            } catch (e: ApiException) {
                Result.failure(e)
            }
            val failure = games.exceptionOrNull() as? ApiException
            data = ArcadeData(
                games = games.getOrNull() ?: data.games,
                daily = today.await(),
                standings = board.await(),
                profile = me.await(),
                error = failure?.let { if (it.isOffline) needsConnection else loadFailed },
            )
        }
        refreshing = false
    }

    val openFailed = stringResource(R.string.game_open_failed)
    fun play(lessonId: String, title: String, challenge: String?) = scope.launch {
        opening = true
        try {
            // The lesson's type decides the player (Unity and cmi5 full screen, a quiz on
            // the lesson screen), so ask for it before opening.
            val detail = env.learn.lesson(lessonId)
            onPlay(CourseOutline.LessonSummary(id = lessonId, title = title, contentType = detail.contentType), challenge)
        } catch (e: ApiException) {
            data = data.copy(error = if (e.isOffline) needsConnection else openFailed)
        } finally {
            opening = false
        }
    }

    val joinFailed = stringResource(R.string.boards_join_failed)
    val leaveFailed = stringResource(R.string.boards_leave_failed)
    fun join() = scope.launch {
        boardsError = null
        try {
            val profile = env.learn.joinArcade(confirmAdult = true)
            data = data.copy(profile = profile, standings = runCatching { env.learn.arcadeStandings() }.getOrNull() ?: data.standings)
        } catch (e: ApiException) {
            // The server explains refusals in words ("Your profile needs a last name").
            boardsError = if (e.status in 400..499) e.message else joinFailed
        }
    }

    fun leave(erase: Boolean) = scope.launch {
        boardsError = null
        try {
            env.learn.leaveArcade(erase)
            reload++
        } catch (e: ApiException) {
            boardsError = leaveFailed
        }
    }

    PullToRefreshBox(isRefreshing = refreshing, onRefresh = { refreshing = true; reload++ }, modifier = Modifier.fillMaxSize()) {
        ArcadeContent(
            data = data,
            category = category,
            opening = opening,
            boardsError = boardsError,
            onCategory = { category = it },
            onPlay = ::play,
            onOpenCourse = onOpenCourse,
            onJoin = ::join,
            onLeave = ::leave,
        )
    }
}

/** The Arcade drawn from [data]; no loading of its own. */
@Composable
fun ArcadeContent(
    data: ArcadeData,
    category: String,
    opening: Boolean,
    boardsError: String?,
    onCategory: (String) -> Unit,
    onPlay: (lessonId: String, title: String, challenge: String?) -> Unit,
    onOpenCourse: (String) -> Unit,
    onJoin: () -> Unit,
    onLeave: (erase: Boolean) -> Unit,
) {
    Column(
        Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .safeDrawingPadding()
            .padding(24.dp)
            .widthIn(max = 1000.dp),
        verticalArrangement = Arrangement.spacedBy(16.dp),
    ) {
        ScreenTitle(stringResource(R.string.nav_arcade))
        HelpText(stringResource(R.string.arcade_intro))
        data.error?.let { ErrorText(it) }
        data.daily?.let { DailyCard(it, opening, onPlay) }
        Cabinets(data.games, category, opening, data.error != null, onCategory, onPlay, onOpenCourse)
        data.standings?.let { Standings(it) }
        data.profile?.let { BoardsChoice(it, boardsError, onJoin, onLeave) }
    }
}

@Composable
private fun DailyCard(daily: ArcadeDaily, opening: Boolean, onPlay: (String, String, String?) -> Unit) {
    val game = daily.game ?: return
    // The one dark card on the page, like the web's attract screen, so today's run
    // stands out from the cabinets below it.
    Column(
        Modifier
            .fillMaxWidth()
            .background(brandColor(BrandToken.Charcoal), MaterialTheme.shapes.large)
            .padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Text(stringResource(R.string.daily_challenge, daily.day).uppercase(), style = MaterialTheme.typography.labelMedium, color = Color.White.copy(alpha = 0.8f))
        Text(game.title, style = MaterialTheme.typography.headlineSmall, color = Color.White)
        Text(stringResource(R.string.daily_rules), style = MaterialTheme.typography.bodyMedium, color = Color.White.copy(alpha = 0.85f))
        val lessonId = daily.lessonId
        if (lessonId != null) {
            Button(onClick = { onPlay(lessonId, game.title, "daily") }, enabled = !opening) {
                Text(stringResource(if (daily.rankedAttemptUsed == true) R.string.practice else R.string.press_start))
            }
        } else {
            Text(stringResource(R.string.not_in_your_courses), style = MaterialTheme.typography.bodyMedium, color = Color.White.copy(alpha = 0.85f))
        }
    }
}

@Composable
private fun Cabinets(
    games: ArcadeGames?,
    category: String,
    opening: Boolean,
    failed: Boolean,
    onCategory: (String) -> Unit,
    onPlay: (String, String, String?) -> Unit,
    onOpenCourse: (String) -> Unit,
) {
    SectionTitle(stringResource(R.string.cabinets))
    Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        ArcadeGames.CATEGORIES.forEach { id ->
            FilterChip(selected = category == id, onClick = { onCategory(id) }, label = { Text(categoryText(id)) })
        }
    }
    if (games == null) {
        if (!failed) Loading()
        return
    }
    val shown = games.inCategory(category)
    if (shown.isEmpty()) HelpText(stringResource(R.string.no_simulators))
    AdaptiveGrid(shown) { game -> Cabinet(game, opening, onPlay, onOpenCourse) }
}

@Composable
private fun Cabinet(game: ArcadeGames.Game, opening: Boolean, onPlay: (String, String, String?) -> Unit, onOpenCourse: (String) -> Unit) {
    // Today's game gets a thicker brand-coloured edge, as on the web.
    val edge = if (game.daily) BorderStroke(2.dp, MaterialTheme.colorScheme.primary) else BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
    OutlinedCard(Modifier.fillMaxWidth(), border = edge) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(categoryText(game.category).uppercase(), style = MaterialTheme.typography.labelSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Text(game.title, style = MaterialTheme.typography.titleMedium)
            val best = game.best
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                if (best != null) {
                    val score = best.score.roundToInt()
                    val label = stringResource(R.string.best_score, score)
                    // Six digits with leading zeros, the arcade-cabinet look of the web page.
                    Text(
                        score.toString().padStart(6, '0'),
                        fontFamily = FontFamily.Monospace,
                        fontWeight = FontWeight.Bold,
                        style = MaterialTheme.typography.titleLarge,
                        color = MaterialTheme.colorScheme.primary,
                        modifier = Modifier.semantics { contentDescription = label },
                    )
                    if (best.clean) Tag(stringResource(R.string.clean_run), brandColor(BrandToken.Success))
                } else {
                    Text(stringResource(R.string.not_played_season), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
            if (game.daily) Tag(stringResource(R.string.todays_challenge))
            val lessonId = game.lessonId
            val courseId = game.courseId
            when {
                game.canPlay && lessonId != null -> Button(onClick = { onPlay(lessonId, game.title, null) }, enabled = !opening) {
                    Text(stringResource(R.string.play))
                }
                courseId != null -> TextButton(onClick = { onOpenCourse(courseId) }) { Text(stringResource(R.string.open_course)) }
            }
        }
    }
}

@Composable
private fun Standings(standings: ArcadeStandings) {
    ForgeCard {
        SectionTitle(stringResource(R.string.season_standings))
        if (standings.top.isEmpty()) HelpText(stringResource(R.string.nobody_on_boards))
        standings.top.forEach { row ->
            Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.semantics(mergeDescendants = true) {}) {
                Text("${row.rank}", style = MaterialTheme.typography.titleMedium, color = MaterialTheme.colorScheme.primary, modifier = Modifier.width(36.dp))
                Column(Modifier.weight(1f)) {
                    Text(row.handle, style = MaterialTheme.typography.bodyLarge)
                    if (row.crew.isNotBlank()) Text(row.crew, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                Text(stringResource(R.string.points, row.points.roundToInt()), style = MaterialTheme.typography.bodyMedium)
            }
        }
        standings.me?.summary?.let { Text(stringResource(R.string.your_place, it), color = MaterialTheme.colorScheme.onSurfaceVariant) }
    }
}

/**
 * Whether the learner's name shows on the public boards. Joining is opt-in, adults
 * only, and shows just a first initial and last name; leaving can also erase results.
 */
@Composable
private fun BoardsChoice(profile: ArcadeProfile, error: String?, onJoin: () -> Unit, onLeave: (Boolean) -> Unit) {
    var adult by rememberSaveable { mutableStateOf(false) }
    var confirmLeave by remember { mutableStateOf(false) }
    ForgeCard {
        SectionTitle(stringResource(R.string.boards_title))
        val handle = profile.handle
        when {
            !profile.tenantAllowsBoards -> HelpText(
                stringResource(if (profile.tenantInLeague == true) R.string.boards_off_league else R.string.boards_off),
            )
            handle != null -> {
                Text(stringResource(R.string.on_boards_as, handle))
                TextButton(
                    onClick = { confirmLeave = true },
                    colors = ButtonDefaults.textButtonColors(contentColor = MaterialTheme.colorScheme.error),
                ) { Text(stringResource(R.string.leave_boards)) }
            }
            profile.name.isBlank() -> HelpText(stringResource(R.string.boards_need_name))
            else -> {
                HelpText(stringResource(R.string.boards_optional, profile.name))
                // The whole row toggles, so the target is big enough for a gloved thumb.
                Row(
                    verticalAlignment = Alignment.CenterVertically,
                    modifier = Modifier.toggleable(value = adult, role = Role.Checkbox, onValueChange = { adult = it }),
                ) {
                    Checkbox(checked = adult, onCheckedChange = null)
                    Text(stringResource(R.string.i_am_18))
                }
                Button(onClick = onJoin, enabled = adult) { Text(stringResource(R.string.show_me_as, profile.name)) }
            }
        }
        error?.let { ErrorText(it) }
    }
    if (confirmLeave) {
        AlertDialog(
            onDismissRequest = { confirmLeave = false },
            title = { Text(stringResource(R.string.leave_boards_title)) },
            text = {
                Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    TextButton(onClick = { confirmLeave = false; onLeave(false) }) { Text(stringResource(R.string.leave_boards)) }
                    TextButton(
                        onClick = { confirmLeave = false; onLeave(true) },
                        colors = ButtonDefaults.textButtonColors(contentColor = MaterialTheme.colorScheme.error),
                    ) { Text(stringResource(R.string.leave_and_erase)) }
                }
            },
            confirmButton = {},
            dismissButton = { TextButton(onClick = { confirmLeave = false }) { Text(stringResource(R.string.cancel)) } },
        )
    }
}

/** A category's name; one this build doesn't know yet is shown as the server wrote it. */
@Composable
private fun categoryText(id: String): String = when (id) {
    ArcadeGames.ALL -> stringResource(R.string.cat_all)
    "construction" -> stringResource(R.string.cat_construction)
    "general-industry" -> stringResource(R.string.cat_general_industry)
    "equipment" -> stringResource(R.string.cat_equipment)
    "cross-industry" -> stringResource(R.string.cat_cross_industry)
    else -> id.replace('-', ' ').replaceFirstChar { it.uppercase() }
}
