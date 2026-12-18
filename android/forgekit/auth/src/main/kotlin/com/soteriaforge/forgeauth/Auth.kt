package com.soteriaforge.forgeauth

import com.soteriaforge.forgeapi.ApiClient
import com.soteriaforge.forgeapi.ApiException
import com.soteriaforge.forgeapi.EmailVerifyAnswer
import com.soteriaforge.forgeapi.Endpoint
import com.soteriaforge.forgeapi.LoginAnswer
import com.soteriaforge.forgeapi.Me
import com.soteriaforge.forgeapi.TokenStore
import com.soteriaforge.forgeapi.Tokens
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.serialization.Serializable

// Sign-in for the Android app. Learners sign in with a work email and a 6-digit code on
// their own phone, with email + password when they have one, or with username + PIN on
// a shared tablet. Every path asks for `client: "mobile"`, so tokens come back in the
// answer body and go to the app's encrypted store.
//
// Mirrors apple/ForgeKit/Sources/ForgeAuth/Auth.swift.

/** Tokens in memory only: tests, previews, and a shared tablet between sign-ins. */
class MemoryTokenStore(private var tokens: Tokens? = null) : TokenStore {
    private val lock = Mutex()
    override suspend fun load(): Tokens? = lock.withLock { tokens }
    override suspend fun save(tokens: Tokens?) = lock.withLock { this.tokens = tokens }
}

/** Where a sign-in got to. */
sealed interface SignInStep {
    data object SignedIn : SignInStep

    /** Staff with an authenticator app: call [Auth.verifyMfa] with this challenge. */
    data class NeedsMfa(val challenge: String) : SignInStep

    /** A work email found in several organizations: call [Auth.chooseTenant]. */
    data class ChooseTenant(val ticket: String, val tenants: List<EmailVerifyAnswer.TenantChoice>) : SignInStep
}

class Auth(val api: ApiClient, val store: TokenStore) {

    /** Email and password (staff, and learners who have a password). */
    suspend fun signIn(email: String, password: String, tenant: String?): SignInStep {
        val answer: LoginAnswer = api.send(
            Endpoint.post(
                "auth/login",
                PasswordBody(email.trim(), password, tenant, device = store.load()?.device),
                authenticated = false,
            ),
        )
        val challenge = answer.challenge
        if (answer.mfaRequired == true && challenge != null) return SignInStep.NeedsMfa(challenge)
        keep(answer.access, answer.refresh, answer.expiresIn, answer.device)
        return SignInStep.SignedIn
    }

    /** The authenticator (or recovery) code after [SignInStep.NeedsMfa]. */
    suspend fun verifyMfa(challenge: String, code: String) {
        val tokens: Tokens = api.send(Endpoint.post("auth/mfa/verify", MfaBody(challenge, code.trim()), authenticated = false))
        keep(tokens.access, tokens.refresh, tokens.expiresIn, tokens.device)
    }

    /**
     * Personal phone: email a 6-digit code. The server always answers the same way, so
     * the app never learns (or shows) whether an address has an account.
     */
    suspend fun startEmailCode(email: String) {
        api.sendIgnoringBody(Endpoint.post("auth/email/start", EmailBody(email.trim()), authenticated = false))
    }

    suspend fun verifyEmailCode(email: String, code: String): SignInStep {
        val answer: EmailVerifyAnswer = api.send(
            Endpoint.post("auth/email/verify", EmailCodeBody(email.trim(), code.filter(Char::isDigit)), authenticated = false),
        )
        val ticket = answer.ticket
        if (answer.chooseTenant == true && ticket != null) {
            return SignInStep.ChooseTenant(ticket, answer.tenants.orEmpty())
        }
        keep(answer.access, answer.refresh, answer.expiresIn, answer.device)
        return SignInStep.SignedIn
    }

    suspend fun chooseTenant(ticket: String, tenant: String) {
        val tokens: Tokens = api.send(Endpoint.post("auth/email/choose", ChooseBody(ticket, tenant), authenticated = false))
        api.setTenant(tenant)
        keep(tokens.access, tokens.refresh, tokens.expiresIn, tokens.device)
    }

    /** Shared tablet: username and PIN in the tablet's organization. */
    suspend fun signInWithPin(username: String, pin: String, tenant: String) {
        val tokens: Tokens = api.send(
            Endpoint.post(
                "auth/pin",
                PinBody(username.trim(), pin, tenant, device = store.load()?.device),
                authenticated = false,
            ),
        )
        api.setTenant(tenant)
        keep(tokens.access, tokens.refresh, tokens.expiresIn, tokens.device)
    }

    /**
     * "Forgot password": email a reset link. Always succeeds, like the website, so the
     * answer never reveals whether the address has an account. The link opens the
     * organization's Forge website, where the new password is set.
     */
    suspend fun requestPasswordReset(email: String, tenant: String) {
        api.sendIgnoringBody(Endpoint.post("auth/password-reset", ResetBody(email.trim(), tenant), authenticated = false))
    }

    /** Who is signed in, and in which organization (also points the client at it). */
    suspend fun me(): Me {
        val me: Me = api.send(Endpoint.get("me"))
        me.tenant?.id?.let(api::setTenant)
        return me
    }

    /**
     * Sign out here and revoke the refresh token on the server (best effort: a phone in a
     * basement must still be able to sign out). The known-device token stays, so the next
     * sign-in on this device isn't treated as a brand-new device.
     */
    suspend fun signOut() {
        store.load()?.refresh?.let { refresh ->
            try {
                api.sendIgnoringBody(Endpoint.post("auth/logout", LogoutBody(refresh)))
            } catch (e: ApiException) {
                // Offline or already revoked: signing out on this device still goes ahead.
            }
        }
        val device = store.load()?.device
        store.save(device?.let { Tokens(access = "", device = it) })
    }

    /** Signed in right now (has an access token)? */
    suspend fun isSignedIn(): Boolean = !store.load()?.access.isNullOrEmpty()

    private suspend fun keep(access: String?, refresh: String?, expiresIn: Int?, device: String?) {
        if (access.isNullOrEmpty()) throw ApiException(500, "The server didn't return a session.")
        val keptDevice = device ?: store.load()?.device
        store.save(Tokens(access, refresh, expiresIn, keptDevice))
    }

    // Request bodies. `client = "mobile"` asks the server for tokens in the body.
    @Serializable
    private data class PasswordBody(
        val email: String,
        val password: String,
        val tenant: String?,
        val client: String = "mobile",
        val device: String?,
    )

    @Serializable
    private data class MfaBody(val challenge: String, val code: String, val client: String = "mobile")

    @Serializable
    private data class EmailBody(val email: String)

    @Serializable
    private data class EmailCodeBody(val email: String, val code: String, val client: String = "mobile")

    @Serializable
    private data class ChooseBody(val ticket: String, val tenant: String, val client: String = "mobile")

    @Serializable
    private data class PinBody(
        val username: String,
        val pin: String,
        val tenant: String,
        val client: String = "mobile",
        val device: String?,
    )

    @Serializable
    private data class ResetBody(val email: String, val tenant: String)

    @Serializable
    private data class LogoutBody(val refresh: String, val client: String = "mobile")
}
