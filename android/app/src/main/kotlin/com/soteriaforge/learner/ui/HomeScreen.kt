package com.soteriaforge.learner.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.background
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.soteriaforge.forgeapi.Me
import com.soteriaforge.forgelearn.AppUpdateStatus
import com.soteriaforge.forgelearn.MyEnrollment
import com.soteriaforge.forgelearn.ScoreCard
import com.soteriaforge.forgelearn.continueCourse
import com.soteriaforge.forgelearn.dueSoon
import com.soteriaforge.learner.HomeData
import com.soteriaforge.learner.R
import java.time.LocalDate
import java.time.LocalTime
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle

/**
 * Home: a greeting, the course to pick up where you left off, the score card and what's
 * due. Mirrors the web Home and the iPhone app and, like them, shows only real data: an
 * empty state beats a made-up schedule.
 *
 * Two columns once the window is 840dp wide (a tablet, an open Fold, DeX), one otherwise.
 */
@Composable
fun HomeScreen(
    me: Me,
    home: HomeData,
    update: AppUpdateStatus,
    updateNote: String?,
    onRefresh: () -> Unit,
    onOpenStore: () -> Unit,
    onOpenCourse: (String) -> Unit,
    onJoinClass: (() -> Unit)? = null,
    unread: Int = 0,
    onOpenMessages: (() -> Unit)? = null,
) {
    BoxWithConstraints(Modifier.fillMaxSize()) {
        val wide = maxWidth >= 840.dp
        Column(
            Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .safeDrawingPadding()
                .padding(24.dp)
                .widthIn(max = 1100.dp),
            verticalArrangement = Arrangement.spacedBy(20.dp),
        ) {
            Row(verticalAlignment = Alignment.Top) {
                Box(Modifier.weight(1f)) { Greeting(me) }
                onOpenMessages?.let { MessagesBell(unread, it) }
            }
            if (home.offline) {
                Text(stringResource(R.string.offline_banner), color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
            if (update is AppUpdateStatus.Available) {
                ForgeCard {
                    Text(stringResource(R.string.update_ready, update.version), style = MaterialTheme.typography.titleMedium)
                    updateNote?.let { Text(it, color = MaterialTheme.colorScheme.onSurfaceVariant) }
                    TextButton(onClick = onOpenStore) { Text(stringResource(R.string.update_open)) }
                }
            }
            val next = remember(home.enrollments) { home.enrollments.continueCourse() }
            if (wide) {
                Row(horizontalArrangement = Arrangement.spacedBy(20.dp)) {
                    Column(Modifier.weight(1f)) { ContinueCard(next, home.loaded, onOpenCourse) }
                    Column(Modifier.width(320.dp)) { home.score?.let { ScoreCardView(it) } }
                }
            } else {
                ContinueCard(next, home.loaded, onOpenCourse)
                home.score?.let { ScoreCardView(it) }
            }
            onJoinClass?.let { JoinClassCard(it) }
            DueSoon(home.enrollments.dueSoon(), onOpenCourse)
            TextButton(onClick = onRefresh) { Text(stringResource(R.string.refresh)) }
        }
    }
}

@Composable
private fun Greeting(me: Me) {
    val hour = LocalTime.now().hour
    val part = stringResource(
        when {
            hour < 12 -> R.string.good_morning
            hour < 18 -> R.string.good_afternoon
            else -> R.string.good_evening
        },
    )
    val first = me.member.displayName?.trim()?.split(' ')?.firstOrNull()?.takeIf { it.isNotEmpty() }
    Column(Modifier.semantics(mergeDescendants = true) {}) {
        Text(
            if (first != null) stringResource(R.string.greeting_name, part, first) else part,
            style = MaterialTheme.typography.headlineMedium,
            modifier = Modifier.semantics { heading() },
        )
        Text(
            LocalDate.now().format(DateTimeFormatter.ofLocalizedDate(FormatStyle.FULL)),
            color = MaterialTheme.colorScheme.onSurfaceVariant,
        )
    }
}

@Composable
private fun ContinueCard(next: MyEnrollment?, loaded: Boolean, onOpenCourse: (String) -> Unit) {
    ForgeCard(Modifier.clickable(enabled = next != null) { next?.let { onOpenCourse(it.courseId) } }) {
        Eyebrow(stringResource(R.string.continue_title))
        if (next == null) {
            if (loaded) Text(stringResource(R.string.nothing_to_continue), color = MaterialTheme.colorScheme.onSurfaceVariant)
            return@ForgeCard
        }
        Text(next.course.title, style = MaterialTheme.typography.titleLarge)
        next.nextLesson?.let { lesson ->
            val minutes = lesson.estimatedMinutes?.let { " · " + stringResource(R.string.minutes, it) }.orEmpty()
            Text(stringResource(R.string.next_lesson, lesson.title) + minutes, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        LinearProgressIndicator(progress = { next.progressPct / 100f }, modifier = Modifier.fillMaxWidth())
        Text(stringResource(R.string.progress_pct, next.progressPct), style = MaterialTheme.typography.bodySmall)
    }
}

@Composable
private fun ScoreCardView(score: ScoreCard) {
    ForgeCard {
        Eyebrow(stringResource(R.string.score_title))
        Row(verticalAlignment = Alignment.Bottom, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Text(stringResource(R.string.level, score.level), style = MaterialTheme.typography.titleLarge)
            Text(stringResource(R.string.xp_total, score.totalXp), color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        LinearProgressIndicator(progress = { score.levelFraction }, modifier = Modifier.fillMaxWidth())
        val streak = stringResource(R.string.streak, score.streakDays)
        Text(streak)
        StreakStrip(score.strip, streak)
        score.crew?.let { Text(stringResource(R.string.crew, it.name), color = MaterialTheme.colorScheme.onSurfaceVariant) }
    }
}

/** Fourteen dots, oldest first, today last: filled on days with any XP. */
@Composable
internal fun StreakStrip(days: List<Boolean>, description: String) {
    Row(
        horizontalArrangement = Arrangement.spacedBy(4.dp),
        modifier = Modifier.semantics { contentDescription = description },
    ) {
        days.forEach { active ->
            Spacer(
                Modifier
                    .size(12.dp)
                    .background(
                        if (active) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outline,
                        CircleShape,
                    ),
            )
        }
    }
}

@Composable
private fun DueSoon(items: List<MyEnrollment>, onOpenCourse: (String) -> Unit) {
    if (items.isEmpty()) return
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text(stringResource(R.string.due_soon), style = MaterialTheme.typography.titleMedium, modifier = Modifier.semantics { heading() })
        items.forEach { item ->
            ForgeCard(Modifier.clickable { onOpenCourse(item.courseId) }) {
                Text(item.course.title, style = MaterialTheme.typography.bodyLarge)
                Text(stringResource(R.string.due_on, formatDate(item.dueAt!!)), color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}

/** "2027-01-15" or a full timestamp -> the phone's own date style ("Jan 15, 2027"). */
internal fun formatDate(iso: String): String = runCatching {
    LocalDate.parse(iso.take(10)).format(DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM))
}.getOrDefault(iso.take(10))
