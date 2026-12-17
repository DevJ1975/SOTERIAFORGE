package com.soteriaforge.learner

import android.app.Application
import com.soteriaforge.forgeapi.ApiClient
import com.soteriaforge.forgeauth.Auth
import com.soteriaforge.forgeauth.EncryptedTokenStore
import com.soteriaforge.learner.data.FileBlobStorage
import com.soteriaforge.learner.data.KeystoreSecretBox

/**
 * Holds the few things every screen shares: the API client and the sign-in helper.
 *
 * Kept as plain properties rather than a DI framework: the app is small, and a developer
 * new to Android can follow `(application as ForgeApp).auth` without learning Hilt first.
 */
class ForgeApp : Application() {
    val tokens by lazy {
        EncryptedTokenStore(KeystoreSecretBox(), FileBlobStorage(filesDir.resolve("forge-auth/tokens.bin")))
    }

    val api by lazy { ApiClient(baseUrl = BuildConfig.FORGE_API, store = tokens) }

    val auth by lazy { Auth(api, tokens) }
}
