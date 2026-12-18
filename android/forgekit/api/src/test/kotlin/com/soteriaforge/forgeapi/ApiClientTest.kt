package com.soteriaforge.forgeapi

import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.Serializable
import mockwebserver3.Dispatcher
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import mockwebserver3.RecordedRequest
import org.junit.jupiter.api.AfterEach
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.BeforeEach
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.assertThrows
import java.util.concurrent.atomic.AtomicInteger

// The client's rules, checked against a fake Forge server: headers on every request,
// one refresh for any number of 401s, and the refresh failures that must (401) and must
// not (5xx) end the session. These are the rules that keep offline answers safe.

class MemoryStore(var tokens: Tokens? = null) : TokenStore {
    override suspend fun load() = tokens
    override suspend fun save(tokens: Tokens?) {
        this.tokens = tokens
    }
}

private fun json(code: Int, body: String) =
    MockResponse.Builder().code(code).addHeader("Content-Type", "application/json").body(body).build()

class ApiClientTest {
    private lateinit var server: MockWebServer

    @BeforeEach
    fun start() {
        server = MockWebServer()
        server.start()
    }

    @AfterEach
    fun stop() {
        server.close()
    }

    private fun client(store: TokenStore, tenant: String? = "acme") =
        ApiClient(server.url("/").toString(), tenant = tenant, store = store)

    @Serializable
    data class Hello(val hello: String)

    @Test
    fun `sends the bearer token, tenant and JSON headers`() = runBlocking {
        server.enqueue(json(200, """{"hello":"world","extra":1}"""))
        val answer: Hello = client(MemoryStore(Tokens("a1", "r1"))).send(Endpoint.get("me"))
        assertEquals("world", answer.hello) // unknown fields are ignored
        val request = server.takeRequest()
        assertEquals("/api/me", request.url.encodedPath)
        assertEquals("Bearer a1", request.headers["Authorization"])
        assertEquals("acme", request.headers["X-Forge-Tenant"])
        assertEquals("application/json", request.headers["Accept"])
    }

    @Test
    fun `keeps a query and a trailing slash in the path`() {
        val api = client(MemoryStore())
        assertEquals("/api/tenant/lookup", api.urlFor("tenant/lookup?number=123456").encodedPath)
        assertEquals("number=123456", api.urlFor("tenant/lookup?number=123456").encodedQuery)
        assertEquals("/api/sync/batch/", api.urlFor("/sync/batch/").encodedPath)
    }

    @Test
    fun `sign-in endpoints send no token`() = runBlocking {
        server.enqueue(json(200, """{"access":"a","refresh":"r"}"""))
        client(MemoryStore(Tokens("old", "r"))).send<LoginAnswer>(
            Endpoint.post("auth/login", mapOf("email" to "x@y.z"), authenticated = false),
        )
        assertNull(server.takeRequest().headers["Authorization"])
    }

    @Test
    fun `no access token means signed out without calling the server`() = runBlocking {
        val error = assertThrows<ApiException> {
            runBlocking { client(MemoryStore(Tokens("", device = "d1"))).sendRaw(Endpoint.get("me")) }
        }
        assertTrue(error.isSignedOut)
        assertEquals(0, server.requestCount)
    }

    @Test
    fun `a 401 refreshes once and retries with the new token`() = runBlocking {
        server.enqueue(json(401, """{"detail":"expired"}"""))
        server.enqueue(json(200, """{"access":"a2","expiresIn":300}"""))
        server.enqueue(json(200, """{"hello":"again"}"""))
        val store = MemoryStore(Tokens("a1", "r1", device = "d1"))
        val answer: Hello = client(store).send(Endpoint.get("me"))
        assertEquals("again", answer.hello)
        server.takeRequest()
        val refresh = server.takeRequest()
        assertEquals("/api/auth/refresh", refresh.url.encodedPath)
        assertEquals("""{"refresh":"r1","client":"mobile"}""", refresh.body?.utf8())
        assertEquals("Bearer a2", server.takeRequest().headers["Authorization"])
        // The server sent no new refresh token or device: the old ones are kept.
        assertEquals(Tokens("a2", "r1", 300, "d1"), store.tokens)
    }

    @Test
    fun `many 401s at once share one refresh`() = runBlocking {
        val refreshes = AtomicInteger()
        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse = when {
                request.url.encodedPath == "/api/auth/refresh" -> {
                    refreshes.incrementAndGet()
                    Thread.sleep(100)
                    json(200, """{"access":"fresh","refresh":"r2"}""")
                }
                request.headers["Authorization"] == "Bearer fresh" -> json(200, """{"hello":"ok"}""")
                else -> json(401, "{}")
            }
        }
        val api = client(MemoryStore(Tokens("stale", "r1")))
        val answers = (1..5).map { async { api.send<Hello>(Endpoint.get("me")) } }.awaitAll()
        assertTrue(answers.all { it.hello == "ok" })
        assertEquals(1, refreshes.get())
    }

    @Test
    fun `a dead refresh token signs out but keeps the device token`() = runBlocking {
        server.enqueue(json(401, "{}"))
        server.enqueue(json(401, """{"detail":"Token is invalid"}"""))
        val store = MemoryStore(Tokens("a1", "r1", device = "d1"))
        val error = assertThrows<ApiException> { runBlocking { client(store).sendRaw(Endpoint.get("me")) } }
        assertTrue(error.isSignedOut)
        assertEquals(Tokens("", device = "d1"), store.tokens)
    }

    @Test
    fun `a server hiccup during refresh keeps the session`() = runBlocking {
        server.enqueue(json(401, "{}"))
        server.enqueue(json(503, "{}"))
        val tokens = Tokens("a1", "r1", device = "d1")
        val store = MemoryStore(tokens)
        val error = assertThrows<ApiException> { runBlocking { client(store).sendRaw(Endpoint.get("me")) } }
        assertEquals(503, error.status)
        assertEquals(tokens, store.tokens, "a 503 must not sign the learner out")
    }

    @Test
    fun `errors carry the server's detail, or a plain fallback`() = runBlocking {
        server.enqueue(json(403, """{"detail":"Your organization's access has ended."}"""))
        server.enqueue(json(500, "<html>oops</html>"))
        val api = client(MemoryStore(Tokens("a1", "r1")))
        val first = assertThrows<ApiException> { runBlocking { api.sendRaw(Endpoint.get("me")) } }
        assertEquals("Your organization's access has ended.", first.message)
        val second = assertThrows<ApiException> { runBlocking { api.sendRaw(Endpoint.get("me")) } }
        assertEquals("Something went wrong (500).", second.message)
    }

    @Test
    fun `no connection reads as offline`() = runBlocking {
        val api = ApiClient("http://127.0.0.1:9", store = MemoryStore(Tokens("a1", "r1")))
        val error = assertThrows<ApiException> { runBlocking { api.sendRaw(Endpoint.get("me")) } }
        assertTrue(error.isOffline)
    }

    @Test
    fun `looks up a Tenant ID by its digits only`() = runBlocking {
        server.enqueue(json(200, """{"id":"acme","name":"Acme","branding":{"logoUrl":"http://x/logo.png"}}"""))
        val org = client(MemoryStore(), tenant = null).lookupTenant("482 915")
        assertEquals("Acme", org.name)
        assertNull(org.logoUrl, "only https logos are shown")
        assertEquals("number=482915", server.takeRequest().url.encodedQuery)
    }
}
