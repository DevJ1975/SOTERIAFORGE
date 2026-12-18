import XCTest
@testable import ForgeAPI
@testable import ForgeAuth
#if canImport(FoundationNetworking)
import FoundationNetworking
#endif

/// What happens to a session around the edges: opening the app with no signal, the
/// server ending the session mid-use, and answers the app can't read. Uses the
/// `StubProtocol` server from APIClientTests.swift.
final class SessionTests: XCTestCase {
    private let meJSON = #"{"member":{"uid":"m1","role":"learner","displayName":"Pat Lee"},"tenant":{"id":"lakewood","name":"Lakewood"},"canAuthor":false,"avatarUrl":null}"#

    private var savedMe: Me {
        get throws { try JSONDecoder().decode(Me.self, from: Data(meJSON.utf8)) }
    }

    override func setUp() {
        StubProtocol.seen = []
        StubProtocol.handler = nil
    }

    private func makeAuth(tokens: Tokens?, profile: Me? = nil) -> Auth {
        let config = URLSessionConfiguration.ephemeral
        config.protocolClasses = [StubProtocol.self]
        let store = MemoryTokenStore(tokens)
        let api = APIClient(
            baseURL: URL(string: "https://api.example.test")!,
            store: store,
            session: URLSession(configuration: config)
        )
        return Auth(api: api, store: store, profiles: MemoryProfileStore(profile))
    }

    // MARK: Opening the app

    func testNobodySignedInMeansNoRequest() async {
        let result = await makeAuth(tokens: nil).restore()
        XCTAssertEqual(result, .signedOut)
        XCTAssertTrue(StubProtocol.seen.isEmpty)
    }

    func testASignedOutDeviceStaysSignedOut() async {
        // What sign-out leaves behind: the device token and an empty access token.
        let result = await makeAuth(tokens: Tokens(access: "", refresh: nil, device: "D1")).restore()
        XCTAssertEqual(result, .signedOut)
        XCTAssertTrue(StubProtocol.seen.isEmpty)
    }

    func testOnlineRestoreRemembersWhoItWas() async throws {
        StubProtocol.handler = { [meJSON] _ in (200, meJSON) }
        let auth = makeAuth(tokens: Tokens(access: "A1", refresh: "R1"))
        let me = try savedMe
        let result = await auth.restore()
        XCTAssertEqual(result, .signedIn(me))
        let cached = await auth.profiles.load()
        XCTAssertEqual(cached, me)
    }

    /// The bug this fixes: with no signal at launch the app used to sign the learner out,
    /// which hid every lesson they had saved for offline use.
    func testNoSignalOpensOnTheSavedProfile() async throws {
        StubProtocol.handler = { _ in (-1, "") }
        let me = try savedMe
        let auth = makeAuth(tokens: Tokens(access: "A1", refresh: "R1"), profile: me)
        let result = await auth.restore()
        XCTAssertEqual(result, .offline(me))
        // Requests made while offline still say which organization they are for.
        let tenant = await auth.api.tenant
        XCTAssertEqual(tenant, "lakewood")
        // And the session is kept for when the signal comes back.
        let tokens = await auth.store.load()
        XCTAssertEqual(tokens?.refresh, "R1")
    }

    func testAServerOutageAlsoOpensOnTheSavedProfile() async throws {
        StubProtocol.handler = { _ in (502, "<html>Bad gateway</html>") }
        let me = try savedMe
        let result = await makeAuth(tokens: Tokens(access: "A1", refresh: "R1"), profile: me).restore()
        XCTAssertEqual(result, .offline(me))
    }

    func testNoSignalAndNothingSavedMeansSignIn() async {
        StubProtocol.handler = { _ in (-1, "") }
        let result = await makeAuth(tokens: Tokens(access: "A1", refresh: "R1")).restore()
        XCTAssertEqual(result, .signedOut)
    }

    func testARevokedSessionForgetsTheProfile() async throws {
        StubProtocol.handler = { _ in (401, #"{"detail":"Signed out."}"#) }
        let auth = makeAuth(tokens: Tokens(access: "A1", refresh: "R1"), profile: try savedMe)
        let result = await auth.restore()
        XCTAssertEqual(result, .signedOut)
        let cached = await auth.profiles.load()
        XCTAssertNil(cached)
    }

    func testASwitchedOffAccountIsSignedOut() async throws {
        // A suspended organization or deactivated member gets 403 on /me.
        StubProtocol.handler = { _ in (403, #"{"detail":"This account is switched off."}"#) }
        let result = await makeAuth(tokens: Tokens(access: "A1", refresh: "R1"), profile: try savedMe).restore()
        XCTAssertEqual(result, .signedOut)
    }

    func testSignOutForgetsTheProfile() async throws {
        StubProtocol.handler = { _ in (204, "") }
        let auth = makeAuth(tokens: Tokens(access: "A1", refresh: "R1"), profile: try savedMe)
        await auth.signOut()
        let cached = await auth.profiles.load()
        XCTAssertNil(cached)
    }

    // MARK: Mid-use

    func testARefusedRefreshTellsTheApp() async throws {
        StubProtocol.handler = { _ in (401, #"{"detail":"Expired."}"#) }
        let auth = makeAuth(tokens: Tokens(access: "A1", refresh: "R1"))
        let told = expectation(description: "session ended")
        await auth.api.onSessionEnded { told.fulfill() }
        _ = try? await auth.api.send(.get("enrollments/me"), as: [String].self)
        await fulfillment(of: [told], timeout: 2)
    }

    func testAnOutageDuringRefreshDoesNotEndTheSession() async throws {
        StubProtocol.handler = { request in
            request.url?.path == "/api/auth/refresh" ? (503, "{}") : (401, #"{"detail":"Expired."}"#)
        }
        let auth = makeAuth(tokens: Tokens(access: "A1", refresh: "R1"))
        let told = expectation(description: "session ended")
        told.isInverted = true
        await auth.api.onSessionEnded { told.fulfill() }
        _ = try? await auth.api.send(.get("enrollments/me"), as: [String].self)
        await fulfillment(of: [told], timeout: 0.5)
    }

    func testAnAnswerTheAppCannotReadAsksForAnUpdate() async {
        // A newer server that renamed a field.
        StubProtocol.handler = { _ in (200, #"{"person":{"id":"m1"}}"#) }
        do {
            let _: Me = try await makeAuth(tokens: Tokens(access: "A1", refresh: "R1")).api.send(.get("me"))
            XCTFail("should throw")
        } catch let error as APIError {
            XCTAssertEqual(error, .unreadableAnswer)
        } catch {
            XCTFail("expected APIError, got \(error)")
        }
    }
}

/// Settings the device keeps between launches.
final class DeviceSettingsTests: XCTestCase {
    func testTheAPIAddressFallsBackToProduction() {
        XCTAssertEqual(APIAddress.resolve(managed: nil, override: nil), APIAddress.production)
        // These used to crash the app at launch (force-unwrapped URL) or silently fail
        // every request (plain http is blocked by App Transport Security).
        XCTAssertEqual(APIAddress.resolve(managed: nil, override: ""), APIAddress.production)
        XCTAssertEqual(APIAddress.resolve(managed: nil, override: "not a url"), APIAddress.production)
        XCTAssertEqual(APIAddress.resolve(managed: nil, override: "http://api.example.test"), APIAddress.production)
        XCTAssertEqual(APIAddress.resolve(managed: nil, override: "https://"), APIAddress.production)
    }

    func testTheMDMAddressBeatsTheDeveloperOne() {
        let url = APIAddress.resolve(managed: "https://forge.acme.test", override: "https://api.dev.test")
        XCTAssertEqual(url.host, "forge.acme.test")
        XCTAssertEqual(APIAddress.resolve(managed: nil, override: " https://api.dev.test ").host, "api.dev.test")
    }

    func testManagedConfigAcceptsHowMDMsTypeValues() {
        XCTAssertEqual(ManagedConfig(["forgeTenantNumber": "246810"]).tenantNumber, "246810")
        XCTAssertEqual(ManagedConfig(["forgeTenantNumber": 246810]).tenantNumber, "246810")
        XCTAssertEqual(ManagedConfig(["forgeTenantNumber": "246 810"]).tenantNumber, "246810")
        XCTAssertNil(ManagedConfig(["forgeTenantNumber": "24681"]).tenantNumber)
        XCTAssertNil(ManagedConfig([:]).tenantNumber)
        XCTAssertEqual(ManagedConfig(["forgeAPI": "https://forge.acme.test"]).apiBase, "https://forge.acme.test")
        XCTAssertNil(ManagedConfig(["forgeAPI": "http://forge.acme.test"]).apiBase)
        XCTAssertNil(ManagedConfig(["forgeAPI": 42]).apiBase)
    }

    func testASharedIPadRemembersItsOrganization() throws {
        let defaults = try XCTUnwrap(UserDefaults(suiteName: "DeviceSettingsTests"))
        defaults.removePersistentDomain(forName: "DeviceSettingsTests")
        XCTAssertNil(DeviceTenant.saved(in: defaults))
        let tenant = DeviceTenant(id: "granite-peak", name: "Granite Peak", number: "246810")
        DeviceTenant.save(tenant, in: defaults)
        XCTAssertEqual(DeviceTenant.saved(in: defaults), tenant)
        DeviceTenant.save(nil, in: defaults)
        XCTAssertNil(DeviceTenant.saved(in: defaults))
    }

    func testTenantIDsAreSixDigitsHoweverTheyAreTyped() {
        XCTAssertEqual(DeviceTenant.normalizedNumber("246810"), "246810")
        XCTAssertEqual(DeviceTenant.normalizedNumber("246-810"), "246810")
        XCTAssertEqual(DeviceTenant.normalizedNumber("٢٤٦٨١٠"), "246810")  // Arabic number pad
        XCTAssertNil(DeviceTenant.normalizedNumber("2468"))
        XCTAssertNil(DeviceTenant.normalizedNumber("2468101"))
        XCTAssertNil(DeviceTenant.normalizedNumber(""))
    }

    func testDigitsFromAnyNumberPadBecomeWesternDigits() {
        XCTAssertEqual("١٢٣٤".westernDigits, "1234")
        XCTAssertEqual("۱۲۳۴".westernDigits, "1234")  // Persian/Urdu digits
        XCTAssertEqual("12 34".westernDigits, "1234")
        XCTAssertEqual("pin".westernDigits, "")
    }
}
