package com.soteriaforge.learner.ui

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.soteriaforge.forgeapi.ApiException
import com.soteriaforge.forgelearn.CourseOutline
import com.soteriaforge.forgelearn.course
import com.soteriaforge.forgelearn.enroll
import com.soteriaforge.learner.R
import kotlinx.coroutines.launch

/**
 * A course's outline: its modules and lessons with what's done, "Save for offline" when the
 * author allows it, and a tap opens a lesson. Opening a published course you aren't in yet
 * enrolls you, as on the web (the server never resets progress, so it's safe to repeat).
 * Without a signal it shows the copy saved on this device.
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun CourseScreen(
    courseId: String,
    onOpenLesson: (CourseOutline.LessonSummary, CourseOutline) -> Unit,
    onBack: () -> Unit,
) {
    val env = learnEnv()
    val scope = rememberCoroutineScope()
    var outline by remember { mutableStateOf<CourseOutline?>(null) }
    var offline by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    var saved by remember { mutableStateOf<Set<String>>(emptySet()) }
    var saving by remember { mutableStateOf(false) }
    var saveNote by remember { mutableStateOf<String?>(null) }

    val notSaved = stringResource(R.string.course_not_saved)
    // Runs again each time the course comes back on screen after a lesson, so ticks catch up.
    LaunchedEffect(courseId) {
        error = null
        try {
            var fresh = env.learn.course(courseId)
            if (fresh.enrollment == null && fresh.status == "published") {
                env.learn.enroll(courseId)
                fresh = env.learn.course(courseId)
            }
            outline = fresh
            offline = false
            // Keep the outline so a saved course opens with no signal.
            if (fresh.availableOffline == true) env.library?.save(fresh)
        } catch (e: ApiException) {
            if (e.isOffline) {
                offline = true
                outline = env.library?.course(courseId)
                if (outline == null) error = notSaved
            } else {
                error = e.message
            }
        }
        saved = env.library?.savedLessonIds().orEmpty()
    }
    BackHandler(onBack = onBack)

    val savedText = stringResource(R.string.saved_offline_count)
    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text(outline?.title.orEmpty(), maxLines = 1) },
                navigationIcon = { TextButton(onClick = onBack) { Text(stringResource(R.string.back)) } },
            )
        },
    ) { padding ->
        val course = outline
        if (course == null) {
            Column(Modifier.fillMaxSize().padding(padding).padding(24.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                if (error != null) Text(error!!) else CircularProgressIndicator()
            }
            return@Scaffold
        }
        LazyColumn(
            Modifier.fillMaxSize().padding(padding),
            contentPadding = PaddingValues(20.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            item {
                Column(Modifier.widthIn(max = 920.dp).fillMaxWidth(), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text(course.title, style = MaterialTheme.typography.headlineSmall, modifier = Modifier.semantics { heading() })
                    course.summary?.takeIf { it.isNotBlank() }?.let { Text(it, color = MaterialTheme.colorScheme.onSurfaceVariant) }
                    course.enrollment?.progressPct?.let { pct ->
                        LinearProgressIndicator(progress = { (pct / 100).toFloat() }, modifier = Modifier.fillMaxWidth())
                        Text(stringResource(R.string.progress_pct, pct.toInt()), style = MaterialTheme.typography.bodySmall)
                    }
                    if (offline) Text(stringResource(R.string.offline_copy), color = MaterialTheme.colorScheme.onSurfaceVariant)
                    WhatsNew(course.version, course.changelog, course.enrollment?.completedVersion.orEmpty())
                    if (course.availableOffline == true && !offline && env.library != null && env.assets != null) {
                        SecondaryButton(stringResource(if (saving) R.string.saving_course else R.string.save_offline), enabled = !saving) {
                            scope.launch {
                                saving = true
                                saveNote = null
                                try {
                                    val count = env.library.download(course, env.learn, env.assets)
                                    saved = env.library.savedLessonIds()
                                    saveNote = String.format(savedText, count)
                                } catch (e: ApiException) {
                                    saveNote = e.message
                                } finally {
                                    saving = false
                                }
                            }
                        }
                        saveNote?.let { Text(it, style = MaterialTheme.typography.bodySmall) }
                    }
                }
            }
            course.modules.forEach { module ->
                item(key = "m-${module.id}") {
                    Text(
                        module.title,
                        style = MaterialTheme.typography.titleMedium,
                        modifier = Modifier.widthIn(max = 920.dp).fillMaxWidth().padding(top = 8.dp).semantics { heading() },
                    )
                }
                // Accessible stand-ins (a simulator's text version) are offered from inside the lesson.
                items(module.lessons.filter { it.alternativeFor == null }, key = { it.id }) { lesson ->
                    LessonRow(lesson, lesson.id in saved) { onOpenLesson(lesson, course) }
                }
            }
        }
    }
}

@Composable
private fun LessonRow(lesson: CourseOutline.LessonSummary, saved: Boolean, onClick: () -> Unit) {
    ForgeCard(Modifier.widthIn(max = 920.dp).heightIn(min = 48.dp).clickable(onClick = onClick)) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Text(if (lesson.completed == true) "✓" else "○", style = MaterialTheme.typography.titleLarge, color = MaterialTheme.colorScheme.primary)
            Column(Modifier.weight(1f)) {
                Text(lesson.title, style = MaterialTheme.typography.bodyLarge)
                val bits = listOfNotNull(
                    typeLabel(lesson.contentType),
                    lesson.estimatedMinutes?.takeIf { it > 0 }?.let { stringResource(R.string.minutes, it) },
                    if (saved) stringResource(R.string.saved_on_device) else null,
                )
                Text(bits.joinToString(" · "), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
    }
}

@Composable
private fun typeLabel(type: String): String = stringResource(
    when (type) {
        "slides" -> R.string.type_slides
        "video" -> R.string.type_video
        "game" -> R.string.type_game
        "quiz" -> R.string.type_quiz
        "scorm", "cmi5" -> R.string.type_interactive
        "unity" -> R.string.type_sim
        "signoff" -> R.string.type_signoff
        else -> R.string.type_link
    },
)
