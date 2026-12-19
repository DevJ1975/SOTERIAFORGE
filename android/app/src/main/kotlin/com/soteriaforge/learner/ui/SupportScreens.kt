package com.soteriaforge.learner.ui

import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.os.Build
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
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
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalResources
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.core.net.toUri
import com.soteriaforge.forgeapi.ApiException
import com.soteriaforge.forgebrand.BrandToken
import com.soteriaforge.forgelearn.SupportOptions
import com.soteriaforge.forgelearn.SupportThread
import com.soteriaforge.forgelearn.SupportTicket
import com.soteriaforge.forgelearn.forList
import com.soteriaforge.forgelearn.myTickets
import com.soteriaforge.forgelearn.openTicket
import com.soteriaforge.forgelearn.reply
import com.soteriaforge.forgelearn.supportOptions
import com.soteriaforge.forgelearn.ticket
import com.soteriaforge.learner.BuildConfig
import com.soteriaforge.learner.R
import kotlinx.coroutines.launch

// Help & support, opened from Account: the public help center, the app tour again, the
// learner's support tickets, privacy and terms, and "Delete my account". The Android
// version of the web's /support pages and the iPhone app's SupportViews.swift.
//
// Each screen is two parts: a loader that talks to the server, and a content composable
// that only draws what it is given (the screen tests use the content parts).

/** `https://www.<site>/<path>`: the website that goes with this API (soteriaforge.online). */
fun forgePage(path: String, webOrigin: String?): String {
    val root = webOrigin?.removePrefix("https://")?.removePrefix("www.")?.substringBefore('/')
        ?.takeIf { it.isNotBlank() } ?: "soteriaforge.online"
    return "https://www.$root/$path"
}

/**
 * What a ticket says it was sent from. The server keeps the request's User-Agent as the
 * ticket's device, so support can tell a Galaxy Tab ticket from a browser one.
 */
fun deviceLine(): String =
    "Forge Immersive Android ${BuildConfig.VERSION_NAME} (${BuildConfig.VERSION_CODE}); " +
        "Android ${Build.VERSION.RELEASE}; ${Build.MANUFACTURER} ${Build.MODEL}"

internal fun openWeb(context: Context, url: String): Boolean = try {
    context.startActivity(Intent(Intent.ACTION_VIEW, url.toUri()))
    true
} catch (e: ActivityNotFoundException) {
    false
}

private sealed interface SupportPage {
    data object List : SupportPage
    data object New : SupportPage
    data class Ticket(val number: String) : SupportPage
}

@Composable
fun HelpSupportScreen(onBack: () -> Unit, onTour: () -> Unit, accountName: String) {
    val env = learnEnv()
    val context = LocalContext.current
    val resources = LocalResources.current
    val scope = rememberCoroutineScope()
    var page by remember { mutableStateOf<SupportPage>(SupportPage.List) }
    var tickets by remember { mutableStateOf<List<SupportTicket>?>(null) }
    var offline by remember { mutableStateOf(false) }
    var reload by remember { mutableIntStateOf(0) }
    var askDelete by rememberSaveable { mutableStateOf(false) }
    var deleteSent by rememberSaveable { mutableStateOf<String?>(null) }

    LaunchedEffect(reload) {
        try {
            tickets = env.learn.myTickets().forList()
            offline = false
        } catch (e: ApiException) {
            offline = e.isOffline
            if (tickets == null) tickets = emptyList()
        }
    }

    when (val current = page) {
        SupportPage.New -> {
            NewTicketScreen(onBack = { page = SupportPage.List }) { opened ->
                reload++
                page = SupportPage.Ticket(opened.number)
            }
            return
        }
        is SupportPage.Ticket -> {
            TicketScreen(current.number, onBack = { reload++; page = SupportPage.List })
            return
        }
        SupportPage.List -> Unit
    }
    BackHandler(onBack = onBack)

    if (askDelete) {
        DeleteAccountDialog(
            onDismiss = { askDelete = false },
            onSend = {
                scope.launch {
                    deleteSent = try {
                        val sent = env.learn.openTicket(
                            subject = "Please delete my Forge account",
                            body = "Please delete my Forge account ($accountName) and tell me when it's done. Sent from Account in the Forge Immersive Android app.",
                            category = "other",
                            priority = "normal",
                            device = deviceLine(),
                        )
                        reload++
                        resources.getString(R.string.delete_sent, sent.number)
                    } catch (e: ApiException) {
                        e.message
                    }
                    askDelete = false
                }
            },
        )
    }

    HelpSupportContent(
        tickets = tickets,
        offline = offline,
        notice = deleteSent,
        onBack = onBack,
        onHelpCenter = { openWeb(context, forgePage("support/help", env.webOrigin)) },
        onTour = onTour,
        onNewTicket = { page = SupportPage.New },
        onOpenTicket = { page = SupportPage.Ticket(it.number) },
        onPrivacy = { openWeb(context, forgePage("privacy", env.webOrigin)) },
        onTerms = { openWeb(context, forgePage("terms", env.webOrigin)) },
        onDeleteAccount = { askDelete = true },
    )
}

@Composable
fun HelpSupportContent(
    tickets: List<SupportTicket>?,
    offline: Boolean,
    notice: String?,
    onBack: () -> Unit,
    onHelpCenter: () -> Unit,
    onTour: () -> Unit,
    onNewTicket: () -> Unit,
    onOpenTicket: (SupportTicket) -> Unit,
    onPrivacy: () -> Unit,
    onTerms: () -> Unit,
    onDeleteAccount: () -> Unit,
) {
    LazyColumn(
        Modifier.fillMaxSize().safeDrawingPadding(),
        contentPadding = PaddingValues(20.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        item {
            Row(verticalAlignment = Alignment.CenterVertically) {
                TextButton(onClick = onBack) { Text(stringResource(R.string.back)) }
                Text(stringResource(R.string.support_title), style = MaterialTheme.typography.headlineMedium, modifier = Modifier.semantics { heading() })
            }
        }
        item {
            ForgeCard(Modifier.widthIn(max = 720.dp)) {
                Text(stringResource(R.string.support_help_line), color = MaterialTheme.colorScheme.onSurfaceVariant)
                PrimaryButton(stringResource(R.string.support_help_center), onClick = onHelpCenter)
                SecondaryButton(stringResource(R.string.support_tour), onClick = onTour)
            }
        }
        item {
            Text(stringResource(R.string.support_tickets), style = MaterialTheme.typography.titleLarge, modifier = Modifier.padding(top = 8.dp).semantics { heading() })
        }
        if (offline) item { Text(stringResource(R.string.support_offline), color = MaterialTheme.colorScheme.onSurfaceVariant) }
        item { Box(Modifier.widthIn(max = 720.dp)) { PrimaryButton(stringResource(R.string.support_new), enabled = !offline, onClick = onNewTicket) } }
        notice?.let { item { Text(it, color = brandColor(BrandToken.Success)) } }
        if (tickets != null && tickets.isEmpty() && !offline) {
            item { Text(stringResource(R.string.support_none), color = MaterialTheme.colorScheme.onSurfaceVariant) }
        }
        items(tickets.orEmpty(), key = { it.number }) { ticket ->
            ForgeCard(Modifier.widthIn(max = 720.dp).clickable { onOpenTicket(ticket) }) {
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                    Text(ticket.number, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
                    Text(
                        if (ticket.needsMe) stringResource(R.string.support_needs_you) else ticket.statusLabel,
                        style = MaterialTheme.typography.labelMedium,
                        color = if (ticket.needsMe) brandColor(BrandToken.Ember) else MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    if (ticket.unread) Text(stringResource(R.string.support_new_reply), style = MaterialTheme.typography.labelMedium, color = brandColor(BrandToken.Ember))
                }
                Text(ticket.subject, style = MaterialTheme.typography.titleMedium)
                Text(shortDate(ticket.lastActivityAt), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
        item {
            Row(Modifier.padding(top = 16.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                TextButton(onClick = onPrivacy) { Text(stringResource(R.string.privacy_policy)) }
                TextButton(onClick = onTerms) { Text(stringResource(R.string.terms_of_use)) }
            }
        }
        item { TextButton(onClick = onDeleteAccount) { Text(stringResource(R.string.delete_account), color = MaterialTheme.colorScheme.error) } }
    }
}

@Composable
private fun DeleteAccountDialog(onDismiss: () -> Unit, onSend: () -> Unit) {
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(stringResource(R.string.delete_account)) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(stringResource(R.string.delete_body))
                Text(stringResource(R.string.delete_how), color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        },
        confirmButton = { TextButton(onClick = onSend) { Text(stringResource(R.string.delete_send)) } },
        dismissButton = { TextButton(onClick = onDismiss) { Text(stringResource(R.string.cancel)) } },
    )
}

/**
 * A new ticket. The categories come from the server with its own labels; when they can't
 * be loaded the form still works with "other".
 */
@Composable
private fun NewTicketScreen(onBack: () -> Unit, onOpened: (SupportTicket) -> Unit) {
    BackHandler(onBack = onBack)
    val env = learnEnv()
    val scope = rememberCoroutineScope()
    var options by remember { mutableStateOf<SupportOptions?>(null) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    LaunchedEffect(Unit) { options = runCatching { env.learn.supportOptions() }.getOrNull() }
    NewTicketForm(options, busy, error, onBack) { subject, body, category ->
        busy = true
        error = null
        scope.launch {
            try {
                onOpened(env.learn.openTicket(subject, body, category, "normal", device = deviceLine()))
            } catch (e: ApiException) {
                error = e.message
            } finally {
                busy = false
            }
        }
    }
}

@Composable
fun NewTicketForm(
    options: SupportOptions?,
    busy: Boolean,
    error: String?,
    onBack: () -> Unit,
    onSend: (subject: String, body: String, category: String) -> Unit,
) {
    var subject by rememberSaveable { mutableStateOf("") }
    var body by rememberSaveable { mutableStateOf("") }
    val categories = options?.categories.orEmpty().filter { it.value != "problem" }
    var category by rememberSaveable { mutableStateOf("other") }
    LazyColumn(
        Modifier.fillMaxSize().safeDrawingPadding(),
        contentPadding = PaddingValues(20.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        item {
            Row(verticalAlignment = Alignment.CenterVertically) {
                TextButton(onClick = onBack) { Text(stringResource(R.string.back)) }
                Text(stringResource(R.string.support_new), style = MaterialTheme.typography.headlineSmall, modifier = Modifier.semantics { heading() })
            }
        }
        if (categories.isNotEmpty()) {
            item {
                Text(stringResource(R.string.support_about), style = MaterialTheme.typography.titleSmall)
                Row(Modifier.padding(top = 4.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    categories.take(4).forEach { choice ->
                        FilterChip(selected = category == choice.value, onClick = { category = choice.value }, label = { Text(choice.label) })
                    }
                }
            }
        }
        item {
            OutlinedTextField(subject, { subject = it.take(160) }, label = { Text(stringResource(R.string.support_subject)) }, singleLine = true, modifier = Modifier.widthIn(max = 720.dp).fillMaxWidth())
        }
        item {
            OutlinedTextField(body, { body = it.take(5000) }, label = { Text(stringResource(R.string.support_body)) }, minLines = 5, modifier = Modifier.widthIn(max = 720.dp).fillMaxWidth())
        }
        item { ErrorText(error) }
        item {
            Box(Modifier.widthIn(max = 720.dp)) {
                PrimaryButton(stringResource(R.string.support_send), enabled = !busy && subject.isNotBlank() && body.isNotBlank()) { onSend(subject.trim(), body.trim(), category) }
            }
        }
    }
}

@Composable
private fun TicketScreen(number: String, onBack: () -> Unit) {
    BackHandler(onBack = onBack)
    val env = learnEnv()
    val scope = rememberCoroutineScope()
    var thread by remember { mutableStateOf<SupportThread?>(null) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    var reload by remember { mutableIntStateOf(0) }
    LaunchedEffect(reload) {
        try {
            thread = env.learn.ticket(number)
        } catch (e: ApiException) {
            error = e.message
        }
    }
    fun send(body: String, status: String?) {
        busy = true
        error = null
        scope.launch {
            try {
                env.learn.reply(number, body, status)
                reload++
            } catch (e: ApiException) {
                error = e.message
            } finally {
                busy = false
            }
        }
    }
    TicketThreadView(thread, busy, error, onBack, onReply = { send(it, null) }, onClose = { send("", "closed") }, onReopen = { send("", "open") })
}

@Composable
fun TicketThreadView(
    thread: SupportThread?,
    busy: Boolean,
    error: String?,
    onBack: () -> Unit,
    onReply: (String) -> Unit,
    onClose: () -> Unit,
    onReopen: () -> Unit,
) {
    var reply by rememberSaveable { mutableStateOf("") }
    LazyColumn(
        Modifier.fillMaxSize().safeDrawingPadding(),
        contentPadding = PaddingValues(20.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        item {
            Row(verticalAlignment = Alignment.CenterVertically) {
                TextButton(onClick = onBack) { Text(stringResource(R.string.back)) }
                Text(thread?.ticket?.number.orEmpty(), style = MaterialTheme.typography.titleMedium)
            }
        }
        val ticket = thread?.ticket
        if (ticket != null) {
            item {
                Text(ticket.subject, style = MaterialTheme.typography.headlineSmall, modifier = Modifier.semantics { heading() })
                Text(ticket.statusLabel, color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
        items(thread?.messages.orEmpty(), key = { it.id }) { message ->
            if (message.body.isBlank()) {
                message.statusChangeLabel?.let {
                    Text(stringResource(R.string.support_status_changed, it), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                return@items
            }
            // Support's replies on the left, the learner's on the right, as in a chat.
            Box(Modifier.fillMaxWidth().widthIn(max = 720.dp), contentAlignment = if (message.staff) Alignment.CenterStart else Alignment.CenterEnd) {
                ForgeCard(Modifier.widthIn(max = 520.dp)) {
                    Text(
                        if (message.staff) message.authorName else stringResource(R.string.video_you),
                        style = MaterialTheme.typography.labelMedium,
                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                    )
                    Text(message.body)
                    Text(shortDate(message.createdAt), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
        if (ticket != null) {
            item {
                OutlinedTextField(reply, { reply = it.take(5000) }, label = { Text(stringResource(R.string.support_reply)) }, minLines = 3, modifier = Modifier.widthIn(max = 720.dp).fillMaxWidth())
            }
            item { ErrorText(error) }
            item {
                Column(Modifier.widthIn(max = 720.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    PrimaryButton(stringResource(R.string.support_send), enabled = !busy && reply.isNotBlank()) {
                        onReply(reply.trim())
                        reply = ""
                    }
                    if (ticket.isDone) SecondaryButton(stringResource(R.string.support_reopen), enabled = !busy, onClick = onReopen)
                    else SecondaryButton(stringResource(R.string.support_sorted), enabled = !busy, onClick = onClose)
                }
            }
        }
    }
}
