package com.soteriaforge.learner.ui

import android.app.ActivityManager
import android.content.Context
import android.provider.Settings
import androidx.annotation.OptIn
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalInspectionMode
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.media3.common.AudioAttributes
import androidx.media3.common.C
import androidx.media3.common.MediaItem
import androidx.media3.common.Player
import androidx.media3.common.util.UnstableApi
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.ui.AspectRatioFrameLayout
import androidx.media3.ui.PlayerView
import com.soteriaforge.learner.R
import kotlinx.coroutines.delay

// The Trainovations intro: the explainer video's 7-second logo animation, once per app
// launch, after Android's own splash (the same charcoal, so it starts from a blank
// screen). Same rules as the iPhone app's IntroSplash.swift and the web's splash:
// - a tap or Skip ends it; the video ends it on its own;
// - its sound is "movie" audio that doesn't take over: music the learner was playing
//   keeps going, and the phone's media volume governs it;
// - with "Remove animations" on, or on a low-memory phone, the finished logo shows still
//   for 1.5 seconds instead.
// The video file is the web's copy (libs/ui/src/assets/forge/intro/), in res/raw.

/** Charcoal, the launch screen's colour, so the hand-over from Android's splash is seamless. */
private val Charcoal = Color(0xFF1F2328)

/** Set once the intro has played in this run of the app, so rotating doesn't replay it. */
object IntroGate {
    var played = false
}

@Composable
fun IntroSplash(onDone: () -> Unit) {
    val context = LocalContext.current
    // A still logo when the learner turned animations off, and on low-memory phones
    // (Android Go), where starting a video decoder at launch costs more than it's worth.
    val still = remember {
        val noAnimations = Settings.Global.getFloat(context.contentResolver, Settings.Global.ANIMATOR_DURATION_SCALE, 1f) == 0f
        val lowMemory = (context.getSystemService(Context.ACTIVITY_SERVICE) as? ActivityManager)?.isLowRamDevice == true
        noAnimations || lowMemory
    }
    val finish = {
        IntroGate.played = true
        onDone()
    }
    Box(
        Modifier
            .fillMaxSize()
            .background(Charcoal)
            .clickable(
                interactionSource = remember { MutableInteractionSource() },
                indication = null,
                onClickLabel = stringResource(R.string.intro_skip),
                onClick = finish,
            ),
        contentAlignment = Alignment.Center,
    ) {
        if (still || LocalInspectionMode.current) {
            Image(painterResource(R.drawable.intro_logo), contentDescription = stringResource(R.string.intro_label))
            LaunchedEffect(Unit) {
                delay(1_500)
                finish()
            }
        } else {
            IntroVideo(onEnded = finish)
        }
        TextButton(onClick = finish, modifier = Modifier.align(Alignment.BottomEnd).safeDrawingPadding().padding(16.dp)) {
            Text(stringResource(R.string.intro_skip), color = Color.White)
        }
    }
}

@OptIn(UnstableApi::class)
@Composable
private fun IntroVideo(onEnded: () -> Unit) {
    val context = LocalContext.current
    val player = remember {
        ExoPlayer.Builder(context).build().apply {
            // handleAudioFocus = false: don't pause the learner's music for a logo.
            setAudioAttributes(AudioAttributes.Builder().setUsage(C.USAGE_MEDIA).setContentType(C.AUDIO_CONTENT_TYPE_MOVIE).build(), false)
            setMediaItem(MediaItem.fromUri("android.resource://${context.packageName}/${R.raw.trainovations_intro}"))
            prepare()
            playWhenReady = true
        }
    }
    DisposableEffect(player) {
        val listener = object : Player.Listener {
            override fun onPlaybackStateChanged(state: Int) {
                if (state == Player.STATE_ENDED) onEnded()
            }

            override fun onPlayerError(error: androidx.media3.common.PlaybackException) {
                // A phone that can't decode it (very rare): skip straight to the app.
                onEnded()
            }
        }
        player.addListener(listener)
        onDispose {
            player.removeListener(listener)
            player.release()
        }
    }
    AndroidView(
        factory = {
            PlayerView(it).apply {
                useController = false
                resizeMode = AspectRatioFrameLayout.RESIZE_MODE_FIT
                setShutterBackgroundColor(Charcoal.toArgb())
                this.player = player
            }
        },
        modifier = Modifier.fillMaxSize(),
    )
}
