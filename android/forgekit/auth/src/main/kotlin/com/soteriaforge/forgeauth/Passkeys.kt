package com.soteriaforge.forgeauth

import com.soteriaforge.forgeapi.ApiException
import com.soteriaforge.forgeapi.Endpoint
import com.soteriaforge.forgeapi.Tokens
import com.soteriaforge.forgeapi.forgeJson
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.put

// Passkey sign-in ("Sign in with fingerprint or face") for the Android app.
//
// The website already supports passkeys (backend/apps/accounts/passkeys.py). A passkey
// belongs to the root domain (soteriaforge.online), so one made on the website works here
// when:
//
//   1. the storefront serves /.well-known/assetlinks.json naming this app's signing
//      certificate (FORGE_ANDROID_CERT_SHA256), so Android lets the app use it, and
//   2. the API lists the same certificate, because Android signs the answer for
//      "android:apk-key-hash:<cert>" rather than a web origin.
//
// Android's Credential Manager speaks WebAuthn JSON directly: it takes the server's
// `publicKey` options as-is and returns the PublicKeyCredential JSON the server wants.
// So unlike iOS there is no byte juggling here. The prompt itself needs an Activity, so
// it runs in the app (PasskeyPrompt); this file only talks to the server.

/** Step 1's answer: the id to send back, and the options for Credential Manager. */
data class PasskeyRequest(val challengeId: String, val requestJson: String)

/** The domain passkeys belong to: the API host without its first label. */
fun Auth.passkeyDomain(): String? {
    val host = api.baseUrl.removePrefix("https://").removePrefix("http://").substringBefore('/').substringBefore(':')
    val parts = host.split('.')
    return if (parts.size > 2) parts.drop(1).joinToString(".") else null
}

// The request comes from the app, not a browser, so it says where it is from itself;
// the server's checks are on the signed answer, not on this header.
private fun Auth.passkeyHeaders(): Map<String, String> =
    passkeyDomain()?.let { mapOf("Origin" to "https://$it") } ?: emptyMap()

@Serializable
private data class OptionsBody(val tenant: String? = null)

@Serializable
private data class OptionsAnswer(val challengeId: String, val publicKey: JsonObject)

/** Step 1. [tenant] is a shared tablet's organization; null on a personal phone. */
suspend fun Auth.passkeyRequest(tenant: String?): PasskeyRequest {
    val endpoint = Endpoint.post("auth/passkeys/sign-in/options", OptionsBody(tenant), authenticated = false)
        .copy(headers = passkeyHeaders())
    val answer: OptionsAnswer = api.send(endpoint)
    return PasskeyRequest(answer.challengeId, answer.publicKey.toString())
}

/** Step 2: what Credential Manager returned (`authenticationResponseJson`). */
suspend fun Auth.finishPasskey(request: PasskeyRequest, responseJson: String, tenant: String?) {
    val credential: JsonElement = try {
        forgeJson.parseToJsonElement(responseJson).jsonObject
    } catch (e: IllegalArgumentException) {
        throw ApiException(0, "That passkey didn't work. Try again, or sign in another way.")
    }
    val device = store.load()?.device
    val body = buildJsonObject {
        put("challengeId", request.challengeId)
        put("credential", credential)
        put("client", "mobile")
        tenant?.let { put("tenant", it) }
        device?.let { put("device", it) }
    }
    val endpoint = Endpoint("POST", "auth/passkeys/sign-in", body.toString(), authenticated = false, headers = passkeyHeaders())
    val tokens: Tokens = api.send(endpoint)
    if (tokens.access.isEmpty()) throw ApiException(500, "The server didn't return a session.")
    store.save(tokens.copy(device = tokens.device ?: device))
}
