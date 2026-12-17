package com.soteriaforge.learner

import android.app.Application
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import com.soteriaforge.forgeapi.ApiException
import com.soteriaforge.forgeapi.branding
import com.soteriaforge.forgeauth.PasskeyRequest
import com.soteriaforge.forgeauth.SignInState
import com.soteriaforge.forgebrand.ForgeTheme
import com.soteriaforge.forgelearn.AppUpdateStatus
import com.soteriaforge.forgelearn.MyEnrollment
import com.soteriaforge.forgelearn.ScoreCard
import com.soteriaforge.forgelearn.status
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

/** Home's data: what the learner is enrolled in and their score card. */
data class HomeData(
    val enrollments: List<MyEnrollment> = emptyList(),
    val score: ScoreCard? = null,
    val loaded: Boolean = false,
    val offline: Boolean = false,
)

/**
 * The app's one view model. Sign-in lives in [SignInFlow] (plain Kotlin, tested on the
 * JVM); this adds what needs Android: the coroutine scope that survives rotation and
 * folding, the app version, and the organization's colors.
 */
class AppViewModel(app: Application) : AndroidViewModel(app) {
    private val forge = app as ForgeApp
    val signIn = forge.signIn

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
                    loadBranding(state.me.tenant?.id)
                    refreshHome()
                } else {
                    _theme.value = signIn.deviceTenant.value?.let { brandingFor(it.id) } ?: ForgeTheme.Forge
                    _home.value = HomeData()
                }
            }
        }
    }

    /** Runs on launch and when the app comes back to the front, before sign-in too. */
    fun checkForUpdate() = viewModelScope.launch {
        val info = try { forge.learn.appVersion() } catch (e: ApiException) { return@launch }
        updateNote = info.note
        storeUrl = info.storeUrl
        _update.value = info.status(BuildConfig.VERSION_NAME)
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
        _home.value = HomeData(
            enrollments = enrollments.getOrDefault(_home.value.enrollments),
            // The score card is extra: Home works without it.
            score = card.await().getOrNull(),
            loaded = true,
            offline = offline,
        )
    }

    fun run(work: suspend () -> Unit) = viewModelScope.launch { work() }

    fun signInWithPasskey(prompt: suspend (PasskeyRequest) -> String?) = run { signIn.signInWithPasskey(prompt) }

    fun signOut() = run { signIn.signOut() }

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
