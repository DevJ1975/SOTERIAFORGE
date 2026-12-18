package com.soteriaforge.learner.data

import android.content.Context
import androidx.credentials.CredentialManager
import androidx.credentials.GetCredentialRequest
import androidx.credentials.GetPublicKeyCredentialOption
import androidx.credentials.PublicKeyCredential
import androidx.credentials.exceptions.GetCredentialCancellationException
import androidx.credentials.exceptions.GetCredentialException
import androidx.credentials.exceptions.NoCredentialException
import com.soteriaforge.forgeauth.PasskeyException
import com.soteriaforge.forgeauth.PasskeyRequest

/**
 * Shows Android's passkey sheet (fingerprint, face or screen lock) for a Forge sign-in
 * and returns the signed answer as WebAuthn JSON, or null if the learner closed it.
 *
 * [context] must be an Activity: Credential Manager draws its sheet over it.
 * The passkeys come from Google Password Manager (or Samsung Pass, 1Password...), so one
 * made on the Forge website on this account works here once assetlinks.json is live.
 * [noPasskey] is the (translated) message for "this phone has no Forge passkey".
 */
suspend fun promptForPasskey(context: Context, request: PasskeyRequest, noPasskey: String): String? {
    val manager = CredentialManager.create(context)
    val option = GetPublicKeyCredentialOption(requestJson = request.requestJson)
    return try {
        val result = manager.getCredential(context, GetCredentialRequest(listOf(option)))
        (result.credential as? PublicKeyCredential)?.authenticationResponseJson
            ?: throw PasskeyException(noPasskey)
    } catch (e: GetCredentialCancellationException) {
        null
    } catch (e: NoCredentialException) {
        throw PasskeyException(noPasskey)
    } catch (e: GetCredentialException) {
        throw PasskeyException(e.errorMessage?.toString() ?: noPasskey)
    }
}

