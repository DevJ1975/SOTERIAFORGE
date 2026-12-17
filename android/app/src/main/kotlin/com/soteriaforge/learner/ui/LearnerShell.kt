package com.soteriaforge.learner.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Icon
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.adaptive.navigationsuite.NavigationSuiteScaffold
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.soteriaforge.forgeapi.Me
import com.soteriaforge.forgelearn.AppUpdateStatus
import com.soteriaforge.forgelearn.CourseFolder
import com.soteriaforge.forgelearn.CourseOutline
import com.soteriaforge.forgelearn.PackageKind
import com.soteriaforge.forgelearn.catalog
import com.soteriaforge.forgelearn.courseFolders
import com.soteriaforge.learner.HomeData
import com.soteriaforge.learner.R

enum class Section(val label: Int, val icon: Int) {
    Home(R.string.nav_home, R.drawable.ic_home),
    Training(R.string.nav_training, R.drawable.ic_training),
    Account(R.string.nav_account, R.drawable.ic_account),
}

/**
 * The signed-in app. NavigationSuiteScaffold picks the navigation for the window, not the
 * device: a bottom bar on a phone or a folded Fold, a side rail on a tablet, an open Fold
 * or a DeX window. Opening the Fold mid-lesson just swaps the bar for the rail.
 */
@Composable
fun LearnerShell(
    me: Me,
    home: HomeData,
    update: AppUpdateStatus,
    updateNote: String?,
    versionName: String,
    onRefresh: () -> Unit,
    onOpenStore: () -> Unit,
    onSignOut: () -> Unit,
) {
    var section by rememberSaveable { mutableStateOf(Section.Home) }
    // What's open on top of the sections: a course outline, then a lesson from it. Plain
    // state rather than a navigation library: the app has three levels, and the activity
    // survives folding and rotation (configChanges), so nothing is lost.
    var courseId by rememberSaveable { mutableStateOf<String?>(null) }
    var open by remember { mutableStateOf<Pair<CourseOutline.LessonSummary, CourseOutline>?>(null) }

    val lesson = open
    if (lesson != null) {
        val (summary, outline) = lesson
        val close = { open = null; onRefresh() }
        val kind = PackageKind.of(summary.contentType)
        if (kind != null) {
            // SCORM, cmi5 and Unity bring their own full-screen player.
            PackagePlayer(summary, kind, onClose = close)
        } else {
            val next = outline.lessonAfter(summary.id)
            LessonScreen(summary, next, onNext = { open = it to outline }, onClose = close)
        }
        return
    }
    courseId?.let { id ->
        CourseScreen(id, onOpenLesson = { l, c -> open = l to c }, onBack = { courseId = null })
        return
    }

    NavigationSuiteScaffold(
        navigationSuiteItems = {
            Section.entries.forEach { entry ->
                item(
                    selected = section == entry,
                    onClick = { section = entry },
                    icon = { Icon(painterResource(entry.icon), contentDescription = null) },
                    label = { Text(stringResource(entry.label)) },
                )
            }
        },
    ) {
        Surface(color = MaterialTheme.colorScheme.background, modifier = Modifier.fillMaxSize()) {
            when (section) {
                Section.Home -> HomeScreen(me, home, update, updateNote, onRefresh, onOpenStore) { courseId = it }
                Section.Training -> TrainingScreen(home) { courseId = it }
                Section.Account -> AccountScreen(me, versionName, onSignOut)
            }
        }
    }
}

/**
 * Every course the learner is in, then the organization's training programs (course
 * folders) so they can start something new. A tap opens the course outline.
 */
@Composable
fun TrainingScreen(home: HomeData, onOpenCourse: (String) -> Unit) {
    val env = LocalLearn.current
    val folders by produceState(emptyList<CourseFolder>(), env) {
        value = env?.let { runCatching { it.learn.courseFolders() }.getOrNull() }.orEmpty()
    }
    val catalog by produceState(emptyMap<String, String>(), env) {
        value = env?.let { runCatching { it.learn.catalog() }.getOrNull() }.orEmpty().associate { it.id to it.title }
    }
    LazyColumn(
        modifier = Modifier.fillMaxSize().safeDrawingPadding(),
        contentPadding = androidx.compose.foundation.layout.PaddingValues(24.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        item {
            Text(stringResource(R.string.nav_training), style = MaterialTheme.typography.headlineMedium, modifier = Modifier.semantics { heading() })
        }
        if (home.loaded && home.enrollments.isEmpty()) {
            item { Text(stringResource(R.string.training_empty), color = MaterialTheme.colorScheme.onSurfaceVariant) }
        }
        items(home.enrollments, key = { it.id }) { item ->
            ForgeCard(Modifier.widthIn(max = 900.dp).clickable { onOpenCourse(item.courseId) }) {
                Text(item.course.title, style = MaterialTheme.typography.titleMedium)
                LinearProgressIndicator(progress = { item.progressPct / 100f }, modifier = Modifier.fillMaxWidth())
                Text(
                    if (item.isDone) stringResource(R.string.done) else stringResource(R.string.progress_pct, item.progressPct),
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
        if (folders.isNotEmpty()) {
            item {
                Text(stringResource(R.string.programs), style = MaterialTheme.typography.titleLarge, modifier = Modifier.padding(top = 12.dp).semantics { heading() })
            }
            items(folders, key = { "f-" + it.id }) { folder ->
                ForgeCard(Modifier.widthIn(max = 900.dp)) {
                    Text(folder.title, style = MaterialTheme.typography.titleMedium)
                    if (folder.summary.isNotBlank()) Text(folder.summary, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    folder.totalMinutes?.let { Text(stringResource(R.string.minutes, it), style = MaterialTheme.typography.bodySmall) }
                    folder.courses.forEach { entry ->
                        val title = catalog[entry.courseId] ?: return@forEach
                        TextButton(onClick = { onOpenCourse(entry.courseId) }) { Text("›  $title") }
                    }
                }
            }
        }
    }
}

@Composable
fun AccountScreen(me: Me, versionName: String, onSignOut: () -> Unit) {
    Column(
        Modifier.fillMaxSize().safeDrawingPadding().padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text(stringResource(R.string.nav_account), style = MaterialTheme.typography.headlineMedium, modifier = Modifier.semantics { heading() })
        ForgeCard(Modifier.widthIn(max = 560.dp)) {
            val name = me.member.displayName ?: me.member.email ?: me.member.username ?: ""
            Text(stringResource(R.string.signed_in_as, name), style = MaterialTheme.typography.titleMedium)
            me.tenant?.let { Text(stringResource(R.string.organization, it.name), color = MaterialTheme.colorScheme.onSurfaceVariant) }
        }
        Column(Modifier.widthIn(max = 560.dp)) { SecondaryButton(stringResource(R.string.sign_out), onClick = onSignOut) }
        Text(stringResource(R.string.app_version, versionName), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

/** Full screen when the server says this build is too old to keep going. */
@Composable
fun UpdateRequiredScreen(onOpenStore: () -> Unit) {
    SignInFrame(stringResource(R.string.update_required_title), stringResource(R.string.update_required_body)) {
        PrimaryButton(stringResource(R.string.update_open), onClick = onOpenStore)
    }
}

/** While we check whether saved tokens still work: the brand background, nothing else. */
@Composable
fun StartingScreen() {
    Surface(color = MaterialTheme.colorScheme.background, modifier = Modifier.fillMaxSize()) {
        Column(horizontalAlignment = Alignment.CenterHorizontally) {}
    }
}
