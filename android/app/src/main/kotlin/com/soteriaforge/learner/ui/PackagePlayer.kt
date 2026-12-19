package com.soteriaforge.learner.ui

import android.annotation.SuppressLint
import android.view.ViewGroup
import android.webkit.CookieManager
import android.webkit.RenderProcessGoneDetail
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebStorage
import android.webkit.WebView
import android.webkit.WebViewClient
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.core.net.toUri
import androidx.webkit.JavaScriptReplyProxy
import androidx.webkit.WebMessageCompat
import androidx.webkit.WebViewCompat
import androidx.webkit.WebViewFeature
import com.soteriaforge.forgeapi.ApiException
import com.soteriaforge.forgeapi.forgeJson
import com.soteriaforge.forgelearn.CourseOutline
import com.soteriaforge.forgelearn.PackageKind
import com.soteriaforge.forgelearn.ScormLaunch
import com.soteriaforge.forgelearn.cmi5Launch
import com.soteriaforge.forgelearn.cmi5Session
import com.soteriaforge.forgelearn.scormCommit
import com.soteriaforge.forgelearn.scormLaunch
import com.soteriaforge.forgelearn.ProblemContext
import com.soteriaforge.learner.R
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.intOrNull
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put

/** What the WebView shows: the SCORM player framed by our host page, or a cmi5/Unity AU. */
private sealed interface WebContent {
    data class Scorm(val launch: ScormLaunch, val hostOrigin: String) : WebContent
    data class Direct(val url: String) : WebContent
}

/**
 * A SCORM, cmi5 or Unity lesson, full screen. The content runs on its own origin in a
 * WebView, exactly as on the web; progress is saved by the server, never on the device.
 * The Android twin of the iPad's PackagePlayerView.
 *
 * Unity games are WebGL builds, so they run here as they do in Chrome on the same tablet.
 * What the app adds is what a browser tab gives for free: sound without a tap first, no
 * page scroll under a joystick drag, and a way back when Android stops a game that used
 * too much memory (the page would otherwise just go blank).
 */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun PackagePlayer(
    lesson: CourseOutline.LessonSummary,
    kind: PackageKind,
    // "daily" when opened from the Arcade's daily challenge: the server then starts
    // today's shared, ranked run instead of an ordinary attempt.
    challenge: String? = null,
    onClose: () -> Unit,
) {
    val env = learnEnv()
    val scope = rememberCoroutineScope()
    var content by remember { mutableStateOf<WebContent?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    var stopped by remember { mutableStateOf<String?>(null) }
    var status by remember { mutableStateOf<String?>(null) }
    var auSession by remember { mutableStateOf<String?>(null) }
    // Bumped by "Try again": a fresh launch in a new WebView (a used cmi5 token can't be reloaded).
    var attempt by remember { mutableIntStateOf(0) }

    val needsConnection = stringResource(R.string.lesson_needs_connection)
    val askAdmin = stringResource(R.string.lesson_ask_admin)
    LaunchedEffect(attempt) {
        content = null
        error = null
        stopped = null
        try {
            content = when (kind) {
                PackageKind.Scorm -> {
                    val launch = env.learn.scormLaunch(lesson.id)
                    WebContent.Scorm(launch, launch.nativeOrigin ?: throw ApiException(500, askAdmin))
                }
                PackageKind.Cmi5, PackageKind.Unity -> {
                    val launch = env.learn.cmi5Launch(lesson.id, challenge)
                    auSession = launch.id
                    WebContent.Direct(launch.launchUrl)
                }
            }
        } catch (e: ApiException) {
            error = if (e.isOffline) needsConnection else askAdmin
        }
    }

    fun close() {
        scope.launch {
            // Ask once whether the AU reported completion, so Home and the outline catch up.
            auSession?.let { id ->
                try {
                    env.learn.cmi5Session(id)
                } catch (e: ApiException) {
                    // Offline or gone: the server still has whatever the AU reported.
                }
            }
            onClose()
        }
    }
    BackHandler { close() }

    val saving = stringResource(R.string.saving)
    val saved = stringResource(R.string.progress_saved)
    val savedDone = stringResource(R.string.lesson_complete_saved)
    val notSaved = stringResource(R.string.progress_not_saved)
    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text(lesson.title, maxLines = 1) },
                navigationIcon = { TextButton(onClick = { close() }) { Text(stringResource(R.string.done)) } },
                actions = {
                    status?.let { Text(it, style = MaterialTheme.typography.labelSmall, modifier = Modifier.padding(end = 12.dp)) }
                    ReportProblemButton { ProblemContext(lessonId = lesson.id, pageTitle = lesson.title, screen = kind.name.lowercase()) }
                },
            )
        },
    ) { padding ->
        val shown = content
        when {
            stopped != null -> Message(stopped!!, Modifier.padding(padding)) { attempt += 1 }
            error != null -> Message(error!!, Modifier.padding(padding), null)
            shown == null -> Column(Modifier.fillMaxSize().padding(padding), horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.Center) {
                CircularProgressIndicator()
            }
            else -> androidx.compose.runtime.key(attempt) {
                PackageWebView(
                    content = shown,
                    // A personal phone keeps a game's downloaded files between runs, so a 50 MB
                    // simulator isn't fetched again every time. A shared tablet keeps nothing.
                    keepFiles = !env.sharedDevice && kind != PackageKind.Scorm,
                    onCommit = { launchId, sequence, cmi ->
                        status = saving
                        try {
                            val result = env.learn.scormCommit(launchId, sequence, cmi)
                            status = if (result.completion?.completed == true) savedDone else saved
                            true
                        } catch (e: ApiException) {
                            status = notSaved
                            false
                        }
                    },
                    onStop = { stopped = it },
                    modifier = Modifier.padding(padding),
                )
            }
        }
    }
}

@Composable
private fun Message(text: String, modifier: Modifier, onRetry: (() -> Unit)?) {
    Column(modifier.fillMaxSize().safeDrawingPadding().padding(24.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
        Text(text, style = MaterialTheme.typography.bodyLarge)
        onRetry?.let { PrimaryButton(stringResource(R.string.try_again), onClick = it) }
    }
}

@SuppressLint("SetJavaScriptEnabled")
@Composable
private fun PackageWebView(
    content: WebContent,
    keepFiles: Boolean,
    onCommit: suspend (launchId: String, sequence: Int, cmi: JsonObject) -> Boolean,
    onStop: (String) -> Unit,
    modifier: Modifier,
) {
    val scope = rememberCoroutineScope()
    val outOfMemory = stringResource(R.string.lesson_out_of_memory)
    val loadFailed = stringResource(R.string.lesson_load_failed)
    AndroidView(
        modifier = modifier.fillMaxSize(),
        factory = { context ->
            WebView(context).apply {
                layoutParams = ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT)
                settings.javaScriptEnabled = true
                settings.domStorageEnabled = true
                // A game's sound and a SCORM narration are part of the lesson.
                settings.mediaPlaybackRequiresUserGesture = false
                // Unity's page template fills the window and turns on touch controls when it
                // sees a mobile browser, which is what we are.
                settings.useWideViewPort = true
                settings.loadWithOverviewMode = true
                webViewClient = object : WebViewClient() {
                    // Android stopped the page's renderer, almost always a WebGL game that
                    // outgrew its memory. Returning true keeps the app alive; we drop this
                    // WebView and offer a fresh start.
                    override fun onRenderProcessGone(view: WebView, detail: RenderProcessGoneDetail): Boolean {
                        onStop(outOfMemory)
                        (view.parent as? ViewGroup)?.removeView(view)
                        view.destroy()
                        return true
                    }

                    override fun onReceivedError(view: WebView, request: WebResourceRequest, error: WebResourceError) {
                        if (request.isForMainFrame) onStop(loadFailed)
                    }
                }
                when (content) {
                    is WebContent.Scorm -> {
                        // The SCORM bridge: our host page (served as if from the Forge app's
                        // origin) talks to the player in its iframe with postMessage, and to
                        // us through a WebMessageListener that only answers that origin's
                        // main frame. The content's own frames can't reach the app.
                        if (WebViewFeature.isFeatureSupported(WebViewFeature.WEB_MESSAGE_LISTENER)) {
                            val origin = content.hostOrigin.toUri().let { "${it.scheme}://${it.authority}" }
                            WebViewCompat.addWebMessageListener(this, "forge", setOf(origin)) { _, message: WebMessageCompat, _, isMainFrame, reply: JavaScriptReplyProxy ->
                                if (!isMainFrame) return@addWebMessageListener
                                val body = message.data?.let { runCatching { forgeJson.parseToJsonElement(it).jsonObject }.getOrNull() } ?: return@addWebMessageListener
                                val sequence = body["sequence"]?.jsonPrimitive?.intOrNull ?: return@addWebMessageListener
                                val cmi = body["cmi"] as? JsonObject ?: return@addWebMessageListener
                                scope.launch {
                                    val ok = onCommit(content.launch.id, sequence, cmi)
                                    if (WebViewFeature.isFeatureSupported(WebViewFeature.WEB_MESSAGE_LISTENER)) {
                                        reply.postMessage(
                                            buildJsonObject {
                                                put("type", JsonPrimitive(if (ok) "forge.scorm.ack" else "forge.scorm.error"))
                                                put("sequence", sequence)
                                            }.toString(),
                                        )
                                    }
                                }
                            }
                            loadDataWithBaseURL("$origin/", scormHostPage(content.launch), "text/html", "utf-8", null)
                        } else {
                            // A WebView too old for the safe bridge (Android System WebView
                            // below ~84). Play keeps it updated, so this is rare.
                            onStop(loadFailed)
                        }
                    }
                    is WebContent.Direct -> {
                        // A game is a fixed stage: dragging the joystick mustn't scroll the page.
                        isVerticalScrollBarEnabled = false
                        overScrollMode = WebView.OVER_SCROLL_NEVER
                        loadUrl(content.url)
                    }
                }
            }
        },
        onRelease = { view ->
            if (!keepFiles) {
                // Shared tablet: nothing from one learner's lesson is left for the next.
                view.clearCache(true)
                WebStorage.getInstance().deleteAllData()
                CookieManager.getInstance().removeAllCookies(null)
            }
            view.destroy()
        },
    )
}

/**
 * The page the SCORM player sees as its parent: it answers `ready` with `connect` and hands
 * each commit to the app, which acks once the server has it. Same protocol as the web host
 * and the iPad's host page.
 */
internal fun scormHostPage(launch: ScormLaunch): String {
    fun js(text: String) = JsonPrimitive(text).toString().replace("</", "<\\/")
    return """
        <!doctype html><html><head><meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <style>html,body,iframe{margin:0;border:0;width:100%;height:100%;background:#16181C}</style>
        </head><body><iframe id="f" allow="fullscreen; autoplay"></iframe><script>
        const content = ${js(launch.origin)}, launchId = ${js(launch.id)};
        const f = document.getElementById("f");
        f.src = ${js(launch.url)};
        window.addEventListener("message", (e) => {
          if (e.origin !== content || e.source !== f.contentWindow) return;
          const d = e.data;
          if (!d || d.launchId !== launchId) return;
          if (d.type === "forge.scorm.ready") {
            f.contentWindow.postMessage({ type: "forge.scorm.connect", launchId }, content);
          } else if (d.type === "forge.scorm.commit") {
            forge.postMessage(JSON.stringify({ sequence: d.sequence, cmi: d.cmi }));
          }
        });
        forge.onmessage = (e) => {
          const d = JSON.parse(e.data);
          f.contentWindow.postMessage({ type: d.type, launchId, sequence: d.sequence }, content);
        };
        </script></body></html>
    """.trimIndent()
}
