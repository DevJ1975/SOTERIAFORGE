package com.soteriaforge.learner.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.toggleable
import androidx.compose.material3.FilterChip
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedCard
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.soteriaforge.forgeapi.ApiException
import com.soteriaforge.forgelearn.AttemptResult
import com.soteriaforge.forgelearn.CheckResult
import com.soteriaforge.forgelearn.LessonCompletion
import com.soteriaforge.forgelearn.LessonQuiz
import com.soteriaforge.forgelearn.Question
import com.soteriaforge.forgelearn.QuestionAnswer
import com.soteriaforge.forgelearn.check
import com.soteriaforge.forgelearn.submitQuiz
import com.soteriaforge.learner.R
import kotlinx.coroutines.launch
import java.util.UUID

/**
 * A lesson's questions, the native version of the web's knowledge check
 * (libs/player knowledge-check.component.ts) and the iPad's QuizView.
 *
 * - "check" mode: one question at a time, graded as you go; a wrong answer can be tried
 *   again, and the last right answer finishes the lesson.
 * - "graded" mode: answer them all, then submit once. The server scores it; attempts may
 *   be limited, so a resend after a dropped connection carries the same Idempotency-Key
 *   and never spends a second attempt.
 *
 * The app never sees the answer key: everything is graded by the server, so questions
 * need a connection.
 */
@Composable
fun QuizView(lessonId: String, quiz: LessonQuiz, offline: Boolean, onFinished: (LessonCompletion?) -> Unit) {
    ForgeCard(Modifier.widthIn(max = 920.dp)) {
        Text(quiz.title.ifBlank { stringResource(R.string.quiz_title) }, style = MaterialTheme.typography.titleLarge, modifier = Modifier.semantics { heading() })
        if (offline) {
            Text(stringResource(R.string.quiz_offline), color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
        if (quiz.isCheck) CheckQuiz(lessonId, quiz, offline, onFinished) else GradedQuiz(lessonId, quiz, offline, onFinished)
    }
}

@Composable
private fun CheckQuiz(lessonId: String, quiz: LessonQuiz, offline: Boolean, onFinished: (LessonCompletion?) -> Unit) {
    val env = learnEnv()
    val scope = rememberCoroutineScope()
    // Start at the first question this learner hasn't solved yet (they may come back).
    var index by remember {
        mutableIntStateOf(quiz.questions.indexOfFirst { quiz.answered?.get(it.id)?.solved != true }.let { if (it < 0) quiz.questions.size else it })
    }
    var answer by remember(index) { mutableStateOf<QuestionAnswer?>(null) }
    var result by remember(index) { mutableStateOf<CheckResult?>(null) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }

    val question = quiz.questions.getOrNull(index)
    if (question == null) {
        Text(stringResource(R.string.quiz_all_answered), style = MaterialTheme.typography.bodyLarge)
        return
    }
    Text(stringResource(R.string.question_of, index + 1, quiz.questions.size), style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
    QuestionInput(question, answer ?: QuestionAnswer(question.id)) { answer = it; result = null }
    result?.let { r ->
        FeedbackText(r.correct, r.feedback)
    }
    ErrorText(error)
    val solved = result?.correct == true
    if (!solved) {
        PrimaryButton(stringResource(R.string.check_answer), enabled = answer?.isComplete == true && !busy && !offline) {
            val a = answer ?: return@PrimaryButton
            scope.launch {
                busy = true
                error = null
                try {
                    val r = env.learn.check(lessonId, a)
                    result = r
                    r.completion?.let(onFinished)
                } catch (e: ApiException) {
                    error = e.message
                } finally {
                    busy = false
                }
            }
        }
    } else if (index < quiz.questions.lastIndex) {
        PrimaryButton(stringResource(R.string.next_question)) { index += 1 }
    }
}

@Composable
private fun GradedQuiz(lessonId: String, quiz: LessonQuiz, offline: Boolean, onFinished: (LessonCompletion?) -> Unit) {
    val env = learnEnv()
    val scope = rememberCoroutineScope()
    val answers = remember { mutableStateMapOf<String, QuestionAnswer>() }
    // One key per attempt: a resend of the same attempt is answered from the first one.
    var key by remember { mutableStateOf(UUID.randomUUID().toString()) }
    var result by remember { mutableStateOf<AttemptResult?>(null) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }

    val shown = result
    if (shown != null) {
        GradedResult(quiz, shown) {
            answers.clear()
            result = null
            key = UUID.randomUUID().toString()
        }
        return
    }
    quiz.questions.forEachIndexed { i, question ->
        Text(stringResource(R.string.question_of, i + 1, quiz.questions.size), style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        QuestionInput(question, answers[question.id] ?: QuestionAnswer(question.id)) { answers[question.id] = it }
    }
    val ready = quiz.questions.all { answers[it.id]?.isComplete == true }
    ErrorText(error)
    PrimaryButton(stringResource(if (busy) R.string.saving else R.string.submit_answers), enabled = ready && !busy && !offline) {
        scope.launch {
            busy = true
            error = null
            try {
                val r = env.learn.submitQuiz(lessonId, quiz.questions.mapNotNull { answers[it.id] }, key)
                result = r
                r.completion?.let(onFinished)
            } catch (e: ApiException) {
                error = e.message
            } finally {
                busy = false
            }
        }
    }
    if (!ready) Text(stringResource(R.string.answer_all_first), style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
}

@Composable
private fun GradedResult(quiz: LessonQuiz, result: AttemptResult, onRetry: () -> Unit) {
    Text(
        stringResource(if (result.passed) R.string.quiz_passed else R.string.quiz_not_passed, result.scorePct, quiz.passThreshold),
        style = MaterialTheme.typography.titleMedium,
        color = if (result.passed) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.error,
    )
    quiz.questions.forEachIndexed { i, q ->
        val right = result.perQuestion.firstOrNull { it.questionId == q.id }?.correct == true
        Text("${if (right) "✓" else "✗"} ${i + 1}. ${q.prompt}", style = MaterialTheme.typography.bodyMedium)
    }
    val remaining = result.attemptsRemaining
    if (!result.passed && (remaining == null || remaining > 0)) {
        if (remaining != null) Text(stringResource(R.string.attempts_left, remaining), style = MaterialTheme.typography.bodySmall)
        SecondaryButton(stringResource(R.string.try_again), onClick = onRetry)
    }
}

@Composable
fun FeedbackText(correct: Boolean, feedback: String?) {
    Text(
        (if (correct) stringResource(R.string.correct) else stringResource(R.string.not_quite)) + (feedback?.takeIf { it.isNotBlank() }?.let { " $it" } ?: ""),
        color = if (correct) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.error,
        style = MaterialTheme.typography.bodyLarge,
    )
}

/**
 * One question, any type. Pictures carry the question where there is one (many learners
 * read little), and Listen reads the question and every answer.
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun QuestionInput(question: Question, answer: QuestionAnswer, onChange: (QuestionAnswer) -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Text(question.prompt, style = MaterialTheme.typography.titleMedium)
        question.image?.let { AssetImage(it.src, it.alt, Modifier.fillMaxWidth().heightIn(max = 320.dp)) }
        ListenButton(question.speech, clip = question.audio)
        when (question.type) {
            "multi_select" -> question.options.forEach { option ->
                val picked = option.id in answer.selectedOptionIds.orEmpty()
                OptionCard(option, picked, multiple = true) {
                    val now = answer.selectedOptionIds.orEmpty().toMutableList().apply { if (picked) remove(option.id) else add(option.id) }
                    onChange(answer.copy(selectedOptionIds = now))
                }
            }
            "ordering" -> {
                val order = answer.order ?: question.options.map { it.id }
                // The starting order counts as an answer too (it may already be right).
                LaunchedEffect(question.id) { if (answer.order == null) onChange(answer.copy(order = order)) }
                Text(stringResource(R.string.ordering_help), style = MaterialTheme.typography.bodySmall)
                order.forEachIndexed { i, id ->
                    val option = question.options.firstOrNull { it.id == id } ?: return@forEachIndexed
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Text("${i + 1}.", style = MaterialTheme.typography.titleMedium)
                        Text(option.name, Modifier.weight(1f))
                        val up = stringResource(R.string.move_up, option.name)
                        val down = stringResource(R.string.move_down, option.name)
                        IconButton(onClick = { onChange(answer.copy(order = order.swap(i, i - 1))) }, enabled = i > 0, modifier = Modifier.semantics { contentDescription = up }) { Text("▲") }
                        IconButton(onClick = { onChange(answer.copy(order = order.swap(i, i + 1))) }, enabled = i < order.lastIndex, modifier = Modifier.semantics { contentDescription = down }) { Text("▼") }
                    }
                }
            }
            "matching" -> {
                // Pairs go to the API as "left:right" strings.
                val matching = question.matching
                val pairs = answer.selectedOptionIds.orEmpty().associate { it.substringBefore(':') to it.substringAfter(':') }
                matching?.left?.forEach { left ->
                    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                        val picture = matching.images?.get(left)
                        if (picture != null) AssetImage(picture.src, picture.alt.ifBlank { left }, Modifier.size(160.dp)) else Text(left, style = MaterialTheme.typography.bodyLarge)
                        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            matching.right.forEach { right ->
                                FilterChip(
                                    selected = pairs[left] == right,
                                    onClick = {
                                        val next = pairs.toMutableMap().apply { this[left] = right }
                                        onChange(answer.copy(selectedOptionIds = next.map { (l, r) -> "$l:$r" }))
                                    },
                                    label = { Text(right) },
                                    modifier = Modifier.heightIn(min = 48.dp),
                                )
                            }
                        }
                    }
                }
            }
            "fill_in" -> OutlinedTextField(
                value = answer.text.orEmpty(),
                onValueChange = { onChange(answer.copy(text = it)) },
                label = { Text(stringResource(R.string.your_answer)) },
                singleLine = true,
                modifier = Modifier.fillMaxWidth(),
            )
            // mcq, true_false and anything newer that has options: pick one.
            else -> question.options.forEach { option ->
                OptionCard(option, option.id in answer.selectedOptionIds.orEmpty(), multiple = false) {
                    onChange(answer.copy(selectedOptionIds = listOf(option.id)))
                }
            }
        }
    }
}

@Composable
private fun OptionCard(option: Question.Option, picked: Boolean, multiple: Boolean, onClick: () -> Unit) {
    val border = if (picked) BorderStroke(2.dp, MaterialTheme.colorScheme.primary) else BorderStroke(1.dp, MaterialTheme.colorScheme.outline)
    val select = if (multiple) {
        Modifier.toggleable(value = picked, role = Role.Checkbox, onValueChange = { onClick() })
    } else {
        Modifier.selectable(selected = picked, role = Role.RadioButton, onClick = onClick)
    }
    OutlinedCard(border = border, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp).then(select)) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            option.image?.let { AssetImage(it.src, it.alt, Modifier.fillMaxWidth().heightIn(max = 220.dp)) }
            if (option.text.isNotBlank()) Text((if (picked) "● " else "○ ") + option.text, style = MaterialTheme.typography.bodyLarge)
        }
    }
}

private fun List<String>.swap(a: Int, b: Int): List<String> =
    if (a !in indices || b !in indices) this else toMutableList().also { val t = it[a]; it[a] = it[b]; it[b] = t }
