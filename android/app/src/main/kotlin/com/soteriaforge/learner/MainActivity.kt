package com.soteriaforge.learner

import android.content.ActivityNotFoundException
import android.content.Intent
import androidx.core.net.toUri
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LifecycleEventEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.soteriaforge.forgeauth.PasskeyRequest
import com.soteriaforge.forgeauth.SignInFlow
import com.soteriaforge.forgeauth.SignInState
import com.soteriaforge.forgelearn.AppUpdateStatus
import com.soteriaforge.forgelive.JoinLink
import com.soteriaforge.learner.ui.ForgeTheme
import com.soteriaforge.learner.ui.LearnEnv
import com.soteriaforge.learner.ui.LearnerShell
import com.soteriaforge.learner.ui.LiveControls
import com.soteriaforge.learner.ui.LocalLearn
import com.soteriaforge.learner.ui.SignInActions
import com.soteriaforge.learner.ui.SignInRoot
import com.soteriaforge.learner.ui.StartingScreen
import com.soteriaforge.learner.ui.UpdateRequiredScreen

class MainActivity : ComponentActivity() {
    private val model: AppViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        // Android 15+ draws apps edge to edge anyway; opting in on older versions too keeps
        // the layout the same everywhere (screens pad themselves with safeDrawingPadding).
        enableEdgeToEdge()
        super.onCreate(savedInstanceState)
        setContent { ForgeAppContent(model, ::openStore) }
        if (savedInstanceState == null) handleLink(intent)
    }

    // The activity is singleTop, so a join link tapped while the app is open lands here.
    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        handleLink(intent)
    }

    /** `forgeimmersive://join?code=...`: a class QR code scanned with the phone's camera. */
    private fun handleLink(intent: Intent?) {
        val data = intent?.data ?: return
        if (intent.action == Intent.ACTION_VIEW && data.scheme == JoinLink.SCHEME && data.host == "join") {
            model.openJoinLink(data.toString())
        }
    }

    /** Google Play's page for this app (the server can name another store link). */
    private fun openStore() {
        val url = model.storeUrl ?: "https://play.google.com/store/apps/details?id=$packageName"
        try {
            startActivity(Intent(Intent.ACTION_VIEW, url.toUri()))
        } catch (e: ActivityNotFoundException) {
            // No browser or Play Store (a locked-down kiosk): nothing more we can do here.
        }
    }
}

@Composable
private fun ForgeAppContent(model: AppViewModel, openStore: () -> Unit) {
    val theme by model.theme.collectAsStateWithLifecycle()
    val starting by model.starting.collectAsStateWithLifecycle()
    val update by model.update.collectAsStateWithLifecycle()
    val state by model.signIn.state.collectAsStateWithLifecycle()
    val busy by model.signIn.busy.collectAsStateWithLifecycle()
    val error by model.signIn.error.collectAsStateWithLifecycle()
    val deviceTenant by model.signIn.deviceTenant.collectAsStateWithLifecycle()
    val home by model.home.collectAsStateWithLifecycle()
    val stores by model.stores.collectAsStateWithLifecycle()
    val liveSession by model.liveSession.collectAsStateWithLifecycle()
    val join by model.join.collectAsStateWithLifecycle()
    val pendingJoin by model.pendingJoin.collectAsStateWithLifecycle()

    // Coming back to the app (after a day on the shelf, or from Google Play): ask again
    // whether this build is current.
    LifecycleEventEffect(Lifecycle.Event.ON_RESUME) {
        model.checkForUpdate()
        // Back in signal after a shift offline: send what was finished meanwhile.
        model.syncOutbox()
    }

    ForgeTheme(brand = theme) {
        val signedIn = state as? SignInState.SignedIn
        when {
            update == AppUpdateStatus.Required -> UpdateRequiredScreen(openStore)
            starting -> StartingScreen()
            signedIn != null -> CompositionLocalProvider(
                LocalLearn provides LearnEnv(
                    learn = model.learn,
                    library = stores?.library,
                    assets = stores?.assets,
                    sharedDevice = deviceTenant != null,
                    webOrigin = model.webOrigin,
                ),
            ) {
                LearnerShell(
                me = signedIn.me,
                home = home,
                update = update,
                updateNote = model.updateNote,
                versionName = BuildConfig.VERSION_NAME,
                onRefresh = { model.refreshHome() },
                onOpenStore = openStore,
                    onSignOut = { model.signOut() },
                    onAvatarChanged = { model.signIn.updateAvatar(it.avatar, it.avatarUrl) },
                    live = LiveControls(
                        session = liveSession,
                        api = model.liveApi,
                        join = join,
                        pendingJoin = pendingJoin,
                        onJoin = { model.joinClass(it) },
                        onLeave = { model.leaveClass() },
                        onClearError = { model.clearJoinError() },
                    ),
                )
            }
            else -> SignInRoot(state, deviceTenant, busy, error, model.signIn.lastTenant, actionsFor(model))
        }
    }
}

/** The sign-in screens' buttons, each run in the view model's scope. */
private fun actionsFor(model: AppViewModel): SignInActions {
    val flow: SignInFlow = model.signIn
    return object : SignInActions {
        override fun signIn(email: String, password: String, tenant: String) { model.run { flow.signIn(email, password, tenant) } }
        override fun sendCode(email: String) { model.run { flow.sendCode(email) } }
        override fun verifyCode(email: String, code: String) { model.run { flow.verifyCode(email, code) } }
        override fun verifyMfa(challenge: String, code: String) { model.run { flow.verifyMfa(challenge, code) } }
        override fun chooseTenant(ticket: String, tenant: String) { model.run { flow.chooseTenant(ticket, tenant) } }
        override fun requestReset(email: String, tenant: String, sent: (Boolean) -> Unit) {
            model.run { sent(flow.requestPasswordReset(email, tenant)) }
        }
        override fun setUpDevice(number: String) { model.run { flow.setUpDevice(number) } }
        override fun forgetDevice() = flow.forgetDevice()
        override fun signInWithPin(username: String, pin: String) { model.run { flow.signInWithPin(username, pin) } }
        override fun passkey(prompt: suspend (PasskeyRequest) -> String?) { model.signInWithPasskey(prompt) }
        override fun startOver() = flow.startOver()
        override fun clearError() = flow.clearError()
    }
}
