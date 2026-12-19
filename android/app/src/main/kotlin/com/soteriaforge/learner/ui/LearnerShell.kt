package com.soteriaforge.learner.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Icon
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.adaptive.navigationsuite.NavigationSuiteScaffold
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.soteriaforge.forgeapi.Me
import com.soteriaforge.forgelearn.AppLink
import com.soteriaforge.forgelearn.AppUpdateStatus
import com.soteriaforge.forgelearn.AvatarState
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
    Progress(R.string.nav_progress, R.drawable.ic_progress),
    Arcade(R.string.nav_arcade, R.drawable.ic_arcade),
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
    onAvatarChanged: (AvatarState) -> Unit,
    live: LiveControls = LiveControls(),
    inbox: Inbox = Inbox(),
    route: AppLink? = null,
    onRouteHandled: () -> Unit = {},
) {
    val context = LocalContext.current
    var section by rememberSaveable { mutableStateOf(Section.Home) }
    // Messages: null when closed, "" for the list, or the id of the message to open.
    var messagesOpen by rememberSaveable { mutableStateOf<String?>(null) }
    var helpOpen by rememberSaveable { mutableStateOf(false) }
    // The intro plays once per launch, then the tour once per person on this phone.
    var introDone by rememberSaveable { mutableStateOf(IntroGate.played) }
    var tourOpen by rememberSaveable { mutableStateOf(false) }
    // The join screen is a page of its own, opened from Home or Training (a sixth tab
    // would crowd a phone's bottom bar), or straight away by a join link.
    var joinOpen by rememberSaveable { mutableStateOf(false) }
    // "Check this device" (camera, microphone, class video), opened from the join page.
    var checkOpen by rememberSaveable { mutableStateOf(false) }
    // What's open on top of the sections: a course outline, then a lesson from it. Plain
    // state rather than a navigation library: the app has three levels, and the activity
    // survives folding and rotation (configChanges), so nothing is lost.
    var courseId by rememberSaveable { mutableStateOf<String?>(null) }
    var open by remember { mutableStateOf<Pair<CourseOutline.LessonSummary, CourseOutline>?>(null) }
    // A game started from the Arcade, with "daily" for today's challenge run. Kept apart
    // from [open] because it has no course outline around it (no "Next lesson").
    var playing by remember { mutableStateOf<Pair<CourseOutline.LessonSummary, String?>?>(null) }
    // Bumped when a game closes, so the Arcade loads the new best score.
    var arcadeReload by remember { mutableIntStateOf(0) }

    // A notification tap or a forgeimmersive:// link: close whatever is open on top and go
    // there. Join links never get here (the join screen takes them, through [live]).
    LaunchedEffect(route) {
        when (route) {
            is AppLink.Training -> {
                open = null; playing = null; helpOpen = false; messagesOpen = null
                section = Section.Training
                courseId = route.course
            }
            is AppLink.Messages -> {
                open = null; playing = null; helpOpen = false; courseId = null
                messagesOpen = route.id.orEmpty()
            }
            else -> Unit
        }
        if (route != null) onRouteHandled()
    }

    if (!introDone) {
        IntroSplash(onDone = {
            introDone = true
            if (!TourSeen.get(context, me.member.uid)) tourOpen = true
        })
        return
    }
    if (tourOpen) {
        AppTour(onDone = { TourSeen.set(context, me.member.uid); tourOpen = false })
        return
    }

    // In a live class, the class has the whole screen until the learner leaves.
    val liveSession = live.session
    if (liveSession != null && live.api != null) {
        ClassScreen(liveSession, live.api, onLeave = { live.onLeave(); joinOpen = false })
        return
    }
    if (checkOpen && live.api != null) {
        DeviceCheckScreen(live.api, onBack = { checkOpen = false })
        return
    }
    LaunchedEffect(live.pendingJoin) { if (live.pendingJoin != null) joinOpen = true }
    if (joinOpen || live.pendingJoin != null) {
        JoinClassScreen(
            live.join,
            live.pendingJoin,
            live.onJoin,
            onBack = { joinOpen = false; live.onClearError() },
            onCheckDevice = if (live.api != null) ({ checkOpen = true }) else null,
        )
        return
    }

    playing?.let { (game, challenge) ->
        val close = { playing = null; arcadeReload++; onRefresh() }
        val kind = PackageKind.of(game.contentType)
        if (kind != null) {
            PackagePlayer(game, kind, challenge = challenge, onClose = close)
        } else {
            // A lightning-round quiz or card game plays on the ordinary lesson screen.
            LessonScreen(game, next = null, onNext = {}, onClose = close)
        }
        return
    }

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
    messagesOpen?.let { id ->
        MessagesScreen(inbox, openId = id.ifEmpty { null }, onBack = { messagesOpen = null })
        return
    }
    if (helpOpen) {
        val name = me.member.displayName ?: me.member.email ?: me.member.username ?: ""
        HelpSupportScreen(onBack = { helpOpen = false }, onTour = { tourOpen = true }, accountName = name)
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
                Section.Home -> HomeScreen(
                    me, home, update, updateNote, onRefresh, onOpenStore, { courseId = it },
                    onJoinClass = { joinOpen = true },
                    unread = inbox.unread,
                    onOpenMessages = { messagesOpen = "" },
                )
                Section.Training -> TrainingScreen(home, onJoinClass = { joinOpen = true }) { courseId = it }
                Section.Progress -> ProgressScreen(home.enrollments)
                Section.Arcade -> ArcadeScreen(
                    reloadKey = arcadeReload,
                    onOpenCourse = { courseId = it },
                    onPlay = { lesson, challenge -> playing = lesson to challenge },
                )
                Section.Account -> AccountScreen(me, versionName, onSignOut, onAvatarChanged, onHelp = { helpOpen = true })
            }
        }
    }
}

/**
 * Every course the learner is in, then the organization's training programs (course
 * folders) so they can start something new. A tap opens the course outline.
 */
@Composable
fun TrainingScreen(home: HomeData, onJoinClass: (() -> Unit)? = null, onOpenCourse: (String) -> Unit) {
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
        onJoinClass?.let { join -> item { Box(Modifier.widthIn(max = 900.dp)) { JoinClassCard(join) } } }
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

/**
 * Account: who is signed in, their profile picture, and sign-out. Scrolls, because the
 * picture picker is tall on a folded phone.
 */
@Composable
fun AccountScreen(
    me: Me,
    versionName: String,
    onSignOut: () -> Unit,
    onAvatarChanged: (AvatarState) -> Unit,
    onHelp: () -> Unit = {},
) {
    Column(
        Modifier.fillMaxSize().verticalScroll(rememberScrollState()).safeDrawingPadding().padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text(stringResource(R.string.nav_account), style = MaterialTheme.typography.headlineMedium, modifier = Modifier.semantics { heading() })
        ForgeCard(Modifier.widthIn(max = 560.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(16.dp)) {
                AvatarImage(me, size = 64.dp)
                Column {
                    val name = me.member.displayName ?: me.member.email ?: me.member.username ?: ""
                    Text(stringResource(R.string.signed_in_as, name), style = MaterialTheme.typography.titleMedium)
                    me.tenant?.let { Text(stringResource(R.string.organization, it.name), color = MaterialTheme.colorScheme.onSurfaceVariant) }
                }
            }
        }
        ForgeCard(Modifier.widthIn(max = 560.dp)) { AvatarPicker(me, onAvatarChanged) }
        Column(Modifier.widthIn(max = 560.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            SecondaryButton(stringResource(R.string.support_title), onClick = onHelp)
            SecondaryButton(stringResource(R.string.sign_out), onClick = onSignOut)
        }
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
