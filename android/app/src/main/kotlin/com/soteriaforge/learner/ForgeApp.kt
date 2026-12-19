package com.soteriaforge.learner

import android.app.Application
import com.soteriaforge.forgeapi.ApiClient
import com.soteriaforge.forgeauth.Auth
import com.soteriaforge.forgeauth.EncryptedTokenStore
import com.soteriaforge.forgeauth.SignInFlow
import com.soteriaforge.forgelearn.AssetStore
import com.soteriaforge.forgelearn.LearnApi
import com.soteriaforge.forgelearn.OfflineLibrary
import com.soteriaforge.forgelive.LiveApi
import com.soteriaforge.learner.data.AndroidDevicePrefs
import com.soteriaforge.learner.data.FileBlobStorage
import com.soteriaforge.learner.data.KeystoreSecretBox
import com.soteriaforge.learner.data.ManagedConfig

/**
 * Holds the few things every screen shares: the API client, sign-in and the learner API.
 *
 * Kept as plain properties rather than a DI framework: the app is small, and a developer
 * new to Android can follow `(application as ForgeApp).signIn` without learning Hilt first.
 */
class ForgeApp : Application() {
    val managed by lazy { ManagedConfig(this) }

    val tokens by lazy {
        EncryptedTokenStore(KeystoreSecretBox(), FileBlobStorage(filesDir.resolve("forge-auth/tokens.bin")))
    }

    // A device manager can point the app at a private deployment; otherwise the build's.
    val api by lazy { ApiClient(baseUrl = managed.apiUrl ?: BuildConfig.FORGE_API, store = tokens) }

    val signIn by lazy { SignInFlow(Auth(api, tokens), AndroidDevicePrefs(this)) }

    val learn by lazy { LearnApi(api) }

    /** Live classes: joining, the event stream, answers and the class video's credentials. */
    val live by lazy { LiveApi(api) }

    // Saved lessons and their files live in noBackupFilesDir: course content can be
    // downloaded again, and progress waiting in an outbox must never be restored onto a
    // different phone where it would be sent twice or under the wrong person.
    private val offlineRoot get() = noBackupFilesDir.resolve("forge-offline")

    /** Saved lessons and the outbox for one person in one organization. */
    fun library(tenant: String, member: String?) = OfflineLibrary(offlineRoot, tenant, member)

    /** Pictures, narration and videos for one organization's lessons. */
    fun assets(tenant: String) = AssetStore(offlineRoot, tenant, learn)
}
