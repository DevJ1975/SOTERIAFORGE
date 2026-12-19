package com.soteriaforge.learner.ui

import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.net.toUri
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.google.mlkit.vision.barcode.common.Barcode
import com.google.mlkit.vision.codescanner.GmsBarcodeScannerOptions
import com.google.mlkit.vision.codescanner.GmsBarcodeScanning
import com.soteriaforge.forgeapi.ApiException
import com.soteriaforge.forgelive.MediaLobby
import com.soteriaforge.forgebrand.BrandToken
import com.soteriaforge.forgelive.BeatAnswerBody
import com.soteriaforge.forgelive.BeatPlan
import com.soteriaforge.forgelive.FollowMode
import com.soteriaforge.forgelive.LessonOutline
import com.soteriaforge.forgelive.LiveApi
import com.soteriaforge.forgelive.LiveSession
import com.soteriaforge.forgelive.Tap
import com.soteriaforge.learner.R
import kotlinx.coroutines.launch

// Live classes on the phone (phase 4). Two screens:
//  - Join: type the code on the big screen, or scan its QR code.
//  - The class: the trainer's scene and beat, kept in step over the event stream, with
//    the beat's question underneath (or beside it, or below a foldable's hinge), and the
//    Hazard Board or a crew game full screen while the trainer runs one.
// Mirrors JoinClassView and FollowView in apple/Apps/iOS/LearnerViews.swift.

/** What the join screen shows while it works. */
data class JoinUi(val joining: Boolean = false, val error: String? = null)

/**
 * Everything the signed-in app needs for live classes, from the view model: the class
 * the learner is in (if any), the join screen's state, and what the buttons do.
 */
data class LiveControls(
    val session: LiveSession? = null,
    val api: LiveApi? = null,
    val join: JoinUi = JoinUi(),
    /** A code from a join link the app was opened with, waiting to be joined. */
    val pendingJoin: String? = null,
    val onJoin: (String) -> Unit = {},
    val onLeave: () -> Unit = {},
    val onClearError: () -> Unit = {},
)

/** The "Join a live class" card on Home and Training. */
@Composable
fun JoinClassCard(onJoin: () -> Unit) {
    ForgeCard {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Icon(painterResource(R.drawable.ic_class), contentDescription = null, tint = brandColor(BrandToken.Ember))
            Column(Modifier.weight(1f)) {
                Text(stringResource(R.string.live_join_button), style = MaterialTheme.typography.titleMedium)
                Text(stringResource(R.string.live_join_card_body), color = MaterialTheme.colorScheme.onSurfaceVariant)
            }
        }
        PrimaryButton(stringResource(R.string.live_join), onClick = onJoin)
    }
}

/**
 * @param pendingCode a code from a join link the app was opened with; joined at once.
 */
@Composable
fun JoinClassScreen(
    ui: JoinUi,
    pendingCode: String?,
    onJoin: (String) -> Unit,
    onBack: () -> Unit,
    onCheckDevice: (() -> Unit)? = null,
) {
    BackHandler(onBack = onBack)
    val context = LocalContext.current
    var code by rememberSaveable { mutableStateOf("") }
    var scanError by remember { mutableStateOf<String?>(null) }
    val scanFailed = stringResource(R.string.live_scan_unavailable)

    LaunchedEffect(pendingCode) { pendingCode?.let(onJoin) }

    Column(
        Modifier.fillMaxSize().safeDrawingPadding().padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(20.dp, Alignment.CenterVertically),
    ) {
        TextButton(onClick = onBack, modifier = Modifier.align(Alignment.Start)) { Text(stringResource(R.string.back)) }
        Icon(painterResource(R.drawable.ic_class), contentDescription = null, tint = brandColor(BrandToken.Ember), modifier = Modifier.size(48.dp))
        Text(stringResource(R.string.live_join_title), style = MaterialTheme.typography.headlineMedium, modifier = Modifier.semantics { heading() })
        Text(stringResource(R.string.live_join_help), textAlign = TextAlign.Center, color = MaterialTheme.colorScheme.onSurfaceVariant)
        OutlinedTextField(
            value = code,
            onValueChange = { typed -> code = typed.uppercase().filter { it.isLetterOrDigit() || it == ' ' }.take(8) },
            placeholder = { Text("ABC 123", style = codeStyle, modifier = Modifier.fillMaxWidth()) },
            textStyle = codeStyle,
            singleLine = true,
            keyboardOptions = KeyboardOptions(capitalization = KeyboardCapitalization.Characters, autoCorrectEnabled = false, imeAction = ImeAction.Go),
            keyboardActions = KeyboardActions(onGo = { onJoin(code) }),
            modifier = Modifier.widthIn(max = 320.dp).fillMaxWidth(),
        )
        Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
            Box(Modifier.widthIn(min = 140.dp)) {
                PrimaryButton(stringResource(R.string.live_join), enabled = !ui.joining && code.count { it.isLetterOrDigit() } >= 6) { onJoin(code) }
            }
            Box(Modifier.widthIn(min = 140.dp)) {
                SecondaryButton(stringResource(R.string.live_scan), enabled = !ui.joining) {
                    scanError = null
                    scanQr(context, onFound = onJoin, onFailed = { scanError = scanFailed })
                }
            }
        }
        if (ui.joining) CircularProgressIndicator()
        ErrorText(ui.error ?: scanError)
        if (onCheckDevice != null) {
            TextButton(onClick = onCheckDevice) {
                Icon(painterResource(R.drawable.ic_videocam), contentDescription = null)
                Text(stringResource(R.string.check_device), modifier = Modifier.padding(start = 6.dp))
            }
        }
    }
}

private val codeStyle = TextStyle(fontFamily = FontFamily.Monospace, fontSize = 30.sp, fontWeight = FontWeight.Bold, textAlign = TextAlign.Center)

/**
 * Google's code scanner: Play services opens its own camera screen and hands back the
 * text, so the app needs no camera permission for it. On a phone without Play services
 * (some rugged devices) typing the code is the way in.
 */
private fun scanQr(context: Context, onFound: (String) -> Unit, onFailed: () -> Unit) {
    val options = GmsBarcodeScannerOptions.Builder().setBarcodeFormats(Barcode.FORMAT_QR_CODE).build()
    GmsBarcodeScanning.getClient(context, options).startScan()
        .addOnSuccessListener { barcode -> barcode.rawValue?.let(onFound) }
        .addOnFailureListener { onFailed() }
}

/** The class itself, for as long as the learner is in it. */
@Composable
fun ClassScreen(session: LiveSession, api: LiveApi, onLeave: () -> Unit) {
    val now by session.snapshot.collectAsStateWithLifecycle()
    val scope = rememberCoroutineScope()
    var confirmLeave by remember { mutableStateOf(false) }
    BackHandler { if (now.ended) onLeave() else confirmLeave = true }

    if (confirmLeave) {
        AlertDialog(
            onDismissRequest = { confirmLeave = false },
            title = { Text(stringResource(R.string.live_leave_title)) },
            text = { Text(stringResource(R.string.live_leave_body)) },
            confirmButton = { TextButton(onClick = onLeave) { Text(stringResource(R.string.live_leave)) } },
            dismissButton = { TextButton(onClick = { confirmLeave = false }) { Text(stringResource(R.string.live_stay)) } },
        )
    }

    // Forge's own class video. It joins as soon as the class is known, with the
    // learner's microphone and camera off, so they hear the trainer without a tap.
    val context = LocalContext.current
    val video = remember(api) { ClassVideo(context, MediaLobby(api), scope) }
    DisposableEffect(video) { onDispose { video.leave() } }
    val videoUi by video.ui.collectAsStateWithLifecycle()
    val classroomId = now.state?.classroomId
    val usesForgeVideo = now.state?.provider == "livekit" && !now.ended
    LaunchedEffect(classroomId, usesForgeVideo) {
        if (usesForgeVideo && classroomId != null) video.join(classroomId) else video.leave()
    }

    Column(Modifier.fillMaxSize().safeDrawingPadding()) {
        ClassHeader(
            title = now.state?.title.orEmpty(),
            streaming = now.streaming,
            ended = now.ended,
            usesZoom = now.state?.usesZoom == true,
            session = session,
            api = api,
            onLeave = { if (now.ended) onLeave() else confirmLeave = true },
        )
        if (!now.ended && now.state != null) {
            ClassVideoPanel(
                ui = videoUi,
                video = video,
                handRaised = now.state?.me?.handRaised == true,
                onHand = { raised -> scope.launch { session.setHand(raised) } },
                onRetry = { classroomId?.let { video.leave(); video.join(it) } },
            )
        }
        val game = now.state?.game
        val board = now.state?.board
        val clue = board?.clue
        Box(Modifier.fillMaxWidth().weight(1f)) {
            when {
                game != null && game.isPlaying && !now.ended -> CrewGamePlay(game, session::serverNow) { option, cell ->
                    scope.launch { session.gameMove(option, cell) }
                }
                board != null && board.isPlaying && clue != null && !now.ended -> BoardClueView(board, clue, session::serverNow) {
                    scope.launch { session.answerClue(it) }
                }
                else -> FollowLesson(
                    now,
                    serverNow = session::serverNow,
                    preview = session::previewPlan,
                    onSubmit = { scope.launch { session.submit(it) } },
                )
            }
        }
    }
}

@Composable
private fun ClassHeader(
    title: String,
    streaming: Boolean,
    ended: Boolean,
    usesZoom: Boolean,
    session: LiveSession,
    api: LiveApi,
    onLeave: () -> Unit,
) {
    Row(Modifier.fillMaxWidth().padding(horizontal = 8.dp, vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
        TextButton(onClick = onLeave) { Text(stringResource(if (ended) R.string.back else R.string.live_leave)) }
        Text(title, style = MaterialTheme.typography.titleMedium, maxLines = 1, modifier = Modifier.weight(1f))
        if (usesZoom && !ended) ZoomButton(session.sessionId, api)
        if (!ended) {
            Text(
                stringResource(if (streaming) R.string.live_status_live else R.string.live_status_reconnecting),
                style = MaterialTheme.typography.labelMedium,
                color = brandColor(if (streaming) BrandToken.Success else BrandToken.Warning),
                modifier = Modifier.padding(horizontal = 8.dp).semantics { liveRegion = LiveRegionMode.Polite },
            )
        }
    }
}

/**
 * Following the lesson. In follow mode the phone shows the trainer's beat; in free mode
 * the learner steps through it alone (and can jump back to the class); in eyes-up mode
 * the phone dims and points at the big screen.
 */
@Composable
fun FollowLesson(
    now: LiveSession.Snapshot,
    serverNow: () -> Long,
    preview: (scene: String, beat: Int) -> BeatPlan?,
    onSubmit: (BeatAnswerBody) -> Unit,
) {
    val mode = now.mode
    // Free mode only: where this learner has stepped to.
    var own by remember { mutableStateOf<LessonOutline.Spot?>(null) }
    if (mode != FollowMode.Free && own != null) own = null
    // This phone's hunt taps, kept until sent or the beat moves on.
    val taps = remember(now.plan?.beatId, now.pointer?.beatStartedAt) { mutableStateListOf<Tap>() }

    val shown = if (mode == FollowMode.Free) own?.let { preview(it.scene, it.beat) } ?: now.plan else now.plan
    val plan = now.plan
    val interaction = plan?.interaction
    val revealed = plan?.reveal?.let { now.revealed[it] }
    val following = mode == FollowMode.Follow && !now.ended
    val hasPanel = following && plan != null && (interaction != null || revealed != null)
    val huntOpen = following && interaction?.type == "hunt" && now.currentAnswer == null

    Column(Modifier.fillMaxSize()) {
        if (shown != null) {
            Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 4.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(shown.sceneTitle, fontWeight = FontWeight.SemiBold, modifier = Modifier.weight(1f))
                Text("${shown.beatIndex + 1} / ${shown.beatCount}", style = MaterialTheme.typography.bodySmall)
            }
        }
        Box(Modifier.fillMaxWidth().weight(1f)) {
            AdaptiveStage(
                hasPanel = hasPanel,
                stage = {
                    when {
                        shown != null -> StageView(
                            shown,
                            modifier = Modifier.fillMaxSize().padding(8.dp),
                            marks = if (huntOpen) taps else emptyList(),
                            onTap = if (huntOpen) { tap -> if (taps.size < MAX_TAPS) taps += tap } else null,
                        )
                        now.ended -> Message(stringResource(R.string.live_ended_title), stringResource(R.string.live_ended_body))
                        now.pointer == null -> Message(stringResource(R.string.live_in_title), stringResource(R.string.live_in_body))
                        now.error != null -> Message(stringResource(R.string.live_lesson_failed), now.error.orEmpty())
                        else -> Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) { CircularProgressIndicator() }
                    }
                },
                panel = {
                    if (plan != null && interaction != null) {
                        InteractionPanel(serverNow, onSubmit, plan, interaction, now.currentAnswer, now.deadline, now.submitting, now.error, taps)
                    } else if (revealed != null) {
                        RevealCard(revealed)
                    }
                },
            )
            if (mode == FollowMode.EyesUp && !now.ended) EyesUp()
        }
        if (mode == FollowMode.Free && !now.ended) {
            FreeControls(
                atClass = own == null,
                onBack = { step(now, own, back = true)?.let { own = it } },
                onNext = { step(now, own, back = false)?.let { own = it } },
                onRejoin = { own = null },
            )
        }
    }
}

private fun step(now: LiveSession.Snapshot, own: LessonOutline.Spot?, back: Boolean): LessonOutline.Spot? {
    val outline = now.outline ?: return null
    val pointer = now.pointer ?: return null
    val from = own ?: LessonOutline.Spot(pointer.sceneId, pointer.beatIndex)
    return if (back) outline.before(from.scene, from.beat) else outline.after(from.scene, from.beat)
}

@Composable
private fun FreeControls(atClass: Boolean, onBack: () -> Unit, onNext: () -> Unit, onRejoin: () -> Unit) {
    Row(
        Modifier.fillMaxWidth().background(MaterialTheme.colorScheme.surface).padding(8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        TextButton(onClick = onBack) {
            Icon(painterResource(R.drawable.ic_chevron_left), contentDescription = null)
            Text(stringResource(R.string.back))
        }
        Spacer(Modifier.weight(1f))
        TextButton(onClick = onRejoin, enabled = !atClass) { Text(stringResource(R.string.live_back_to_class)) }
        Spacer(Modifier.weight(1f))
        TextButton(onClick = onNext) {
            Text(stringResource(R.string.next))
            Icon(painterResource(R.drawable.ic_chevron_right), contentDescription = null)
        }
    }
}

/** Eyes-up: the trainer wants everyone looking at the big screen. */
@Composable
private fun EyesUp() {
    Column(
        Modifier.fillMaxSize().background(brandColor(BrandToken.Charcoal).copy(alpha = 0.92f)),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(14.dp, Alignment.CenterVertically),
    ) {
        Icon(painterResource(R.drawable.ic_eyes_up), contentDescription = null, tint = brandColor(BrandToken.Amber), modifier = Modifier.size(64.dp))
        Text(
            stringResource(R.string.live_eyes_up),
            style = MaterialTheme.typography.headlineMedium,
            color = Color.White,
            modifier = Modifier.semantics { liveRegion = LiveRegionMode.Assertive },
        )
    }
}

@Composable
private fun Message(title: String, detail: String) {
    Column(
        Modifier.fillMaxSize().padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(12.dp, Alignment.CenterVertically),
    ) {
        Icon(painterResource(R.drawable.ic_class), contentDescription = null, tint = brandColor(BrandToken.Ember), modifier = Modifier.size(48.dp))
        Text(title, style = MaterialTheme.typography.headlineSmall, textAlign = TextAlign.Center)
        Text(detail, textAlign = TextAlign.Center, color = MaterialTheme.colorScheme.onSurfaceVariant)
    }
}

/**
 * For a class on Zoom: opens the Zoom app on the meeting, or the meeting in the browser
 * when the Zoom app isn't installed.
 */
@Composable
private fun ZoomButton(sessionId: String, api: LiveApi) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var failed by remember { mutableStateOf(false) }
    TextButton(onClick = {
        scope.launch {
            val join = try {
                api.zoom(sessionId)
            } catch (e: ApiException) {
                failed = true
                return@launch
            }
            failed = false
            val app = Intent(Intent.ACTION_VIEW, join.appUrl().toUri())
            try {
                context.startActivity(app)
            } catch (e: ActivityNotFoundException) {
                runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, join.joinUrl.toUri())) }
                    .onFailure { failed = true }
            }
        }
    }) {
        Icon(painterResource(R.drawable.ic_videocam), contentDescription = null)
        Text(stringResource(if (failed) R.string.live_zoom_retry else R.string.live_open_zoom))
    }
}
