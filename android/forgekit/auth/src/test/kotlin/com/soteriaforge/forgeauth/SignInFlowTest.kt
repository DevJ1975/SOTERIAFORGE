package com.soteriaforge.forgeauth

import com.soteriaforge.forgeapi.ApiClient
import com.soteriaforge.forgeapi.forgeJson
import kotlinx.coroutines.runBlocking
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

// The sign-in state machine the screens are drawn from, against a fake server.

private fun json(code: Int, body: String) =
    MockResponse.Builder().code(code).addHeader("Content-Type", "application/json").body(body).build()

private const val ME = """{"member":{"uid":"m1","displayName":"Pat Lee","role":"learner"},"tenant":{"id":"acme","name":"Acme"}}"""

class SignInFlowTest {
    private lateinit var server: MockWebServer
    private lateinit var prefs: MemoryDevicePrefs
    private lateinit var flow: SignInFlow

    @BeforeEach
    fun start() {
        server = MockWebServer()
        server.start()
        val store = MemoryTokenStore()
        prefs = MemoryDevicePrefs()
        flow = SignInFlow(Auth(ApiClient(server.url("/").toString(), store = store), store), prefs)
    }

    @AfterEach
    fun stop() = server.close()

    @Test
    fun `password sign-in ends signed in and remembers the organization`() = runBlocking {
        server.enqueue(json(200, """{"access":"a","refresh":"r"}"""))
        server.enqueue(json(200, ME))
        flow.signIn("pat@acme.com", "pw-12345", " ACME ")
        val state = flow.state.value as SignInState.SignedIn
        assertEquals("Pat Lee", state.me.member.displayName)
        assertEquals("acme", prefs.lastTenant)
        assertFalse(flow.busy.value)
        assertNull(flow.error.value)
        val body = forgeJson.parseToJsonElement(server.takeRequest().body!!.utf8()).jsonObject
        assertEquals("acme", body["tenant"]?.jsonPrimitive?.content, "organization is trimmed and lowercased")
    }

    @Test
    fun `a new profile picture shows at once, and nothing changes when signed out`() = runBlocking {
        flow.updateAvatar("preset:welder", null)
        assertEquals(SignInState.SignedOut, flow.state.value, "no one to update")
        server.enqueue(json(200, """{"access":"a","refresh":"r"}"""))
        server.enqueue(json(200, ME))
        flow.signIn("pat@acme.com", "pw-12345", "acme")
        flow.updateAvatar("photo", "https://cdn.example/p.jpg")
        val me = (flow.state.value as SignInState.SignedIn).me
        assertEquals("photo", me.member.avatar)
        assertEquals("https://cdn.example/p.jpg", me.avatarUrl)
        assertEquals("Pat Lee", me.member.displayName, "the rest of the profile is kept")
    }

    @Test
    fun `two-step sign-in goes through the code screen`() = runBlocking {
        server.enqueue(json(200, """{"mfaRequired":true,"challenge":"c1"}"""))
        flow.signIn("pat@acme.com", "pw-12345", "acme")
        assertEquals(SignInState.NeedsMfa("c1"), flow.state.value)
        server.enqueue(json(200, """{"access":"a","refresh":"r"}"""))
        server.enqueue(json(200, ME))
        flow.verifyMfa("c1", " 123456 ")
        assertTrue(flow.state.value is SignInState.SignedIn)
    }

    @Test
    fun `a wrong password shows the server's message and stays put`() = runBlocking {
        server.enqueue(json(401, """{"detail":"That email and password don't match."}"""))
        flow.signIn("pat@acme.com", "nope", "acme")
        assertEquals(SignInState.SignedOut, flow.state.value)
        assertEquals("That email and password don't match.", flow.error.value)
        flow.clearError()
        assertNull(flow.error.value)
    }

    @Test
    fun `email code, then choosing an organization`() = runBlocking {
        server.enqueue(json(200, "{}"))
        flow.sendCode(" pat@x.com ")
        assertEquals(SignInState.CodeSent("pat@x.com"), flow.state.value)
        server.enqueue(json(200, """{"chooseTenant":true,"ticket":"t1","tenants":[{"id":"acme","name":"Acme"},{"id":"lake","name":"Lakewood"}]}"""))
        flow.verifyCode("pat@x.com", "123456")
        val choosing = flow.state.value as SignInState.ChoosingTenant
        assertEquals(listOf("Acme", "Lakewood"), choosing.tenants.map { it.name })
        server.enqueue(json(200, """{"access":"a","refresh":"r"}"""))
        server.enqueue(json(200, ME))
        flow.chooseTenant("t1", "acme")
        assertTrue(flow.state.value is SignInState.SignedIn)
        flow.startOver()
        assertEquals(SignInState.SignedOut, flow.state.value)
    }

    @Test
    fun `shared tablet is set up by Tenant ID and signs in with a PIN`() = runBlocking {
        server.enqueue(json(200, """{"id":"acme","name":"Acme Foods"}"""))
        flow.setUpDevice("123 456")
        assertEquals(DeviceTenant("acme", "Acme Foods", "123456"), flow.deviceTenant.value)
        assertEquals(flow.deviceTenant.value, prefs.deviceTenant, "remembered for next launch")
        server.takeRequest()

        server.enqueue(json(200, """{"access":"a","refresh":"r"}"""))
        server.enqueue(json(200, ME))
        flow.signInWithPin(" pat ", "4321")
        val body = forgeJson.parseToJsonElement(server.takeRequest().body!!.utf8()).jsonObject
        assertEquals("pat", body["username"]?.jsonPrimitive?.content)
        assertTrue(flow.state.value is SignInState.SignedIn)

        flow.forgetDevice()
        assertNull(prefs.deviceTenant)
    }

    @Test
    fun `an unknown Tenant ID is an error, not a setup`() = runBlocking {
        server.enqueue(json(404, """{"detail":"No organization has that Tenant ID."}"""))
        flow.setUpDevice("999999")
        assertNull(flow.deviceTenant.value)
        assertEquals("No organization has that Tenant ID.", flow.error.value)
    }

    @Test
    fun `managed config only sets up a new six digit number`() = runBlocking {
        flow.applyManagedTenant(null)
        flow.applyManagedTenant("12")
        assertEquals(0, server.requestCount, "nothing to look up")
        server.enqueue(json(200, """{"id":"acme","name":"Acme"}"""))
        flow.applyManagedTenant("654321")
        flow.applyManagedTenant("654321")
        assertEquals(1, server.requestCount, "the same number isn't looked up twice")
    }

    @Test
    fun `passkey sign-in sends the app's answer with the challenge id`() = runBlocking {
        server.enqueue(json(200, """{"challengeId":"ch1","publicKey":{"challenge":"abc","rpId":"localhost"}}"""))
        server.enqueue(json(200, """{"access":"a","refresh":"r","device":"d1"}"""))
        server.enqueue(json(200, ME))
        var seen: PasskeyRequest? = null
        flow.signInWithPasskey { request ->
            seen = request
            """{"id":"cred","rawId":"cred","type":"public-key","response":{"clientDataJSON":"x"}}"""
        }
        assertEquals("ch1", seen?.challengeId)
        assertTrue(seen!!.requestJson.contains("\"rpId\":\"localhost\""), "options passed to Android as-is")
        server.takeRequest()
        val finish = forgeJson.parseToJsonElement(server.takeRequest().body!!.utf8()).jsonObject
        assertEquals("ch1", finish["challengeId"]?.jsonPrimitive?.content)
        assertEquals("mobile", finish["client"]?.jsonPrimitive?.content)
        assertEquals("cred", finish["credential"]?.jsonObject?.get("id")?.jsonPrimitive?.content)
        assertTrue(flow.state.value is SignInState.SignedIn)
    }

    @Test
    fun `closing the passkey sheet is not an error`() = runBlocking {
        server.enqueue(json(200, """{"challengeId":"ch1","publicKey":{"challenge":"abc"}}"""))
        flow.signInWithPasskey { null }
        assertEquals(SignInState.SignedOut, flow.state.value)
        assertNull(flow.error.value)
        assertEquals(1, server.requestCount)
    }

    @Test
    fun `a passkey problem from the prompt is shown`() = runBlocking {
        server.enqueue(json(200, """{"challengeId":"ch1","publicKey":{"challenge":"abc"}}"""))
        flow.signInWithPasskey { throw PasskeyException("No Forge passkey on this phone yet.") }
        assertEquals("No Forge passkey on this phone yet.", flow.error.value)
    }

    @Test
    fun `restore goes straight in when saved tokens still work`() = runBlocking {
        flow.restore()
        assertEquals(0, server.requestCount, "no tokens, no request")
        server.enqueue(json(200, """{"access":"a","refresh":"r"}"""))
        server.enqueue(json(200, ME))
        flow.signIn("pat@acme.com", "pw-12345", "acme")
        flow.startOver()
        server.enqueue(json(200, ME))
        flow.restore()
        assertTrue(flow.state.value is SignInState.SignedIn)
    }

    @Test
    fun `passkey domain is the API host without its first label`() {
        val auth = Auth(ApiClient("https://api.soteriaforge.online", store = MemoryTokenStore()), MemoryTokenStore())
        assertEquals("soteriaforge.online", auth.passkeyDomain())
        val local = Auth(ApiClient("http://localhost:8000", store = MemoryTokenStore()), MemoryTokenStore())
        assertNull(local.passkeyDomain())
    }
}
