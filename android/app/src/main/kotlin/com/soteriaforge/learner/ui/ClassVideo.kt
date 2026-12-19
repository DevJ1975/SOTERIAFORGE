package com.soteriaforge.learner.ui

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.FilledTonalButton
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalInspectionMode
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.core.content.ContextCompat
import com.soteriaforge.forgeapi.ApiException
import com.soteriaforge.forgebrand.BrandToken
import com.soteriaforge.forgelive.LiveApi
import com.soteriaforge.forgelive.MediaJoin
import com.soteriaforge.forgelive.MediaLobby
import com.soteriaforge.forgelive.MediaRights
import com.soteriaforge.forgelive.SeatRole
import com.soteriaforge.forgelive.VideoTile
import com.soteriaforge.forgelive.VideoTiles
import com.soteriaforge.learner.R
import io.livekit.android.LiveKit
import io.livekit.android.RoomOptions
import io.livekit.android.events.RoomEvent
import io.livekit.android.renderer.TextureViewRenderer
import io.livekit.android.room.Room
import io.livekit.android.room.participant.Participant
import io.livekit.android.room.track.Track
import io.livekit.android.room.track.VideoTrack
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

// The class video on the learner's phone: Forge's own classroom on LiveKit (PR 164).
// Watching and listening need no permission. The microphone and camera are off when the
// learner arrives; the buttons only appear once the trainer allows them (the `sources`
// grant), and Android asks for the permission the first time one is turned on.
// Classes that run on Zoom don't come here: the header's "Open Zoom" button handles them.

/** What the video strip shows. Plain data, so the screen can be tested without a camera. */
data class VideoUi(
    val phase: Phase = Phase.Off,
    val tiles: List<VideoTile> = emptyList(),
    val rights: MediaRights = MediaRights.None,
    val microphoneOn: Boolean = false,
    val cameraOn: Boolean = false,
    /** Why the video stopped, in words for the learner. */
    val error: String? = null,
) {
    enum class Phase { Off, Waiting, Connecting, Connected, Reconnecting, Failed }

    val spotlight: VideoTile? get() = VideoTiles.spotlight(tiles)
}

/**
 * Holds the LiveKit room for one class. Lives as long as the class screen; [leave] must
 * be called when the learner leaves, which also frees the camera and microphone.
 */
class ClassVideo(
    private val context: Context,
    private val lobby: MediaLobby,
    private val scope: CoroutineScope,
) {
    private val _ui = MutableStateFlow(VideoUi())
    val ui: StateFlow<VideoUi> = _ui.asStateFlow()

    private var room: Room? = null
    private var job: Job? = null

    /** Video tracks by tile id, for the renderers. Not in [VideoUi]: tracks aren't data. */
    private val tracks = mutableMapOf<String, VideoTrack>()
    fun track(tileId: String): VideoTrack? = tracks[tileId]

    /** The room, for initialising a renderer against its video context. */
    internal fun roomForRenderer(): Room? = room

    fun join(classroomId: String) {
        if (job?.isActive == true) return
        job = scope.launch {
            try {
                val credentials = lobby.admit(classroomId) { waiting ->
                    _ui.update { it.copy(phase = if (waiting) VideoUi.Phase.Waiting else VideoUi.Phase.Connecting, error = null) }
                }
                connect(credentials)
            } catch (e: CancellationException) {
                throw e
            } catch (e: ApiException) {
                _ui.update { it.copy(phase = VideoUi.Phase.Failed, error = e.message) }
            } catch (e: Exception) {
                // LiveKit reports network and signalling trouble as plain exceptions.
                _ui.update { it.copy(phase = VideoUi.Phase.Failed, error = context.getString(R.string.video_failed)) }
                release()
            }
        }
    }

    /**
     * "Check this device": the server hands out a private room of one, never a class,
     * so the learner can see their camera and test the microphone before a class.
     */
    fun check(api: LiveApi, camera: Boolean, microphone: Boolean) {
        if (job?.isActive == true) return
        _ui.update { it.copy(phase = VideoUi.Phase.Connecting, error = null) }
        job = scope.launch {
            try {
                // Stay "connecting" until the camera and microphone are on, so the screen
                // never shows a camera problem in the moment before the camera starts.
                connect(api.connectionCheck(), announce = false)
                val current = room ?: return@launch
                if (camera) runCatching { current.localParticipant.setCameraEnabled(true) }
                if (microphone) runCatching { current.localParticipant.setMicrophoneEnabled(true) }
                _ui.update { it.copy(phase = VideoUi.Phase.Connected) }
                refresh(current)
            } catch (e: CancellationException) {
                throw e
            } catch (e: ApiException) {
                _ui.update { it.copy(phase = VideoUi.Phase.Failed, error = e.message) }
            } catch (e: Exception) {
                _ui.update { it.copy(phase = VideoUi.Phase.Failed, error = context.getString(R.string.video_failed)) }
                release()
            }
        }
    }

    private suspend fun connect(credentials: MediaJoin, announce: Boolean = true) {
        if (!credentials.ready) {
            _ui.update { it.copy(phase = VideoUi.Phase.Failed, error = context.getString(R.string.video_failed)) }
            return
        }
        // adaptiveStream: each tile gets video only as sharp as it is drawn, and none while
        // it's off screen. dynacast: our own camera stops sending sizes nobody watches.
        // Together they keep a class usable on a budget phone and on mobile data.
        val joined = LiveKit.create(context.applicationContext, RoomOptions(adaptiveStream = true, dynacast = true))
        room = joined
        // Collect before connecting so no early event is missed.
        scope.launch {
            joined.events.events.collect { event ->
                when (event) {
                    is RoomEvent.Reconnecting -> _ui.update { it.copy(phase = VideoUi.Phase.Reconnecting) }
                    is RoomEvent.Reconnected -> _ui.update { it.copy(phase = VideoUi.Phase.Connected) }
                    is RoomEvent.Disconnected -> if (room === joined) _ui.update { it.copy(phase = VideoUi.Phase.Off) }
                    else -> Unit
                }
                if (room === joined) refresh(joined)
            }
        }
        joined.connect(credentials.serverUrl!!, credentials.token!!)
        if (announce) _ui.update { it.copy(phase = VideoUi.Phase.Connected) }
        refresh(joined)
    }

    /**
     * Rebuilds the tiles from the room. Called on every room event: there are a dozen
     * event kinds that change what the strip should show, and a class has tens of
     * people, so redrawing from scratch is simpler than patching and costs nothing.
     */
    private fun refresh(room: Room) {
        val people: List<Participant> = listOf(room.localParticipant) + room.remoteParticipants.values
        val tiles = mutableListOf<VideoTile>()
        tracks.clear()
        for (person in people) {
            val local = person === room.localParticipant
            val id = person.identity?.value ?: continue
            val role = SeatRole.fromMetadata(person.metadata)
            // Tokens from older servers carry no role; there only trainers could share a
            // screen, so that grant still marks them (as the web classroom does).
            val trainer = role?.isTrainer
                ?: (person.permissions?.canPublishSources?.contains(Track.Source.SCREEN_SHARE) == true)
            val name = person.name?.takeIf { it.isNotBlank() } ?: context.getString(R.string.video_someone)
            val camera = person.getTrackPublication(Track.Source.CAMERA)
            val cameraTrack = camera?.track as? VideoTrack
            if (cameraTrack != null && camera.muted.not()) tracks[id] = cameraTrack
            tiles += VideoTile(id, name, trainer, screen = false, local = local, hasVideo = id in tracks, speaking = person.isSpeaking)
            val screen = person.getTrackPublication(Track.Source.SCREEN_SHARE)
            val screenTrack = screen?.track as? VideoTrack
            if (screenTrack != null && !screen.muted) {
                tracks["$id-screen"] = screenTrack
                tiles += VideoTile("$id-screen", name, trainer, screen = true, local = local, hasVideo = true)
            }
        }
        val mine = room.localParticipant.permissions?.canPublishSources.orEmpty()
        _ui.update {
            it.copy(
                tiles = VideoTiles.ordered(tiles),
                rights = MediaRights(
                    microphone = Track.Source.MICROPHONE in mine,
                    camera = Track.Source.CAMERA in mine,
                    screen = Track.Source.SCREEN_SHARE in mine,
                ),
                microphoneOn = room.localParticipant.isMicrophoneEnabled,
                cameraOn = room.localParticipant.isCameraEnabled,
            )
        }
    }

    fun setMicrophone(on: Boolean) = scope.launch {
        val current = room ?: return@launch
        runCatching { current.localParticipant.setMicrophoneEnabled(on) }
        refresh(current)
    }

    fun setCamera(on: Boolean) = scope.launch {
        val current = room ?: return@launch
        runCatching { current.localParticipant.setCameraEnabled(on) }
        refresh(current)
    }

    fun leave() {
        job?.cancel()
        job = null
        release()
        _ui.value = VideoUi()
    }

    private fun release() {
        val old = room ?: return
        room = null
        tracks.clear()
        old.disconnect()
        old.release()
    }
}

/**
 * The strip above the lesson: the big picture (a shared screen or the trainer), a row
 * of everyone else, and the learner's own buttons. Collapsible, because on a phone the
 * lesson needs the room; the audio keeps playing while it is hidden.
 */
@Composable
fun ClassVideoPanel(
    ui: VideoUi,
    video: ClassVideo?,
    handRaised: Boolean,
    onHand: (Boolean) -> Unit,
    onRetry: () -> Unit,
    modifier: Modifier = Modifier,
) {
    var shown by remember { mutableStateOf(true) }
    Column(modifier.fillMaxWidth().padding(horizontal = 8.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
        when (ui.phase) {
            VideoUi.Phase.Waiting -> Notice(stringResource(R.string.video_waiting), busy = true)
            VideoUi.Phase.Connecting -> Notice(stringResource(R.string.video_connecting), busy = true)
            VideoUi.Phase.Reconnecting -> Notice(stringResource(R.string.video_reconnecting), busy = true)
            VideoUi.Phase.Failed -> {
                Notice(ui.error ?: stringResource(R.string.video_failed), busy = false)
                OutlinedButton(onClick = onRetry) { Text(stringResource(R.string.video_try_again)) }
            }
            else -> Unit
        }
        if (ui.phase == VideoUi.Phase.Connected && shown) {
            val big = ui.spotlight
            if (big != null) {
                Tile(big, video, Modifier.fillMaxWidth().heightIn(max = 220.dp).aspectRatio(16f / 9f, matchHeightConstraintsFirst = true).align(Alignment.CenterHorizontally))
            }
            val others = ui.tiles.filter { it.id != big?.id }
            if (others.isNotEmpty()) {
                LazyRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    items(others, key = { it.id }) { Tile(it, video, Modifier.width(96.dp).height(72.dp)) }
                }
            }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
            if (ui.phase == VideoUi.Phase.Connected) {
                MediaButtons(ui, video)
                OutlinedButton(onClick = { shown = !shown }) {
                    Text(stringResource(if (shown) R.string.video_hide else R.string.video_show))
                }
            }
            FilledTonalButton(onClick = { onHand(!handRaised) }) {
                Icon(painterResource(R.drawable.ic_hand), contentDescription = null)
                Text(stringResource(if (handRaised) R.string.video_hand_down else R.string.video_hand_up), modifier = Modifier.padding(start = 6.dp))
            }
        }
    }
}

@Composable
private fun Notice(text: String, busy: Boolean) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        modifier = Modifier.semantics { liveRegion = LiveRegionMode.Polite },
    ) {
        if (busy) CircularProgressIndicator(Modifier.width(18.dp).height(18.dp), strokeWidth = 2.dp)
        Text(text, style = MaterialTheme.typography.bodyMedium)
    }
}

/**
 * Microphone and camera, each shown only when the trainer allows it. The first time
 * one is switched on Android asks for the permission; if the learner says no, the
 * button stays off and nothing else changes.
 */
@Composable
private fun MediaButtons(ui: VideoUi, video: ClassVideo?) {
    val context = LocalContext.current
    var pending by remember { mutableStateOf<String?>(null) }
    val ask = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { granted ->
        if (granted) when (pending) {
            Manifest.permission.RECORD_AUDIO -> video?.setMicrophone(true)
            Manifest.permission.CAMERA -> video?.setCamera(true)
        }
        pending = null
    }
    fun turnOn(permission: String, then: () -> Unit) {
        if (ContextCompat.checkSelfPermission(context, permission) == PackageManager.PERMISSION_GRANTED) then()
        else {
            pending = permission
            ask.launch(permission)
        }
    }
    if (ui.rights.microphone) {
        val label = stringResource(if (ui.microphoneOn) R.string.video_mic_off else R.string.video_mic_on)
        FilledTonalButton(
            onClick = { if (ui.microphoneOn) video?.setMicrophone(false) else turnOn(Manifest.permission.RECORD_AUDIO) { video?.setMicrophone(true) } },
            modifier = Modifier.semantics { contentDescription = label },
        ) { Icon(painterResource(if (ui.microphoneOn) R.drawable.ic_mic else R.drawable.ic_mic_off), contentDescription = null) }
    }
    if (ui.rights.camera) {
        val label = stringResource(if (ui.cameraOn) R.string.video_camera_off else R.string.video_camera_on)
        FilledTonalButton(
            onClick = { if (ui.cameraOn) video?.setCamera(false) else turnOn(Manifest.permission.CAMERA) { video?.setCamera(true) } },
            modifier = Modifier.semantics { contentDescription = label },
        ) { Icon(painterResource(if (ui.cameraOn) R.drawable.ic_videocam else R.drawable.ic_videocam_off), contentDescription = null) }
    }
}

/** One person or shared screen. Without a picture it shows their name on a dark card. */
@Composable
private fun Tile(tile: VideoTile, video: ClassVideo?, modifier: Modifier) {
    val ring = if (tile.speaking) brandColor(BrandToken.Ember) else Color.Transparent
    val label = when {
        tile.screen -> stringResource(R.string.video_screen_of, tile.name)
        tile.local -> stringResource(R.string.video_you)
        tile.trainer -> stringResource(R.string.video_trainer, tile.name)
        else -> tile.name
    }
    Box(
        modifier
            .clip(RoundedCornerShape(10.dp))
            .background(Color(0xFF1F2328))
            .border(2.dp, ring, RoundedCornerShape(10.dp))
            .semantics { contentDescription = label },
    ) {
        val track = video?.track(tile.id)
        if (tile.hasVideo && track != null && !LocalInspectionMode.current) {
            VideoTrackView(track, video, mirror = tile.local && !tile.screen, Modifier.fillMaxSize())
        }
        Text(
            label,
            color = Color.White,
            style = MaterialTheme.typography.labelSmall,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
            modifier = Modifier.align(Alignment.BottomStart).background(Color(0x99000000)).padding(horizontal = 6.dp, vertical = 2.dp),
        )
    }
}

/**
 * LiveKit draws into a TextureView (a SurfaceView would sit above Compose and ignore
 * the rounded corners). The renderer is tied to the track while it is on screen and
 * released when it scrolls away, so a class of thirty doesn't decode thirty videos.
 */
@Composable
internal fun VideoTrackView(track: VideoTrack, video: ClassVideo, mirror: Boolean, modifier: Modifier) {
    val context = LocalContext.current
    val renderer = remember(track) {
        TextureViewRenderer(context).also { view ->
            video.roomForRenderer()?.initVideoRenderer(view)
            view.setMirror(mirror)
        }
    }
    DisposableEffect(track, renderer) {
        track.addRenderer(renderer)
        onDispose {
            track.removeRenderer(renderer)
            renderer.release()
        }
    }
    AndroidView(factory = { renderer }, modifier = modifier)
}
