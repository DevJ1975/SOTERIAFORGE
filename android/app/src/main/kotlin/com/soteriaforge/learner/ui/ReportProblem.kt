package com.soteriaforge.learner.ui

import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Checkbox
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import com.soteriaforge.forgeapi.ApiException
import com.soteriaforge.forgebrand.BrandToken
import com.soteriaforge.forgelearn.ProblemContext
import com.soteriaforge.forgelearn.ProblemReason
import com.soteriaforge.forgelearn.reportProblem
import com.soteriaforge.learner.BuildConfig
import com.soteriaforge.learner.R
import kotlinx.coroutines.launch
import java.util.Locale

// "Report a problem": the flag on lesson and game screens (the web's flag button, PR 155;
// ReportProblemView.swift on iPhone). Six big picture buttons, because many learners
// read little and the reason has to be something they can point at. Typing is optional.
// The app sends where the learner was; support gets an email at once.

private val reasonIcons = mapOf(
    ProblemReason.WrongAnswer to R.drawable.ic_cancel,
    ProblemReason.Words to R.drawable.ic_text_fields,
    ProblemReason.Media to R.drawable.ic_volume_off,
    ProblemReason.Stuck to R.drawable.ic_block,
    ProblemReason.Broken to R.drawable.ic_broken_image,
    ProblemReason.Other to R.drawable.ic_help,
)

private val reasonLabels = mapOf(
    ProblemReason.WrongAnswer to R.string.problem_wrong_answer,
    ProblemReason.Words to R.string.problem_words,
    ProblemReason.Media to R.string.problem_media,
    ProblemReason.Stuck to R.string.problem_stuck,
    ProblemReason.Broken to R.string.problem_broken,
    ProblemReason.Other to R.string.problem_other,
)

/** The flag button. [where] says where the learner is, filled in when it is tapped. */
@Composable
fun ReportProblemButton(where: () -> ProblemContext) {
    val env = learnEnv()
    val scope = rememberCoroutineScope()
    var open by rememberSaveable { mutableStateOf(false) }
    var sending by remember { mutableStateOf(false) }
    var sent by remember { mutableStateOf<String?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    IconButton(onClick = { open = true; sent = null; error = null }) {
        Icon(painterResource(R.drawable.ic_flag), contentDescription = stringResource(R.string.problem_title))
    }
    if (open) {
        ReportProblemDialog(
            sending = sending,
            sentNumber = sent,
            error = error,
            onClose = { open = false },
        ) { reason, note, blocking ->
            sending = true
            error = null
            scope.launch {
                try {
                    val context = where().copy(appVersion = "${BuildConfig.VERSION_NAME} (${BuildConfig.VERSION_CODE})", lang = Locale.getDefault().language)
                    sent = env.learn.reportProblem(reason, note, blocking, context, device = deviceLine()).number
                } catch (e: ApiException) {
                    error = e.message
                } finally {
                    sending = false
                }
            }
        }
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
fun ReportProblemDialog(
    sending: Boolean,
    sentNumber: String?,
    error: String?,
    onClose: () -> Unit,
    onSend: (ProblemReason, String, Boolean) -> Unit,
) {
    var reason by rememberSaveable { mutableStateOf<ProblemReason?>(null) }
    var note by rememberSaveable { mutableStateOf("") }
    var blocking by rememberSaveable { mutableStateOf(false) }
    AlertDialog(
        onDismissRequest = onClose,
        title = { Text(stringResource(if (sentNumber != null) R.string.problem_thanks else R.string.problem_title)) },
        text = {
            if (sentNumber != null) {
                Text(stringResource(R.string.problem_sent, sentNumber))
                return@AlertDialog
            }
            ReportProblemChoices(reason, { reason = it }, note, { note = it }, blocking, { blocking = it }, error)
        },
        confirmButton = {
            if (sentNumber != null) {
                TextButton(onClick = onClose) { Text(stringResource(R.string.done)) }
            } else {
                TextButton(enabled = reason != null && !sending, onClick = { reason?.let { onSend(it, note, blocking) } }) { Text(stringResource(R.string.problem_send)) }
            }
        },
        dismissButton = { if (sentNumber == null) TextButton(onClick = onClose) { Text(stringResource(R.string.cancel)) } },
    )
}

/**
 * The dialog's body: six picture choices, an optional note and "I can't keep going".
 * Its own composable so tests can drive it outside a dialog window (Robolectric never
 * settles a text field inside one).
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun ReportProblemChoices(
    reason: ProblemReason?,
    onReason: (ProblemReason) -> Unit,
    note: String,
    onNote: (String) -> Unit,
    blocking: Boolean,
    onBlocking: (Boolean) -> Unit,
    error: String?,
) {
    Column(Modifier.verticalScroll(rememberScrollState()), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(stringResource(R.string.problem_pick))
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            ProblemReason.entries.forEach { choice ->
                val picked = reason == choice
                Column(
                    Modifier
                        .width(96.dp)
                        .heightIn(min = 96.dp)
                        .border(if (picked) 3.dp else 1.dp, if (picked) brandColor(BrandToken.Ember) else Color.Gray, RoundedCornerShape(12.dp))
                        .selectable(selected = picked, role = Role.RadioButton) { onReason(choice) }
                        .padding(8.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(6.dp),
                ) {
                    Icon(painterResource(reasonIcons.getValue(choice)), contentDescription = null, modifier = Modifier.size(36.dp))
                    Text(stringResource(reasonLabels.getValue(choice)), style = MaterialTheme.typography.labelMedium, textAlign = TextAlign.Center)
                }
            }
        }
        OutlinedTextField(note, { onNote(it.take(500)) }, label = { Text(stringResource(R.string.problem_note)) }, modifier = Modifier.fillMaxWidth())
        // One toggle for the row, so TalkBack reads "I can't keep going, checkbox" once.
        Row(Modifier.toggleable(value = blocking, role = Role.Checkbox, onValueChange = onBlocking), verticalAlignment = Alignment.CenterVertically) {
            Checkbox(checked = blocking, onCheckedChange = null)
            Text(stringResource(R.string.problem_blocking))
        }
        ErrorText(error)
    }}
