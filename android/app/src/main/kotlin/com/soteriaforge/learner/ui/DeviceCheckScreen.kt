package com.soteriaforge.learner.ui

import android.Manifest
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.soteriaforge.forgebrand.BrandToken
import com.soteriaforge.forgelive.LiveApi
import com.soteriaforge.forgelive.MediaLobby
import com.soteriaforge.learner.R

// "Check this device", before a class: can this phone reach the class video server, does
// its camera work, and does the microphone hear the learner? Same idea as the web
// learner's connection check (apps/learner/.../engage/connection-check.component.ts),
// in three big ticks instead of a report, because the person reading it may not read
// well. Nothing here is seen by anyone else: the server gives a private room of one.

/** The three things the check looks at, as plain answers the screen (and its tests) draw. */
data class DeviceCheckResult(
    val connection: Mark,
    val camera: Mark,
    val microphone: Mark,
) {
    enum class Mark { Waiting, Good, Problem, Skipped }

    companion object {
        fun of(ui: VideoUi, cameraAllowed: Boolean?, microphoneAllowed: Boolean?, heard: Boolean): DeviceCheckResult {
            val connection = when (ui.phase) {
                VideoUi.Phase.Connected -> Mark.Good
                VideoUi.Phase.Failed -> Mark.Problem
                else -> Mark.Waiting
            }
            val me = ui.tiles.firstOrNull { it.local && !it.screen }
            val camera = when {
                cameraAllowed == false -> Mark.Skipped
                connection == Mark.Problem -> Mark.Problem
                me?.hasVideo == true -> Mark.Good
                connection == Mark.Good && ui.cameraOn.not() && cameraAllowed == true -> Mark.Problem
                else -> Mark.Waiting
            }
            val microphone = when {
                microphoneAllowed == false -> Mark.Skipped
                connection == Mark.Problem -> Mark.Problem
                heard -> Mark.Good
                else -> Mark.Waiting
            }
            return DeviceCheckResult(connection, camera, microphone)
        }
    }
}

@Composable
fun DeviceCheckScreen(api: LiveApi, onBack: () -> Unit) {
    BackHandler(onBack = onBack)
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val video = remember { ClassVideo(context, MediaLobby(api), scope) }
    DisposableEffect(video) { onDispose { video.leave() } }
    val ui by video.ui.collectAsStateWithLifecycle()

    var started by remember { mutableStateOf(false) }
    var cameraAllowed by remember { mutableStateOf<Boolean?>(null) }
    var microphoneAllowed by remember { mutableStateOf<Boolean?>(null) }
    var heard by remember { mutableStateOf(false) }
    LaunchedEffect(ui.tiles) { if (ui.tiles.any { it.local && it.speaking }) heard = true }

    val ask = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { granted ->
        cameraAllowed = granted[Manifest.permission.CAMERA] == true
        microphoneAllowed = granted[Manifest.permission.RECORD_AUDIO] == true
        video.check(api, camera = cameraAllowed == true, microphone = microphoneAllowed == true)
    }
    fun start() {
        started = true
        heard = false
        video.leave()
        ask.launch(arrayOf(Manifest.permission.CAMERA, Manifest.permission.RECORD_AUDIO))
    }

    Column(
        Modifier.fillMaxSize().safeDrawingPadding().verticalScroll(rememberScrollState()).padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(16.dp),
    ) {
        TextButton(onClick = onBack, modifier = Modifier.align(Alignment.Start)) { Text(stringResource(R.string.back)) }
        Text(stringResource(R.string.check_title), style = MaterialTheme.typography.headlineMedium, modifier = Modifier.semantics { heading() })
        Text(stringResource(R.string.check_help), color = MaterialTheme.colorScheme.onSurfaceVariant)
        if (started) {
            val result = DeviceCheckResult.of(ui, cameraAllowed, microphoneAllowed, heard)
            val me = ui.tiles.firstOrNull { it.local && !it.screen }
            if (me?.hasVideo == true) {
                Box(Modifier.widthIn(max = 360.dp).fillMaxWidth().aspectRatio(4f / 3f)) {
                    ClassVideoPanelPreview(ui, video)
                }
            }
            CheckRow(stringResource(R.string.check_connection), result.connection, problem = ui.error ?: stringResource(R.string.check_connection_problem))
            CheckRow(stringResource(R.string.check_camera), result.camera, problem = stringResource(R.string.check_camera_problem))
            CheckRow(
                stringResource(R.string.check_microphone),
                result.microphone,
                problem = stringResource(R.string.check_microphone_problem),
                waiting = stringResource(R.string.check_say_something),
            )
        }
        Box(Modifier.widthIn(max = 320.dp)) {
            PrimaryButton(stringResource(if (started) R.string.check_again else R.string.check_start)) { start() }
        }
    }
}

/** The learner's own camera, big, for the check. */
@Composable
private fun ClassVideoPanelPreview(ui: VideoUi, video: ClassVideo) {
    val me = ui.tiles.first { it.local && !it.screen }
    val track = video.track(me.id) ?: return
    VideoTrackView(track, video, mirror = true, modifier = Modifier.fillMaxSize())
}

@Composable
private fun CheckRow(label: String, mark: DeviceCheckResult.Mark, problem: String, waiting: String? = null) {
    val (icon, tint, detail) = when (mark) {
        DeviceCheckResult.Mark.Good -> Triple(R.drawable.ic_check_circle, brandColor(BrandToken.Success), stringResource(R.string.check_good))
        DeviceCheckResult.Mark.Problem -> Triple(R.drawable.ic_warning, brandColor(BrandToken.Danger), problem)
        DeviceCheckResult.Mark.Skipped -> Triple(R.drawable.ic_warning, brandColor(BrandToken.Warning), stringResource(R.string.check_not_allowed))
        DeviceCheckResult.Mark.Waiting -> Triple(R.drawable.ic_circle, MaterialTheme.colorScheme.onSurfaceVariant, waiting ?: stringResource(R.string.check_checking))
    }
    Row(Modifier.widthIn(max = 420.dp).fillMaxWidth(), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
        Icon(painterResource(icon), contentDescription = null, tint = tint, modifier = Modifier.size(32.dp))
        Column(Modifier.weight(1f)) {
            Text(label, style = MaterialTheme.typography.titleMedium)
            Text(detail, style = MaterialTheme.typography.bodyMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
        }
    }
}
