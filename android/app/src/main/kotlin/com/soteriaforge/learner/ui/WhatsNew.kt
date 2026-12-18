package com.soteriaforge.learner.ui

import androidx.compose.animation.animateContentSize
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import com.soteriaforge.forgelearn.CourseRelease
import com.soteriaforge.forgelearn.CourseVersions
import com.soteriaforge.learner.R

/**
 * A course's version and "What's new" on its outline page (PR 136). Shows the newest
 * release's notes, folded away behind "See what changed"; someone who finished an older
 * version sees every change since then, already open, under "You finished version X".
 * Courses built in the admin app have no version and show nothing.
 *
 * The labels follow the app's language. The change notes themselves are written by
 * trainers in English and shown as written, the same as on the web.
 */
@Composable
fun WhatsNew(version: String, changelog: List<CourseRelease>, completedVersion: String) {
    if (version.isBlank()) return
    val finishedOlder = CourseVersions.finishedOlder(version, completedVersion)
    val shown = CourseVersions.releasesToShow(changelog, completedVersion)
    // Open from the start when there's something the learner hasn't seen.
    var open by rememberSaveable(version) { mutableStateOf(finishedOlder != null) }

    ForgeCard(Modifier.animateContentSize()) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(stringResource(R.string.whats_new), style = MaterialTheme.typography.titleMedium, modifier = Modifier.weight(1f))
            Tag(stringResource(R.string.version_n, version))
        }
        changelog.firstOrNull()?.date?.takeIf { it.isNotBlank() }?.let {
            HelpText(stringResource(R.string.updated_on, formatDate(it)))
        }
        if (CourseVersions.isDraft(version)) HelpText(stringResource(R.string.course_draft))
        finishedOlder?.let { Text(stringResource(R.string.you_finished_version, it)) }
        if (shown.isEmpty()) return@ForgeCard
        TextButton(onClick = { open = !open }) {
            Text(stringResource(if (open) R.string.hide_changes else R.string.see_changes))
        }
        if (!open) return@ForgeCard
        shown.forEach { release ->
            // With several releases, each gets its own small heading.
            if (shown.size > 1) {
                Text(
                    stringResource(R.string.version_on, release.version, formatDate(release.date)),
                    style = MaterialTheme.typography.titleSmall,
                )
            }
            release.changes.forEach { group ->
                Column(verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    Text(stringResource(sectionLabel(group.section)), style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)
                    group.items.forEach { Text("•  $it", style = MaterialTheme.typography.bodyMedium) }
                }
            }
        }
    }
}

/** The CHANGELOG.md headings in the learner's words (Added -> "New"). */
private fun sectionLabel(section: String) = when (section) {
    "Added" -> R.string.change_added
    "Fixed" -> R.string.change_fixed
    "Removed" -> R.string.change_removed
    else -> R.string.change_changed
}
