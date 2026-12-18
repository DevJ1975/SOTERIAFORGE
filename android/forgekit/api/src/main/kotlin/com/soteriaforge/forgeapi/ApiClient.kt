package com.soteriaforge.forgeapi

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import kotlinx.serialization.KSerializer
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.serializer
import okhttp3.HttpUrl
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody
import okhttp3.RequestBody.Companion.toRequestBody
import java.io.IOException

// The Forge API client the Android app uses for everything. Every request carries the
// bearer token and the organization (`X-Forge-Tenant`); a 401 refreshes the tokens once
// and retries. Like the iPhone/iPad app, Android signs in with `client: "mobile"`, so the
// refresh token comes back in the answer body and lives in the Keystore-backed store
// (forgekit:auth and the app), never in a cookie.
//
// Mirrors apple/ForgeKit/Sources/ForgeAPI/APIClient.swift. When you change how one of
// them treats an answer (above all the refresh rules), change the other too.

/** The JSON settings every request and answer uses. Unknown fields are ignored so a
 * newer server never breaks an older app; `explicitNulls = false` leaves unset optional
 * fields out of request bodies, as the Swift encoder does. */
val forgeJson: Json = Json {
    ignoreUnknownKeys = true
    explicitNulls = false
    encodeDefaults = true
}

/** The tokens a sign-in or refresh returns. */
@Serializable
data class Tokens(
    val access: String,
    val refresh: String? = null,
    val expiresIn: Int? = null,
    /** The known-device token: sent back with later sign-ins on this device. */
    val device: String? = null,
)

/** Where the client keeps tokens between requests. The app provides an encrypted one. */
interface TokenStore {
    suspend fun load(): Tokens?
    suspend fun save(tokens: Tokens?)
}

/** An error from the API. [message] is the server's `detail` text, safe to show. */
class ApiException(val status: Int, override val message: String) : Exception(message) {
    companion object {
        fun signedOut() = ApiException(401, "Please sign in again.")
        fun offline() = ApiException(0, "You're offline. Check your connection and try again.")
    }

    val isSignedOut: Boolean get() = status == 401
    val isOffline: Boolean get() = status == 0
}

/** One request to the API. [path] is relative to `/api/` and may carry a query. */
data class Endpoint(
    val method: String,
    val path: String,
    val body: String? = null,
    /** Sign-in endpoints send no bearer token and never refresh on a 401. */
    val authenticated: Boolean = true,
    /** Extra headers. Passkey sign-in sends `Origin` itself (a browser would set it). */
    val headers: Map<String, String> = emptyMap(),
) {
    companion object {
        fun get(path: String, authenticated: Boolean = true) = Endpoint("GET", path, authenticated = authenticated)

        inline fun <reified B> post(path: String, body: B, authenticated: Boolean = true) =
            Endpoint("POST", path, forgeJson.encodeToString(serializer<B>(), body), authenticated)

        inline fun <reified B> patch(path: String, body: B) =
            Endpoint("PATCH", path, forgeJson.encodeToString(serializer<B>(), body))

        fun delete(path: String) = Endpoint("DELETE", path)
    }
}

/**
 * @param baseUrl the API origin, e.g. `https://api.soteriaforge.online`.
 * @param tenant the organization's id, once known (sign-in answers and `me` set it).
 */
class ApiClient(
    val baseUrl: String,
    tenant: String? = null,
    private val store: TokenStore,
    private val http: OkHttpClient = OkHttpClient(),
) {
    private val base: HttpUrl = baseUrl.trimEnd('/').toHttpUrl()

    @Volatile
    var tenant: String? = tenant
        private set

    fun setTenant(tenant: String?) {
        this.tenant = tenant
    }

    // Only one refresh at a time: if three requests all get a 401 together, the first
    // refreshes and the other two wait, then reuse the new tokens. Refreshing three times
    // would make the server see a reused refresh token and end the session.
    private val refreshLock = Mutex()

    /** Send a request and decode the JSON answer. */
    suspend inline fun <reified T> send(endpoint: Endpoint): T = send(endpoint, serializer())

    suspend fun <T> send(endpoint: Endpoint, deserializer: KSerializer<T>): T =
        forgeJson.decodeFromString(deserializer, sendRaw(endpoint))

    /** Send a request whose answer we don't need (204, 202). */
    suspend fun sendIgnoringBody(endpoint: Endpoint) {
        sendRaw(endpoint)
    }

    /**
     * Sends one file as a form upload (`multipart/form-data`, field [field]), the way a
     * browser's file input does. Used for the profile photo; the answer is decoded like
     * [send]. A 401 refreshes once and tries again, same as every other call.
     */
    suspend inline fun <reified T> upload(path: String, field: String, fileName: String, mediaType: String, bytes: ByteArray): T =
        forgeJson.decodeFromString(serializer<T>(), uploadRaw(path, field, fileName, mediaType, bytes))

    suspend fun uploadRaw(path: String, field: String, fileName: String, mediaType: String, bytes: ByteArray): String {
        val tokens = store.load()
        if (tokens == null || tokens.access.isEmpty()) throw ApiException.signedOut()
        // Built fresh for each try: an OkHttp body can only be written once.
        fun form() = MultipartBody.Builder()
            .setType(MultipartBody.FORM)
            .addFormDataPart(field, fileName, bytes.toRequestBody(mediaType.toMediaType()))
            .build()
        val endpoint = Endpoint("POST", path)
        val first = perform(endpoint, tokens.access, form())
        if (first.status == 401) {
            val fresh = refreshTokens(usedAccess = tokens.access)
            return check(perform(endpoint, fresh.access, form()))
        }
        return check(first)
    }

    /** An absolute URL for a path the API returned (e.g. `/api/engage/events?ticket=...`). */
    fun absoluteUrl(path: String): String = base.resolve(path)?.toString() ?: (baseUrl + path)

    /** The raw answer body; `"null"` for an empty answer, so decoding `Unit?` works. */
    suspend fun sendRaw(endpoint: Endpoint): String {
        val tokens = if (endpoint.authenticated) store.load() else null
        // An empty access token is what a sign-out leaves behind (the device token stays).
        if (endpoint.authenticated && tokens?.access.isNullOrEmpty()) throw ApiException.signedOut()

        val first = perform(endpoint, tokens?.access)
        if (first.status == 401 && endpoint.authenticated) {
            val fresh = refreshTokens(usedAccess = tokens?.access)
            return check(perform(endpoint, fresh.access))
        }
        return check(first)
    }

    /**
     * Streams a file (`GET assets/<id>/file`) into [target] without holding it in memory:
     * course videos can be hundreds of MB. Written to a temp file first and renamed, so an
     * interrupted download never leaves half a video that looks saved.
     */
    suspend fun download(path: String, target: java.io.File) {
        val tokens = store.load()
        if (tokens == null || tokens.access.isEmpty()) throw ApiException.signedOut()
        var status = fetchInto(path, tokens.access, target)
        if (status == 401) status = fetchInto(path, refreshTokens(usedAccess = tokens.access).access, target)
        if (status !in 200..299) throw ApiException(status, "The file didn't download ($status).")
    }

    private suspend fun fetchInto(path: String, access: String?, target: java.io.File): Int = withContext(Dispatchers.IO) {
        val builder = Request.Builder().url(urlFor(path)).get()
        tenant?.takeIf { it.isNotEmpty() }?.let { builder.header("X-Forge-Tenant", it) }
        access?.let { builder.header("Authorization", "Bearer $it") }
        try {
            http.newCall(builder.build()).execute().use { response ->
                if (response.isSuccessful) {
                    target.parentFile?.mkdirs()
                    val temp = java.io.File(target.parentFile, target.name + ".part")
                    temp.outputStream().use { out -> response.body.byteStream().copyTo(out) }
                    if (!temp.renameTo(target)) {
                        target.delete()
                        temp.renameTo(target)
                    }
                }
                response.code
            }
        } catch (e: IOException) {
            throw ApiException.offline()
        }
    }

    private class Answer(val status: Int, val body: String)

    // [bodyOverride] carries a body that isn't JSON (the photo upload's form).
    private suspend fun perform(endpoint: Endpoint, access: String?, bodyOverride: RequestBody? = null): Answer = withContext(Dispatchers.IO) {
        val builder = Request.Builder()
            .url(urlFor(endpoint.path))
            .header("Accept", "application/json")
        tenant?.takeIf { it.isNotEmpty() }?.let { builder.header("X-Forge-Tenant", it) }
        access?.let { builder.header("Authorization", "Bearer $it") }
        endpoint.headers.forEach { (name, value) -> builder.header(name, value) }
        val body = bodyOverride
            ?: endpoint.body?.toRequestBody(JSON)
            ?: if (endpoint.method in METHODS_WITH_BODY) ByteArray(0).toRequestBody(JSON) else null
        builder.method(endpoint.method, body)
        try {
            http.newCall(builder.build()).execute().use { response ->
                Answer(response.code, response.body.string())
            }
        } catch (e: IOException) {
            throw ApiException.offline()
        }
    }

    /** `/api/<path>`, keeping any query the path carries. */
    internal fun urlFor(path: String): HttpUrl {
        val trimmed = path.removePrefix("/")
        val question = trimmed.indexOf('?')
        val pathPart = if (question >= 0) trimmed.substring(0, question) else trimmed
        val query = if (question >= 0) trimmed.substring(question + 1) else null
        val builder = base.newBuilder().addPathSegment("api")
        pathPart.split('/').filter { it.isNotEmpty() }.forEach { builder.addPathSegment(it) }
        // Django routes end in a slash only where the URL conf says so; keep what was given.
        if (pathPart.endsWith("/")) builder.addPathSegment("")
        query?.let { builder.encodedQuery(it) }
        return builder.build()
    }

    private fun check(answer: Answer): String {
        if (answer.status !in 200..299) {
            val detail = runCatching {
                forgeJson.parseToJsonElement(answer.body).let { it as? JsonObject }?.get("detail")?.jsonPrimitive?.content
            }.getOrNull()
            throw ApiException(answer.status, detail ?: "Something went wrong (${answer.status}).")
        }
        return answer.body.ifEmpty { "null" }
    }

    private suspend fun refreshTokens(usedAccess: String?): Tokens {
        refreshLock.withLock { return refreshLocked(usedAccess) }
    }

    private suspend fun refreshLocked(usedAccess: String?): Tokens {
        val current = store.load()
        // Someone else refreshed while we waited for the lock: use their tokens.
        if (current != null && current.access.isNotEmpty() && current.access != usedAccess) {
            return current
        }
        val refresh = current?.refresh ?: throw ApiException.signedOut()
        val answer = perform(
            Endpoint.post("auth/refresh", RefreshBody(refresh), authenticated = false),
            access = null,
        )
        // Only a 401 means the refresh token itself is dead (revoked, expired, or the
        // member was deactivated); then the session really is over. Anything else (a 5xx
        // while the server restarts, a 429, a 409 "refreshed elsewhere") is temporary, and
        // wiping the tokens for it would sign the learner out and strand whatever still
        // waits in their offline queue. So keep the tokens and let the caller retry later.
        if (answer.status == 401) {
            // Keep the known-device token so the next sign-in here isn't a "new device".
            store.save(current.device?.let { Tokens(access = "", device = it) })
            throw ApiException.signedOut()
        }
        if (answer.status !in 200..299) {
            throw ApiException(answer.status, "Couldn't reach Forge just now. Please try again.")
        }
        val fresh = forgeJson.decodeFromString(Tokens.serializer(), answer.body)
        val kept = fresh.copy(
            refresh = fresh.refresh ?: refresh,
            device = fresh.device ?: current.device,
        )
        store.save(kept)
        return kept
    }

    @Serializable
    private data class RefreshBody(val refresh: String, val client: String = "mobile")

    private companion object {
        val JSON = "application/json".toMediaType()
        val METHODS_WITH_BODY = setOf("POST", "PUT", "PATCH")
    }
}
