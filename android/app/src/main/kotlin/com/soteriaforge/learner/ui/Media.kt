package com.soteriaforge.learner.ui

import android.annotation.SuppressLint
import android.speech.tts.TextToSpeech
import android.view.ViewGroup
import android.webkit.WebView
import androidx.annotation.OptIn
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.media3.common.MediaItem
import androidx.media3.common.Player
import androidx.media3.common.util.UnstableApi
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.ui.PlayerView
import coil3.compose.AsyncImage
import com.soteriaforge.forgeapi.ApiException
import com.soteriaforge.forgelearn.AssetStore
import com.soteriaforge.forgelearn.LearnApi
import com.soteriaforge.forgelearn.OfflineLibrary
import com.soteriaforge.learner.R
import java.util.Locale

/**
 * What the lesson screens need from the app: the API, where this person's lessons are
 * saved, and the site address YouTube's player wants as a Referer. Handed down the tree
 * once (a CompositionLocal) instead of threaded through every quiz and game parameter.
 */
data class LearnEnv(
    val learn: LearnApi,
    val library: OfflineLibrary?,
    val assets: AssetStore?,
    /** A shared tablet: web content keeps nothing between learners. */
    val sharedDevice: Boolean,
    /** e.g. https://soteriaforge.online, sent as the Referer for embedded players. */
    val webOrigin: String?,
)

val LocalLearn = staticCompositionLocalOf<LearnEnv?> { null }

@Composable
fun learnEnv(): LearnEnv = checkNotNull(LocalLearn.current) { "Lesson screens need LocalLearn" }

/**
 * Where to load a picture or a recording from: an `asset:<uuid>` ref goes through the asset
 * store (a saved file when the course is kept offline, else a short-lived signed link),
 * and a plain https link is used as it is. Null while resolving or when it can't be had.
 */
@Composable
fun rememberSource(src: String?): String? {
    val assets = LocalLearn.current?.assets
    val resolved by produceState<String?>(null, src, assets) {
        value = when {
            src.isNullOrBlank() -> null
            src.startsWith("asset:") -> try {
                assets?.url(src)
            } catch (e: ApiException) {
                null // offline and not saved: the caller shows the description instead
            }
            src.startsWith("https://") -> src
            else -> null
        }
    }
    return resolved
}

/**
 * A lesson picture. When it can't be loaded (offline and not saved) the description is
 * shown in its place, so the slide still makes sense; TalkBack always reads [alt].
 */
@Composable
fun AssetImage(src: String, alt: String, modifier: Modifier = Modifier, contentScale: ContentScale = ContentScale.Fit) {
    val url = rememberSource(src)
    if (url == null) {
        Box(
            modifier.fillMaxWidth().aspectRatio(16f / 9f).clip(RoundedCornerShape(12.dp)).background(MaterialTheme.colorScheme.surfaceVariant),
            contentAlignment = Alignment.Center,
        ) {
            Text(alt.ifBlank { stringResource(R.string.picture_unavailable) }, style = MaterialTheme.typography.bodySmall, modifier = Modifier.padding(12.dp))
        }
    } else {
        AsyncImage(
            model = url,
            contentDescription = alt.ifBlank { null },
            contentScale = contentScale,
            modifier = modifier.clip(RoundedCornerShape(12.dp)),
        )
    }
}

/**
 * A video file (uploaded to Forge, or a direct .mp4 link) in Media3's player, with its own
 * controls, captions button and full-screen. [onEnded] fires when it plays to the end.
 * The player is released when the video leaves the screen, so nothing plays on behind a
 * closed lesson.
 */
@OptIn(UnstableApi::class)
@Composable
fun VideoPlayer(url: String, modifier: Modifier = Modifier, onEnded: () -> Unit = {}) {
    val context = LocalContext.current
    val player = remember(url) {
        ExoPlayer.Builder(context).build().apply {
            setMediaItem(MediaItem.fromUri(url))
            prepare()
        }
    }
    DisposableEffect(player) {
        val listener = object : Player.Listener {
            override fun onPlaybackStateChanged(state: Int) {
                if (state == Player.STATE_ENDED) onEnded()
            }
        }
        player.addListener(listener)
        onDispose {
            player.removeListener(listener)
            player.release()
        }
    }
    AndroidView(
        factory = { PlayerView(it).apply { this.player = player; setShowSubtitleButton(true) } },
        modifier = modifier.fillMaxWidth().aspectRatio(16f / 9f).clip(RoundedCornerShape(12.dp)).background(Color.Black),
    )
}

/**
 * A Vimeo or YouTube player page shown inline. YouTube's embed refuses to play without a
 * Referer (its "error 153"), so we send the Forge website's address, the same one the web
 * app embeds from. The WebView is destroyed with the slide.
 */
@SuppressLint("SetJavaScriptEnabled")
@Composable
fun WebEmbed(url: String, referrer: String?, modifier: Modifier = Modifier) {
    AndroidView(
        factory = { context ->
            WebView(context).apply {
                layoutParams = ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)
                settings.javaScriptEnabled = true
                settings.mediaPlaybackRequiresUserGesture = true
                setBackgroundColor(android.graphics.Color.BLACK)
                loadUrl(url, referrer?.let { mapOf("Referer" to it) }.orEmpty())
            }
        },
        onRelease = { it.destroy() },
        modifier = modifier.fillMaxWidth().aspectRatio(16f / 9f).clip(RoundedCornerShape(12.dp)),
    )
}

/**
 * Plays one recording at a time (slide narration, a question read aloud by Coach Ray).
 * One player per screen, so moving to the next slide always stops the last voice first.
 */
class Narrator(private val player: ExoPlayer) {
    var playing by mutableStateOf(false)
        private set

    init {
        player.addListener(object : Player.Listener {
            override fun onIsPlayingChanged(isPlaying: Boolean) {
                playing = isPlaying
            }
        })
    }

    fun play(url: String) {
        player.setMediaItem(MediaItem.fromUri(url))
        player.prepare()
        player.play()
    }

    fun pause() = player.pause()

    fun stop() {
        player.stop()
        player.clearMediaItems()
    }

    fun release() = player.release()
}

@Composable
fun rememberNarrator(): Narrator {
    val context = LocalContext.current
    val narrator = remember { Narrator(ExoPlayer.Builder(context).build()) }
    DisposableEffect(narrator) { onDispose { narrator.release() } }
    return narrator
}

/**
 * The phone's own voice, for Listen when there's no recorded clip. Many Forge learners
 * read little (Jay's rule: pictures and sound carry the question), so every question,
 * game and slide script can be read out. Speaks in the app's language (English or Spanish).
 */
class Speaker(context: android.content.Context) {
    private var ready = false
    private val tts: TextToSpeech = TextToSpeech(context.applicationContext) { status ->
        ready = status == TextToSpeech.SUCCESS
    }

    fun speak(text: String) {
        if (!ready) return
        tts.language = Locale.getDefault()
        tts.speak(text, TextToSpeech.QUEUE_FLUSH, null, "forge-listen")
    }

    fun stop() {
        tts.stop()
    }

    fun shutdown() = tts.shutdown()
}

@Composable
fun rememberSpeaker(): Speaker {
    val context = LocalContext.current
    val speaker = remember { Speaker(context) }
    DisposableEffect(speaker) { onDispose { speaker.shutdown() } }
    return speaker
}

/**
 * "Listen": plays the recorded clip when there is one, else reads [text] with the
 * phone's voice. The button says what it does for TalkBack users too.
 */
@Composable
fun ListenButton(text: String, clip: String? = null, narrator: Narrator? = null, speaker: Speaker? = null) {
    val clipUrl = rememberSource(clip)
    val ownSpeaker = speaker ?: rememberSpeaker()
    val label = stringResource(R.string.listen)
    OutlinedButton(
        onClick = {
            if (clipUrl != null && narrator != null) narrator.play(clipUrl) else ownSpeaker.speak(text)
        },
        modifier = Modifier.semantics { contentDescription = label },
    ) { Text("🔊 $label") }
}
