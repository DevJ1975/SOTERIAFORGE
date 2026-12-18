package com.soteriaforge.forgeauth

import com.soteriaforge.forgeapi.ApiException
import com.soteriaforge.forgeapi.EmailVerifyAnswer
import com.soteriaforge.forgeapi.Me
import com.soteriaforge.forgeapi.lookupTenant
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.serialization.Serializable

/** Where the learner is in signing in. The screens are drawn from this alone. */
sealed interface SignInState {
    data object SignedOut : SignInState
    data class NeedsMfa(val challenge: String) : SignInState
    data class CodeSent(val email: String) : SignInState
    data class ChoosingTenant(val ticket: String, val tenants: List<EmailVerifyAnswer.TenantChoice>) : SignInState
    data class SignedIn(val me: Me) : SignInState
}

/**
 * A tablet set up for one organization (a break room, a training cart): people sign in
 * with a username and PIN, and only that organization's passkeys work.
 */
@Serializable
data class DeviceTenant(val id: String, val name: String, val number: String)

/** What this device remembers between launches (SharedPreferences on a phone). */
interface DevicePrefs {
    var deviceTenant: DeviceTenant?

    /** The organization of the last sign-in, prefilled for password sign-in. */
    var lastTenant: String
}

class MemoryDevicePrefs(
    override var deviceTenant: DeviceTenant? = null,
    override var lastTenant: String = "",
) : DevicePrefs

/**
 * Every sign-in path as one small state machine, the Android twin of the iPhone app's
 * AppModel sign-in part. Kept out of the Android code on purpose: it runs in plain JVM
 * tests against a fake server, which is where sign-in bugs are cheapest to catch.
 *
 * [busy] is true while a request runs (screens disable their buttons); [error] is the
 * server's message, written for the learner, or null.
 */
class SignInFlow(val auth: Auth, private val prefs: DevicePrefs) {
    private val _state = MutableStateFlow<SignInState>(SignInState.SignedOut)
    val state: StateFlow<SignInState> = _state.asStateFlow()

    private val _busy = MutableStateFlow(false)
    val busy: StateFlow<Boolean> = _busy.asStateFlow()

    private val _error = MutableStateFlow<String?>(null)
    val error: StateFlow<String?> = _error.asStateFlow()

    private val _deviceTenant = MutableStateFlow(prefs.deviceTenant)
    val deviceTenant: StateFlow<DeviceTenant?> = _deviceTenant.asStateFlow()

    val lastTenant: String get() = prefs.lastTenant

    fun clearError() = _error.update { null }

    /** "Start over": from a code, MFA or organization step back to the first screen. */
    fun startOver() {
        _error.value = null
        _state.value = SignInState.SignedOut
    }

    /** On launch: tokens saved from last time still work, so go straight in. */
    suspend fun restore() {
        if (!auth.isSignedIn()) return
        try {
            signedIn()
        } catch (e: ApiException) {
            // Offline at launch keeps the tokens (phase 2 shows saved lessons); a 401
            // means they're gone. Either way the first screen is sign-in for now.
        }
    }

    suspend fun signIn(email: String, password: String, tenant: String) = run {
        when (val step = auth.signIn(email.trim(), password, tenant.trim().lowercase().ifEmpty { null })) {
            is SignInStep.NeedsMfa -> _state.value = SignInState.NeedsMfa(step.challenge)
            else -> signedIn()
        }
    }

    suspend fun verifyMfa(challenge: String, code: String) = run {
        auth.verifyMfa(challenge, code.trim())
        signedIn()
    }

    suspend fun sendCode(email: String) = run {
        auth.startEmailCode(email.trim())
        _state.value = SignInState.CodeSent(email.trim())
    }

    suspend fun verifyCode(email: String, code: String) = run {
        when (val step = auth.verifyEmailCode(email, code)) {
            is SignInStep.ChooseTenant -> _state.value = SignInState.ChoosingTenant(step.ticket, step.tenants)
            else -> signedIn()
        }
    }

    suspend fun chooseTenant(ticket: String, tenant: String) = run {
        auth.chooseTenant(ticket, tenant)
        signedIn()
    }

    /** True once asked: the answer is the same whether or not the email has an account. */
    suspend fun requestPasswordReset(email: String, tenant: String): Boolean {
        var sent = false
        run {
            auth.requestPasswordReset(email.trim(), tenant.trim().lowercase())
            sent = true
        }
        return sent
    }

    /** Shared tablet: find the organization by its 6-digit Tenant ID and remember it. */
    suspend fun setUpDevice(number: String) = run {
        val found = auth.api.lookupTenant(number)
        setDeviceTenant(DeviceTenant(found.id, found.name, number.filter(Char::isDigit)))
    }

    /** "Use a work email instead": this tablet stops being a shared one. */
    fun forgetDevice() = setDeviceTenant(null)

    /**
     * A tablet enrolled with Android Enterprise and `forgeTenantNumber` set: it becomes
     * that organization's shared tablet without anyone typing the Tenant ID.
     */
    suspend fun applyManagedTenant(number: String?) {
        val digits = number?.filter(Char::isDigit).orEmpty()
        if (digits.length != 6 || digits == _deviceTenant.value?.number) return
        setUpDevice(digits)
    }

    /** Shared tablet: username and PIN in the tablet's organization. */
    suspend fun signInWithPin(username: String, pin: String) {
        val tenant = _deviceTenant.value ?: return
        run {
            auth.signInWithPin(username.trim(), pin, tenant.id)
            signedIn()
        }
    }

    /**
     * Passkey sign-in. [prompt] shows Android's passkey sheet (it needs the Activity, so
     * the screen passes it in) and returns Credential Manager's JSON, or null when the
     * learner closed the sheet, which is not an error worth showing.
     */
    suspend fun signInWithPasskey(prompt: suspend (PasskeyRequest) -> String?) = run {
        val tenant = _deviceTenant.value?.id
        val request = auth.passkeyRequest(tenant)
        val response = prompt(request) ?: return@run
        auth.finishPasskey(request, response, tenant)
        signedIn()
    }

    /**
     * The learner changed their picture: swap it into the signed-in [Me] so Home and
     * Account show it at once, without asking the server for the whole profile again.
     */
    fun updateAvatar(avatar: String, avatarUrl: String?) {
        _state.update { state ->
            if (state !is SignInState.SignedIn) return@update state
            val me = state.me
            SignInState.SignedIn(me.copy(member = me.member.copy(avatar = avatar), avatarUrl = avatarUrl))
        }
    }

    suspend fun signOut() {
        auth.signOut()
        _error.value = null
        _state.value = SignInState.SignedOut
    }

    private fun setDeviceTenant(tenant: DeviceTenant?) {
        prefs.deviceTenant = tenant
        _deviceTenant.value = tenant
    }

    private suspend fun signedIn() {
        val me = auth.me()
        me.tenant?.id?.let { prefs.lastTenant = it }
        _state.value = SignInState.SignedIn(me)
    }

    private suspend fun run(work: suspend () -> Unit) {
        _busy.value = true
        _error.value = null
        try {
            work()
        } catch (e: CancellationException) {
            throw e
        } catch (e: ApiException) {
            _error.value = e.message
        } catch (e: PasskeyException) {
            _error.value = e.message
        } finally {
            _busy.value = false
        }
    }
}

/** A passkey problem worth telling the learner about (raised by the app's prompt). */
class PasskeyException(override val message: String) : Exception(message)
