import XCTest
@testable import ForgeAPI
@testable import ForgeAuth
#if canImport(FoundationNetworking)
import FoundationNetworking
#endif

/// Serves canned answers and records requests. A negative status stands for "no
/// connection": the request fails the way it does in airplane mode.
final class StubProtocol: URLProtocol, @unchecked Sendable {
    nonisolated(unsafe) static var handler: ((URLRequest) -> (Int, String))?
    nonisolated(unsafe) static var seen: [URLRequest] = []

    override class func canInit(with request: URLRequest) -> Bool { true }
    override class func canonicalRequest(for request: URLRequest) -> URLRequest { request }

    override func startLoading() {
        var request = self.request
        if request.httpBody == nil, let stream = request.httpBodyStream {
            stream.open()
            var data = Data()
            var buffer = [UInt8](repeating: 0, count: 4096)
            while stream.hasBytesAvailable {
                let n = stream.read(&buffer, maxLength: buffer.count)
                if n <= 0 { break }
                data.append(buffer, count: n)
            }
            stream.close()
            request.httpBody = data
        }
        Self.seen.append(request)
        let (status, body) = Self.handler?(request) ?? (404, "{}")
        if status < 0 {
            client?.urlProtocol(self, didFailWithError: URLError(.notConnectedToInternet))
            return
        }
        let response = HTTPURLResponse(url: request.url!, statusCode: status, httpVersion: nil, headerFields: nil)!
        client?.urlProtocol(self, didReceive: response, cacheStoragePolicy: .notAllowed)
        client?.urlProtocol(self, didLoad: Data(body.utf8))
        client?.urlProtocolDidFinishLoading(self)
    }

    override func stopLoading() {}
}

final class APIClientTests: XCTestCase {
    private func client(_ store: TokenStore) -> APIClient {
        let config = URLSessionConfiguration.ephemeral
        config.protocolClasses = [StubProtocol.self]
        return APIClient(
            baseURL: URL(string: "https://api.example.test")!,
            tenant: "lakewood",
            store: store,
            session: URLSession(configuration: config)
        )
    }

    override func setUp() {
        StubProtocol.seen = []
        StubProtocol.handler = nil
    }

    func testSendsTenantAndBearer() async throws {
        StubProtocol.handler = { _ in
            (200, #"{"member":{"uid":"m1","role":"instructor"},"tenant":{"id":"lakewood","name":"Lakewood"},"canAuthor":true,"avatarUrl":null}"#)
        }
        let api = client(MemoryTokenStore(Tokens(access: "A1", refresh: "R1")))
        let me: Me = try await api.send(.get("me"))
        XCTAssertEqual(me.member.role, "instructor")
        let request = try XCTUnwrap(StubProtocol.seen.first)
        XCTAssertEqual(request.url?.path, "/api/me")
        XCTAssertEqual(request.value(forHTTPHeaderField: "X-Forge-Tenant"), "lakewood")
        XCTAssertEqual(request.value(forHTTPHeaderField: "Authorization"), "Bearer A1")
    }

    func testRefreshesOnceOn401() async throws {
        StubProtocol.handler = { request in
            if request.url?.path == "/api/auth/refresh" {
                return (200, #"{"access":"A2","refresh":"R2","expiresIn":900}"#)
            }
            let bearer = request.value(forHTTPHeaderField: "Authorization")
            return bearer == "Bearer A2"
                ? (200, #"{"member":{"uid":"m1","role":"learner"},"tenant":null,"canAuthor":false,"avatarUrl":null}"#)
                : (401, #"{"detail":"Expired."}"#)
        }
        let store = MemoryTokenStore(Tokens(access: "A1", refresh: "R1"))
        let me: Me = try await client(store).send(.get("me"))
        XCTAssertEqual(me.member.role, "learner")
        let saved = await store.load()
        XCTAssertEqual(saved?.access, "A2")
        XCTAssertEqual(saved?.refresh, "R2")
        let refresh = try XCTUnwrap(StubProtocol.seen.first { $0.url?.path == "/api/auth/refresh" })
        let body = try XCTUnwrap(refresh.httpBody.flatMap { String(data: $0, encoding: .utf8) })
        XCTAssertTrue(body.contains(#""client":"mobile""#), body)
    }

    func testFailedRefreshSignsOut() async throws {
        StubProtocol.handler = { _ in (401, #"{"detail":"Nope."}"#) }
        let store = MemoryTokenStore(Tokens(access: "A1", refresh: "R1"))
        do {
            let _: Me = try await client(store).send(.get("me"))
            XCTFail("should throw")
        } catch let error as APIError {
            XCTAssertEqual(error, .signedOut)
        }
        let saved = await store.load()
        XCTAssertNil(saved)
    }

    /// A server hiccup during refresh must not sign the learner out: their tokens (and
    /// with them any offline work still waiting to be sent) have to survive it.
    func testRefreshDuringAnOutageKeepsTheSession() async throws {
        StubProtocol.handler = { request in
            request.url?.path == "/api/auth/refresh" ? (503, #"{"detail":"Restarting."}"#) : (401, #"{"detail":"Expired."}"#)
        }
        let store = MemoryTokenStore(Tokens(access: "A1", refresh: "R1", device: "D1"))
        do {
            let _: Me = try await client(store).send(.get("me"))
            XCTFail("should throw")
        } catch let error as APIError {
            XCTAssertEqual(error.status, 503)
        }
        let saved = await store.load()
        XCTAssertEqual(saved?.refresh, "R1")
        XCTAssertEqual(saved?.access, "A1")
    }

    /// A dead refresh token ends the session but keeps the known-device token.
    func testDeadRefreshKeepsTheDeviceToken() async throws {
        StubProtocol.handler = { _ in (401, #"{"detail":"Signed out."}"#) }
        let store = MemoryTokenStore(Tokens(access: "A1", refresh: "R1", device: "D1"))
        _ = try? await client(store).send(.get("me"), as: Me.self)
        let saved = await store.load()
        XCTAssertEqual(saved?.device, "D1")
        XCTAssertNil(saved?.refresh)
        XCTAssertEqual(saved?.access, "")
    }

    /// Face ID sign-in: both steps carry the origin iOS signs for (https://<rp id>), and
    /// the credential goes up base64url-encoded like a browser's.
    func testPasskeySignInSendsTheAppOriginAndCredential() async throws {
        StubProtocol.handler = { request in
            switch request.url?.path {
            case "/api/auth/passkeys/sign-in/options":
                return (200, #"{"challengeId":"ch1","publicKey":{"challenge":"AQID","rpId":"example.test"}}"#)
            case "/api/auth/passkeys/sign-in":
                return (200, #"{"access":"A5","refresh":"R5","expiresIn":900,"device":"D5"}"#)
            default: return (404, "{}")
            }
        }
        let store = MemoryTokenStore()
        let auth = Auth(api: client(store), store: store)
        XCTAssertEqual(auth.passkeyDomain, "example.test")
        let challenge = try await auth.passkeyChallenge(tenant: nil)
        XCTAssertEqual(challenge.challenge, Data([1, 2, 3]))
        XCTAssertEqual(challenge.relyingParty, "example.test")
        let assertion = PasskeyAssertion(
            credentialID: Data([0xfb, 0xff]), clientDataJSON: Data("{}".utf8),
            authenticatorData: Data([9]), signature: Data([8]), userID: Data([7])
        )
        try await auth.finishPasskey(challenge, assertion, tenant: nil)

        for request in StubProtocol.seen {
            XCTAssertEqual(request.value(forHTTPHeaderField: "Origin"), "https://example.test")
        }
        let finish = try XCTUnwrap(StubProtocol.seen.last?.httpBody)
        let body = try XCTUnwrap(JSONSerialization.jsonObject(with: finish) as? [String: Any])
        XCTAssertEqual(body["client"] as? String, "mobile")
        XCTAssertNil(body["tenant"])
        let credential = try XCTUnwrap(body["credential"] as? [String: Any])
        XCTAssertEqual(credential["rawId"] as? String, "-_8")
        let saved = await store.load()
        XCTAssertEqual(saved?.access, "A5")
        XCTAssertEqual(saved?.device, "D5")
    }

    func testStaffSignInWithMFA() async throws {
        StubProtocol.handler = { request in
            switch request.url?.path {
            case "/api/auth/login": return (200, #"{"mfaRequired":true,"challenge":"C1"}"#)
            case "/api/auth/mfa/verify": return (200, #"{"access":"A9","refresh":"R9","expiresIn":900,"device":"D1"}"#)
            default: return (404, "{}")
            }
        }
        let store = MemoryTokenStore()
        let auth = Auth(api: client(store), store: store)
        let step = try await auth.signIn(email: "a@b.test", password: "pw-123456", tenant: "lakewood")
        XCTAssertEqual(step, .needsMFA(challenge: "C1"))
        try await auth.verifyMFA(challenge: "C1", code: "123456")
        let saved = await store.load()
        XCTAssertEqual(saved?.access, "A9")
        XCTAssertEqual(saved?.device, "D1")
    }

    func testSignOutKeepsTheDeviceToken() async throws {
        StubProtocol.handler = { _ in (204, "") }
        let store = MemoryTokenStore(Tokens(access: "A1", refresh: "R1", device: "D1"))
        let api = client(store)
        await Auth(api: api, store: store).signOut()
        let saved = await store.load()
        XCTAssertEqual(saved?.device, "D1")
        XCTAssertNil(saved?.refresh)
        do {
            let _: Me = try await api.send(.get("me"))
            XCTFail("should be signed out")
        } catch let error as APIError {
            XCTAssertEqual(error, .signedOut)
        }
    }

    func testPathsMayCarryAQuery() async {
        let api = client(MemoryTokenStore(nil))
        let url = await api.url(for: "engage/sessions/s1/results?beatId=preop-b4")
        XCTAssertEqual(url.absoluteString, "https://api.example.test/api/engage/sessions/s1/results?beatId=preop-b4")
    }
}
