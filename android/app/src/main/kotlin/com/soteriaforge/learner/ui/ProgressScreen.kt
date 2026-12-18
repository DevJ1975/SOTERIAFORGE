package com.soteriaforge.learner.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedCard
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Text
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
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.soteriaforge.forgeapi.ApiException
import com.soteriaforge.forgelearn.Badge
import com.soteriaforge.forgelearn.CrewBoard
import com.soteriaforge.forgelearn.CrewBoardPeriod
import com.soteriaforge.forgelearn.MyEnrollment
import com.soteriaforge.forgelearn.ScoreCard
import com.soteriaforge.forgelearn.almostThere
import com.soteriaforge.forgelearn.badges
import com.soteriaforge.forgelearn.credential
import com.soteriaforge.forgelearn.crewBoard
import com.soteriaforge.forgelearn.finishedNewestFirst
import com.soteriaforge.forgelearn.saveCertificate
import com.soteriaforge.learner.R
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import kotlin.math.roundToInt

/** Everything My progress shows, loaded or not yet. Kept apart so tests can draw any state. */
data class ProgressData(
    val card: ScoreCard? = null,
    val finished: List<MyEnrollment> = emptyList(),
    /** Null while loading. */
    val badges: List<Badge>? = null,
    val error: String? = null,
)

/** The crew leaderboard for the chosen tab: loading, loaded, or failed. */
sealed interface BoardState {
    data object Loading : BoardState
    data class Loaded(val board: CrewBoard) : BoardState
    data object Failed : BoardState
}

/**
 * My progress: level and XP, the streak, the crew leaderboard, certificates for finished
 * courses, and earned badges with their signed credentials. The Android version of the
 * web's progress page and the iPad app's MyProgressView.
 *
 * Only crews are ranked here, never individual learners: a learner's own score stays
 * private to them and their instructor.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun ProgressScreen(enrollments: List<MyEnrollment>) {
    val env = learnEnv()
    val context = LocalContext.current
    val scope = rememberCoroutineScope()

    var data by remember { mutableStateOf(ProgressData()) }
    var period by rememberSaveable { mutableStateOf(CrewBoardPeriod.Weekly) }
    var board by remember { mutableStateOf<BoardState>(BoardState.Loading) }
    var refreshing by remember { mutableStateOf(false) }
    // Bumped by pull-to-refresh to load everything again.
    var reload by remember { mutableIntStateOf(0) }
    // The certificate or badge being fetched, so its button says "Opening…".
    var busy by remember { mutableStateOf<String?>(null) }
    var notice by remember { mutableStateOf<String?>(null) }

    val loadFailed = stringResource(R.string.progress_load_failed)
    LaunchedEffect(reload) {
        // The three calls run side by side; a missing badge list or course list shouldn't
        // hide the level card, so only the score card's failure shows an error.
        coroutineScope {
            val card = async { runCatching { env.learn.scoreCard() } }
            val badges = async { runCatching { env.learn.badges() } }
            val mine = async { runCatching { env.learn.enrollments() } }
            val score = card.await()
            data = ProgressData(
                card = score.getOrNull() ?: data.card,
                // Home's copy of the course list is the fallback when this one fails.
                finished = (mine.await().getOrNull() ?: enrollments).finishedNewestFirst(),
                badges = badges.await().getOrNull() ?: data.badges ?: emptyList(),
                error = if (score.isFailure && data.card == null) loadFailed else null,
            )
        }
        refreshing = false
    }
    LaunchedEffect(period, reload) {
        board = BoardState.Loading
        board = try {
            BoardState.Loaded(env.learn.crewBoard(period))
        } catch (e: ApiException) {
            BoardState.Failed
        }
    }

    val needsConnection = stringResource(R.string.certificate_needs_connection)
    val certFailed = stringResource(R.string.certificate_failed)
    val notSetUp = stringResource(R.string.credentials_not_set_up)
    val credFailed = stringResource(R.string.credential_failed)

    fun openCertificate(item: MyEnrollment) = scope.launch {
        busy = item.id
        notice = null
        try {
            val file = Sharing.newFile(context, "Certificate - ${item.course.title}.pdf")
            env.learn.saveCertificate(item.id, file)
            Sharing.open(context, file, "application/pdf")
        } catch (e: ApiException) {
            notice = if (e.isOffline) needsConnection else certFailed.format(item.course.title)
        } finally {
            busy = null
        }
    }

    fun shareCredential(badge: Badge, asFile: Boolean) = scope.launch {
        busy = badge.id
        notice = null
        try {
            val signed = env.learn.credential(badge.id)
            if (asFile) {
                // The signed file (a JWS) is what badge wallets import.
                val file = Sharing.newFile(context, "${badge.key}-credential.jwt")
                file.writeText(signed.jwt)
                Sharing.shareFile(context, file, "application/jwt")
            } else {
                Sharing.shareText(context, signed.verifyUrl)
            }
        } catch (e: ApiException) {
            // 503: the server has no signing key yet. The badge itself is still recorded.
            notice = if (e.status == 503) notSetUp else credFailed.format(badge.name)
        } finally {
            busy = null
        }
    }

    PullToRefreshBox(
        isRefreshing = refreshing,
        onRefresh = { refreshing = true; reload++ },
        modifier = Modifier.fillMaxSize(),
    ) {
        ProgressContent(
            data = data,
            period = period,
            board = board,
            busy = busy,
            notice = notice,
            onPeriod = { period = it },
            onCertificate = ::openCertificate,
            onShareLink = { shareCredential(it, asFile = false) },
            onSaveFile = { shareCredential(it, asFile = true) },
        )
    }
}

/** My progress drawn from [data]; no loading of its own. */
@Composable
fun ProgressContent(
    data: ProgressData,
    period: CrewBoardPeriod,
    board: BoardState,
    busy: String?,
    notice: String?,
    onPeriod: (CrewBoardPeriod) -> Unit,
    onCertificate: (MyEnrollment) -> Unit,
    onShareLink: (Badge) -> Unit,
    onSaveFile: (Badge) -> Unit,
) {
    BoxWithConstraints(Modifier.fillMaxSize()) {
        // Level and streak side by side once there's room (a tablet, an open Fold).
        val wide = maxWidth >= 600.dp
        Column(
            Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .safeDrawingPadding()
                .padding(24.dp)
                .widthIn(max = 1000.dp),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            ScreenTitle(stringResource(R.string.nav_progress))
            data.error?.let { ErrorText(it) }
            val card = data.card
            when {
                card != null && wide -> Row(horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                    Column(Modifier.weight(1f)) { LevelCard(card) }
                    Column(Modifier.weight(1f)) { StreakCard(card) }
                }
                card != null -> {
                    LevelCard(card)
                    StreakCard(card)
                }
                data.error == null -> Loading()
            }
            CrewBoardCard(period, board, onPeriod)
            Certificates(data.finished, busy, onCertificate)
            Badges(data.badges, busy, onShareLink, onSaveFile)
            notice?.let { HelpText(it) }
        }
    }
}

@Composable
private fun LevelCard(card: ScoreCard) {
    ForgeCard {
        Row(verticalAlignment = Alignment.Bottom) {
            SectionTitle(stringResource(R.string.level, card.level))
            Text(
                stringResource(R.string.xp_of, card.xpIntoLevel, card.xpToNext),
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
                modifier = Modifier.weight(1f).padding(start = 12.dp),
                textAlign = TextAlign.End,
            )
        }
        val toNext = stringResource(R.string.xp_toward_next)
        LinearProgressIndicator(
            progress = { card.levelFraction },
            modifier = Modifier.fillMaxWidth().semantics { contentDescription = toNext },
        )
        HelpText(stringResource(R.string.xp_total_today, card.totalXp, card.todayXp))
    }
}

@Composable
private fun StreakCard(card: ScoreCard) {
    ForgeCard {
        SectionTitle(stringResource(R.string.pulse_streak))
        val streak = stringResource(R.string.streak, card.streakDays)
        Text(streak, style = MaterialTheme.typography.headlineSmall)
        StreakStrip(card.strip, streak)
    }
}

@Composable
private fun CrewBoardCard(period: CrewBoardPeriod, board: BoardState, onPeriod: (CrewBoardPeriod) -> Unit) {
    ForgeCard {
        SectionTitle(stringResource(R.string.crew_leaderboard))
        SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth()) {
            CrewBoardPeriod.entries.forEachIndexed { index, entry ->
                SegmentedButton(
                    selected = period == entry,
                    onClick = { onPeriod(entry) },
                    shape = SegmentedButtonDefaults.itemShape(index, CrewBoardPeriod.entries.size),
                ) { Text(stringResource(periodLabel(entry))) }
            }
        }
        HelpText(stringResource(R.string.crews_only))
        when (board) {
            BoardState.Loading -> Loading()
            BoardState.Failed -> ErrorText(stringResource(R.string.leaderboard_failed))
            is BoardState.Loaded -> {
                if (board.board.crews.isEmpty()) {
                    Text(stringResource(R.string.no_crew_yet), color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                board.board.crews.forEach { CrewRow(it) }
                if (board.board.scoring.isNotBlank()) {
                    Text(board.board.scoring, style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
    }
}

@Composable
private fun CrewRow(row: CrewBoard.Row) {
    val highlight = if (row.mine) MaterialTheme.colorScheme.primaryContainer else Color.Transparent
    val rankLabel = stringResource(R.string.rank, row.rank)
    Row(
        verticalAlignment = Alignment.CenterVertically,
        modifier = Modifier
            .fillMaxWidth()
            .background(highlight, RoundedCornerShape(8.dp))
            .padding(8.dp)
            .semantics(mergeDescendants = true) {},
    ) {
        Text(
            "${row.rank}",
            style = MaterialTheme.typography.titleMedium,
            color = MaterialTheme.colorScheme.primary,
            modifier = Modifier.width(36.dp).semantics { contentDescription = rankLabel },
        )
        Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(row.name, style = MaterialTheme.typography.bodyLarge)
                if (row.mine) Tag(stringResource(R.string.your_crew))
            }
            Text(stringResource(R.string.members, row.memberCount), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        Text(stringResource(R.string.xp_total, row.score.roundToInt()), style = MaterialTheme.typography.bodyLarge)
    }
}

@Composable
private fun Certificates(finished: List<MyEnrollment>, busy: String?, onOpen: (MyEnrollment) -> Unit) {
    // Nothing finished yet: no empty card, the badges below already say how to start.
    if (finished.isEmpty()) return
    ForgeCard {
        SectionTitle(stringResource(R.string.certificates))
        HelpText(stringResource(R.string.certificates_help))
        finished.forEach { item ->
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                Column(Modifier.weight(1f)) {
                    Text(item.course.title, style = MaterialTheme.typography.bodyLarge)
                    item.completedAt?.let {
                        Text(stringResource(R.string.completed_on, formatDate(it)), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    }
                }
                val label = stringResource(R.string.certificate_for, item.course.title)
                OutlinedButton(
                    onClick = { onOpen(item) },
                    enabled = busy == null,
                    modifier = Modifier.semantics { contentDescription = label },
                ) { Text(stringResource(if (busy == item.id) R.string.opening else R.string.certificate)) }
            }
        }
    }
}

@Composable
private fun Badges(badges: List<Badge>?, busy: String?, onShareLink: (Badge) -> Unit, onSaveFile: (Badge) -> Unit) {
    ForgeCard {
        SectionTitle(stringResource(R.string.badges_title))
        HelpText(stringResource(R.string.badges_help))
        if (badges == null) {
            Loading()
            return@ForgeCard
        }
        val earned = badges.filter { it.isEarned }
        if (earned.isEmpty()) Text(stringResource(R.string.no_badges_yet), color = MaterialTheme.colorScheme.onSurfaceVariant)
        AdaptiveGrid(earned) { badge -> BadgeCard(badge, busy, onShareLink, onSaveFile) }
        val next = badges.almostThere()
        if (next.isNotEmpty()) {
            Text(stringResource(R.string.almost_there), style = MaterialTheme.typography.titleMedium, modifier = Modifier.padding(top = 8.dp))
            next.forEach { badge ->
                val progress = badge.progress ?: return@forEach
                Text(badge.name, style = MaterialTheme.typography.bodyMedium)
                LinearProgressIndicator(progress = { progress.fraction }, modifier = Modifier.fillMaxWidth())
                Text(stringResource(R.string.n_of_m, progress.current, progress.target), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}

@Composable
private fun BadgeCard(badge: Badge, busy: String?, onShareLink: (Badge) -> Unit, onSaveFile: (Badge) -> Unit) {
    OutlinedCard(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(badge.name, style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f))
                if (badge.isCredential) Tag(stringResource(R.string.credential))
            }
            badge.earnedAt?.let {
                Text(stringResource(R.string.earned_on, formatDate(it)), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            if (badge.description.isNotBlank()) Text(badge.description, style = MaterialTheme.typography.bodyMedium)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedButton(onClick = { onShareLink(badge) }, enabled = busy == null) { Text(stringResource(R.string.share_link)) }
                OutlinedButton(onClick = { onSaveFile(badge) }, enabled = busy == null) { Text(stringResource(R.string.save_file)) }
            }
        }
    }
}

private fun periodLabel(period: CrewBoardPeriod) = when (period) {
    CrewBoardPeriod.Daily -> R.string.period_today
    CrewBoardPeriod.Weekly -> R.string.period_week
    CrewBoardPeriod.AllTime -> R.string.period_all_time
}

/** A screen's big title, matching Home and Account. */
@Composable
fun ScreenTitle(text: String) {
    Text(text, style = MaterialTheme.typography.headlineMedium, modifier = Modifier.semantics { heading() })
}

/** A spinner where a card's content will appear. */
@Composable
fun Loading() {
    CircularProgressIndicator(Modifier.padding(8.dp))
}
