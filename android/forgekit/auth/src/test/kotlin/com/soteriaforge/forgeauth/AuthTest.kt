package com.soteriaforge.forgeauth

import com.soteriaforge.forgeapi.ApiClient
import com.soteriaforge.forgeapi.ApiException
import com.soteriaforge.forgeapi.Tokens
import com.soteriaforge.forgeapi.forgeJson
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import org.junit.jupiter.api.AfterEach
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.BeforeEach
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.assertThrows

// Each sign-in path against a fake server: what it sends, what it keeps.

private fun json(code: Int, body: String) =
    MockResponse.Builder().code(code).addHeader("Content-Type", "application/json").body(body).build()

class AuthTest {
    private lateinit var server: MockWebServer
    private lateinit var store: MemoryTokenStore
    private lateinit var api: ApiClient
    private lateinit var auth: Auth

    @BeforeEach
    fun start() {
        server = MockWebServer()
        server.start()
        store = MemoryTokenStore()
        api = ApiClient(server.url("/").toString(), store = store)
        auth = Auth(api, store)
    }

    @AfterEach
    fun stop() = server.close()

    private fun sentBody(): JsonObject = forgeJson.parseToJsonElement(server.takeRequest().body!!.utf8()).jsonObject

    @Test
    fun `password sign-in keeps the tokens and asks for mobile tokens`() = runBlocking {
        server.enqueue(json(200, """{"access":"a","refresh":"r","device":"d1"}"""))
        assertEquals(SignInStep.SignedIn, auth.signIn(" jo@acme.com ", "pw-12345", tenant = "acme"))
        val body = sentBody()
        assertEquals("jo@acme.com", body["email"]?.jsonPrimitive?.content)
        assertEquals("mobile", body["client"]?.jsonPrimitive?.content)
        assertFalse(body.containsKey("device"), "no device token yet, so none is sent")
        assertEquals(Tokens("a", "r", null, "d1"), store.load())
        assertTrue(auth.isSignedIn())
    }

    @Test
    fun `an authenticator challenge comes back as a step`() = runBlocking {
        server.enqueue(json(200, """{"mfaRequired":true,"challenge":"c1"}"""))
        assertEquals(SignInStep.NeedsMfa("c1"), auth.signIn("boss@acme.com", "pw-12345", null))
        assertNull(store.load())
        server.takeRequest()
        server.enqueue(json(200, """{"access":"a","refresh":"r"}"""))
        auth.verifyMfa("c1", " 123456 ")
        assertEquals("123456", sentBody()["code"]?.jsonPrimitive?.content)
        assertTrue(auth.isSignedIn())
    }

    @Test
    fun `an email in two organizations asks which one`() = runBlocking {
        server.enqueue(
            json(200, """{"chooseTenant":true,"ticket":"t1","tenants":[{"id":"a","name":"A"},{"id":"b","name":"B"}]}"""),
        )
        val step = auth.verifyEmailCode("jo@x.com", "12 34 56")
        assertEquals(2, (step as SignInStep.ChooseTenant).tenants.size)
        assertEquals("123456", sentBody()["code"]?.jsonPrimitive?.content)
        server.enqueue(json(200, """{"access":"a","refresh":"r"}"""))
        auth.chooseTenant("t1", "b")
        assertEquals("b", api.tenant)
    }

    @Test
    fun `shared tablet PIN sign-in sends the device token back`() = runBlocking {
        store.save(Tokens("", device = "d9"))
        server.enqueue(json(200, """{"access":"a","refresh":"r"}"""))
        auth.signInWithPin(username = "jlee", pin = "4821", tenant = "acme")
        val body = sentBody()
        assertEquals("d9", body["device"]?.jsonPrimitive?.content)
        assertEquals("d9", store.load()?.device, "the device token is kept when the answer has none")
        assertEquals("acme", api.tenant)
    }

    @Test
    fun `sign-out revokes the refresh token and keeps the device`() = runBlocking {
        store.save(Tokens("a", "r", device = "d1"))
        server.enqueue(json(204, ""))
        auth.signOut()
        val request = server.takeRequest()
        assertEquals("/api/auth/logout", request.url.encodedPath)
        assertEquals(Tokens("", device = "d1"), store.load())
        assertFalse(auth.isSignedIn())
    }

    @Test
    fun `sign-out works offline`() = runBlocking {
        store.save(Tokens("a", "r", device = "d1"))
        server.close() // nothing listening any more
        auth.signOut()
        assertEquals(Tokens("", device = "d1"), store.load())
    }

    @Test
    fun `an answer with no session is an error, not a silent sign-in`() = runBlocking {
        server.enqueue(json(200, """{}"""))
        assertThrows<ApiException> { runBlocking { auth.signIn("jo@acme.com", "pw-12345", null) } }
        assertNull(store.load())
    }

    @Test
    fun `me points the client at the member's organization`() = runBlocking {
        store.save(Tokens("a", "r"))
        server.enqueue(json(200, """{"member":{"uid":"u1","role":"learner"},"tenant":{"id":"acme","name":"Acme"},"canAuthor":false}"""))
        assertEquals("u1", auth.me().member.uid)
        assertEquals("acme", api.tenant)
    }
}
