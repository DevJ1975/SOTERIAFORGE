package com.soteriaforge.learner

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.soteriaforge.forgeapi.ApiException
import com.soteriaforge.forgeapi.branding
import com.soteriaforge.forgeauth.PasskeyRequest
import com.soteriaforge.forgeauth.SignInState
import com.soteriaforge.forgebrand.ForgeTheme
import com.soteriaforge.forgelearn.Announcement
import com.soteriaforge.forgelearn.AppLink
import com.soteriaforge.forgelearn.AppUpdateStatus
import com.soteriaforge.forgelearn.AssetStore
import com.soteriaforge.forgelearn.OfflineLibrary
import com.soteriaforge.forgelearn.MyEnrollment
import com.soteriaforge.forgelearn.ReadMessages
import com.soteriaforge.forgelearn.ScoreCard
import com.soteriaforge.forgelearn.announcements
import com.soteriaforge.forgelearn.status
import com.soteriaforge.forgelearn.unregisterPush
import com.soteriaforge.learner.push.Push
import com.soteriaforge.forgelive.JoinLink
import com.soteriaforge.forgelive.LiveSession
import com.soteriaforge.learner.ui.JoinUi
import com.soteriaforge.learner.ui.Sharing
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import androidx.core.content.edit

/** Home's data: what the learner is enrolled in and their score card. */
data class HomeData(
    val enrollments: List<MyEnrollment> = emptyList(),
    val score: ScoreCard? = null,
    val loaded: Boolean = false,
    val offline: Boolean = false,
)

/** Where the signed-in person's lessons are saved and their offline progress waits. */
data class OfflineStores(val library: OfflineLibrary, val assets: AssetStore)

/**
 * The app's one view model. Sign-in lives in [SignInFlow] (plain Kotlin, tested on the
 * JVM); this adds what needs Android: the coroutine scope that survives rotation and
 * folding, the app version, and the organization's colors.
 */
class AppViewModel(app: Application) : AndroidViewModel(app) {
    private val forge = app as ForgeApp
    val signIn = forge.signIn
    val learn get() = forge.learn

    private val _theme = MutableStateFlow(ForgeTheme.Forge)
    val theme: StateFlow<ForgeTheme> = _theme.asStateFlow()

    private val _update = MutableStateFlow<AppUpdateStatus>(AppUpdateStatus.Current)
    val update: StateFlow<AppUpdateStatus> = _update.asStateFlow()
    var updateNote: String? = null
        private set
    var storeUrl: String? = null
        private set

    private val _home = MutableStateFlow(HomeData())
    val home: StateFlow<HomeData> = _home.asStateFlow()

    /** Set while someone is signed in; the lesson screens read and save through it. */
    private val _stores = MutableStateFlow<OfflineStores?>(null)
    val stores: StateFlow<OfflineStores?> = _stores.asStateFlow()

    /** Splash until we know whether saved tokens still work, so sign-in doesn't flash. */
    private val _starting = MutableStateFlow(true)
    val starting: StateFlow<Boolean> = _starting.asStateFlow()

    init {
        viewModelScope.launch {
            checkForUpdate()
            signIn.applyManagedTenant(forge.managed.tenantNumber)
            signIn.restore()
            _starting.value = false
        }
        // Whoever signs in, load their organization's colors and their Home.
        viewModelScope.launch {
            signIn.state.collect { state ->
                if (state is SignInState.SignedIn) {
                    val tenant = state.me.tenant?.id ?: "default"
                    _stores.value = OfflineStores(forge.library(tenant, state.me.member.uid), forge.assets(tenant))
                    loadBranding(state.me.tenant?.id)
                    readMessages = ReadMessages(state.me.member.uid, PrefsStorage(app))
                    refreshHome()
                    syncOutbox()
                    loadMessages()
                    forge.registerPush()
                } else {
                    _stores.value = null
                    _theme.value = signIn.deviceTenant.value?.let { brandingFor(it.id) } ?: ForgeTheme.Forge
                    _home.value = HomeData()
                    _messages.value = emptyList()
                    _unread.value = 0
                    readMessages = null
                }
            }
        }
    }

    // ---- messages and links from notifications -------------------------------------

    private val _messages = MutableStateFlow<List<Announcement>>(emptyList())
    val messages: StateFlow<List<Announcement>> = _messages.asStateFlow()

    private val _unread = MutableStateFlow(0)
    val unread: StateFlow<Int> = _unread.asStateFlow()

    private var readMessages: ReadMessages? = null

    /** Reloads Messages; on start, on sign-in, on return to the app and when Messages opens. */
    fun loadMessages() = viewModelScope.launch {
        val inbox = try { forge.learn.announcements() } catch (e: ApiException) { return@launch }
        _messages.value = inbox
        _unread.value = readMessages?.unread(inbox) ?: 0
    }

    fun markRead(ids: Collection<String>) {
        val reads = readMessages ?: return
        reads.markRead(ids, _messages.value)
        _unread.value = reads.unread(_messages.value)
    }

    /** Where a tapped notification (or a link) wants the app to go, until the shell goes there. */
    private val _route = MutableStateFlow<AppLink?>(null)
    val route: StateFlow<AppLink?> = _route.asStateFlow()

    /** A `forgeimmersive://` link from a notification or from outside the app. */
    fun openLink(link: String) {
        when (val target = AppLink.parse(link)) {
            is AppLink.Join -> openJoinLink(target.url)
            null -> Unit
            else -> {
                if (target is AppLink.Messages) loadMessages()
                _route.value = target
            }
        }
    }

    fun routeHandled() {
        _route.value = null
    }

    // ---- live classes -------------------------------------------------------------
    // The class a learner is in lives here, not in a screen: rotating, folding or
    // resizing a DeX window rebuilds screens, and none of that may drop anyone out of a
    // class or make them answer again.

    val liveApi get() = forge.live

    private val _liveSession = MutableStateFlow<LiveSession?>(null)
    val liveSession: StateFlow<LiveSession?> = _liveSession.asStateFlow()

    private val _join = MutableStateFlow(JoinUi())
    val join: StateFlow<JoinUi> = _join.asStateFlow()

    /** A join link the app was opened with (a QR code scanned with the phone's camera). */
    private val _pendingJoin = MutableStateFlow<String?>(null)
    val pendingJoin: StateFlow<String?> = _pendingJoin.asStateFlow()

    fun openJoinLink(link: String) {
        _pendingJoin.value = link
    }

    /** Join by a typed code, a scanned QR code or a join link. */
    fun joinClass(text: String) = viewModelScope.launch {
        _pendingJoin.value = null
        val app = getApplication<Application>()
        val link = JoinLink.parse(text)
        if (link == null) {
            _join.value = JoinUi(error = app.getString(R.string.live_not_a_code))
            return@launch
        }
        val me = (signIn.state.value as? SignInState.SignedIn)?.me ?: return@launch
        // A QR code carries the company it is for: don't send another company's code to
        // this company's server (it would only say "not found").
        val mine = me.tenant?.id
        if (link.tenant != null && mine != null && link.tenant != mine) {
            _join.value = JoinUi(error = app.getString(R.string.live_other_org))
            return@launch
        }
        _join.value = JoinUi(joining = true)
        try {
            val answer = forge.live.join(link.code)
            val session = LiveSession(answer.sessionId, forge.live, viewModelScope)
            if (session.start()) {
                _liveSession.value?.stop()
                _liveSession.value = session
                _join.value = JoinUi()
            } else {
                _join.value = JoinUi(error = session.snapshot.value.error)
            }
        } catch (e: ApiException) {
            _join.value = JoinUi(error = e.message)
        }
    }

    fun leaveClass() {
        _liveSession.value?.stop()
        _liveSession.value = null
        _join.value = JoinUi()
    }

    fun clearJoinError() {
        _join.value = _join.value.copy(error = null)
    }

    /** Runs on launch and when the app comes back to the front, before sign-in too. */
    fun checkForUpdate() = viewModelScope.launch {
        val info = try { forge.learn.appVersion() } catch (e: ApiException) { return@launch }
        updateNote = info.note
        storeUrl = info.storeUrl
        _update.value = info.status(BuildConfig.VERSION_NAME)
    }

    /**
     * Sends completions saved while offline. Runs after sign-in and on every return to
     * the app; anything that still can't go stays queued for next time.
     */
    fun syncOutbox() = viewModelScope.launch {
        val library = _stores.value?.library ?: return@launch
        if (library.pending().isEmpty()) return@launch
        val report = library.flush(forge.learn)
        if (report.sent > 0) refreshHome()
    }

    fun refreshHome() = viewModelScope.launch {
        val list = async { runCatching { forge.learn.enrollments() } }
        val card = async { runCatching { forge.learn.scoreCard() } }
        val enrollments = list.await()
        val offline = (enrollments.exceptionOrNull() as? ApiException)?.isOffline == true
        if ((enrollments.exceptionOrNull() as? ApiException)?.isSignedOut == true) {
            signIn.signOut()
            return@launch
        }
        // Keep the course list for the next offline start; use it when there's no signal.
        val library = _stores.value?.library
        enrollments.getOrNull()?.let { library?.save(it) }
        val fallback = if (offline) library?.enrollments() else null
        _home.value = HomeData(
            enrollments = enrollments.getOrNull() ?: fallback ?: _home.value.enrollments,
            // The score card is extra: Home works without it.
            score = card.await().getOrNull(),
            loaded = true,
            offline = offline,
        )
    }

    /** The website's address (https://soteriaforge.online), sent as the Referer to video players. */
    val webOrigin: String? = forge.api.baseUrl.removePrefix("https://").substringBefore('/').split('.')
        .let { if (it.size > 2) "https://" + it.drop(1).joinToString(".") else null }

    fun run(work: suspend () -> Unit) = viewModelScope.launch { work() }

    fun signInWithPasskey(prompt: suspend (PasskeyRequest) -> String?) = run { signIn.signInWithPasskey(prompt) }

    fun signOut() = run {
        // Send anything waiting first, while this person's session still works.
        // A failure here is fine: whatever couldn't go stays queued for their next sign-in.
        _stores.value?.library?.let { lib ->
            try {
                lib.flush(forge.learn)
            } catch (e: ApiException) {
                // Kept in the outbox.
            }
        }
        // On a shared tablet the next person mustn't see this person's course list. Their
        // unsent progress (if still offline) stays for their next sign-in.
        if (signIn.deviceTenant.value != null) _stores.value?.library?.forgetMember()
        // Certificates and credential files handed to other apps were copied into the
        // cache; they belong to this person, so they go too.
        Sharing.clear(getApplication())
        leaveClass()
        // This person's notifications stop coming to this phone once they've signed out.
        // Done while their session still works.
        Push.savedToken(getApplication())?.let { token ->
            try {
                forge.learn.unregisterPush(token)
            } catch (e: ApiException) {
                // Offline: the server moves the token to whoever signs in next anyway.
            }
        }
        signIn.signOut()
    }

    private suspend fun loadBranding(tenant: String?) {
        _theme.value = tenant?.let { brandingFor(it) } ?: ForgeTheme.Forge
    }

    // Branding is cosmetic: never block the app on it.
    private suspend fun brandingFor(tenant: String): ForgeTheme = try {
        val found = forge.api.branding(tenant)
        ForgeTheme.from(found.branding?.colors.orEmpty(), found.logoUrl, found.name)
    } catch (e: ApiException) {
        ForgeTheme.Forge
    }
}

/** Read-message ids in SharedPreferences (not secret: which announcements were opened). */
private class PrefsStorage(app: Application) : ReadMessages.Storage {
    private val prefs = app.getSharedPreferences("forge-messages", Application.MODE_PRIVATE)
    override fun get(key: String): String? = prefs.getString(key, null)
    override fun set(key: String, value: String) = prefs.edit { putString(key, value) }
}
