package com.soteriaforge.learner.ui

import android.content.ActivityNotFoundException
import android.content.Intent
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.unit.dp
import androidx.core.net.toUri
import com.soteriaforge.forgebrand.BrandToken
import com.soteriaforge.forgelearn.Announcement
import com.soteriaforge.learner.R
import java.time.OffsetDateTime
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle

// Messages: announcements from the learner's company and from Soteria Forge. The same
// list the iPhone app's Messages tab shows (MessagesView.swift). Opening a message marks
// it read on this phone only; the bell on Home counts the rest.

/** What the shell needs to show Messages, gathered so LearnerShell takes one value. */
data class Inbox(
    val messages: List<Announcement> = emptyList(),
    val unread: Int = 0,
    val onLoad: () -> Unit = {},
    val onRead: (Collection<String>) -> Unit = {},
)

/** The bell at the top of Home, with the unread count. */
@Composable
fun MessagesBell(unread: Int, onOpen: () -> Unit) {
    val label = if (unread == 0) stringResource(R.string.messages_title)
    else pluralStringResource(R.plurals.messages_unread, unread, unread)
    IconButton(onClick = onOpen, modifier = Modifier.semantics { contentDescription = label }) {
        BadgedBox(badge = { if (unread > 0) Badge { Text(if (unread > 9) "9+" else unread.toString()) } }) {
            Icon(painterResource(R.drawable.ic_bell), contentDescription = null)
        }
    }
}

/**
 * @param openId a message to open straight away (from a tapped notification).
 */
@Composable
fun MessagesScreen(inbox: Inbox, openId: String?, onBack: () -> Unit) {
    BackHandler(onBack = onBack)
    LaunchedEffect(Unit) { inbox.onLoad() }
    var open by rememberSaveable(openId) { mutableStateOf(openId) }
    // Everything on screen counts as seen when the list is opened; the one tapped
    // open is marked as well, in case it arrived after.
    LaunchedEffect(inbox.messages) { if (inbox.messages.isNotEmpty()) inbox.onRead(inbox.messages.map { it.id }) }

    LazyColumn(
        Modifier.fillMaxSize().safeDrawingPadding(),
        contentPadding = PaddingValues(20.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        item {
            Row(verticalAlignment = Alignment.CenterVertically) {
                TextButton(onClick = onBack) { Text(stringResource(R.string.back)) }
                Text(stringResource(R.string.messages_title), style = MaterialTheme.typography.headlineMedium, modifier = Modifier.semantics { heading() })
            }
        }
        if (inbox.messages.isEmpty()) {
            item { Text(stringResource(R.string.messages_empty), color = MaterialTheme.colorScheme.onSurfaceVariant) }
        }
        items(inbox.messages, key = { it.id }) { message ->
            MessageCard(message, expanded = open == message.id) { open = if (open == message.id) null else message.id }
        }
    }
}

@Composable
private fun MessageCard(message: Announcement, expanded: Boolean, onToggle: () -> Unit) {
    val context = LocalContext.current
    // TalkBack says "expanded" or "collapsed", as for any other fold-out.
    val state = stringResource(if (expanded) R.string.expanded else R.string.collapsed)
    ForgeCard(Modifier.widthIn(max = 720.dp).clickable(onClick = onToggle).semantics { stateDescription = state }) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            if (message.fromForge) {
                Surface(shape = CircleShape, color = brandColor(BrandToken.Ember)) {
                    Box(Modifier.size(10.dp))
                }
            }
            Text(
                stringResource(if (message.fromForge) R.string.messages_from_forge else R.string.messages_from_company),
                style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
            Text(shortDate(message.createdAt), style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        Text(message.title, style = MaterialTheme.typography.titleMedium)
        Text(message.body, maxLines = if (expanded) Int.MAX_VALUE else 2)
        if (expanded && message.link.startsWith("https://")) {
            TextButton(onClick = {
                try {
                    context.startActivity(Intent(Intent.ACTION_VIEW, message.link.toUri()))
                } catch (e: ActivityNotFoundException) {
                    // No browser on a locked-down device: the text is still there to read.
                }
            }, modifier = Modifier.padding(top = 4.dp)) { Text(stringResource(R.string.messages_open_link)) }
        }
    }
}

/** "Dec 18, 2026" in the phone's language; the raw text if the server sent something odd. */
internal fun shortDate(iso: String): String = runCatching {
    OffsetDateTime.parse(iso).format(DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM))
}.getOrDefault(iso.take(10))
