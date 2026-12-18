import Foundation
import ForgeAPI
#if canImport(Security)
import Security
#endif

// Sign-in for both apps. The Mac app is for staff (email + password, then an
// authenticator code when MFA is on). Learners sign in with a work email and a 6-digit
// code on their own phone, or with username + PIN on a shared iPad. All of them ask for
// `client: "mobile"`, so tokens come back in the body and go to the Keychain.

/// Tokens in memory only: tests, previews, and shared iPads between sign-ins.
public actor MemoryTokenStore: TokenStore {
    private var tokens: Tokens?

    public init(_ tokens: Tokens? = nil) {
        self.tokens = tokens
    }

    public func load() async -> Tokens? { tokens }

    public func save(_ tokens: Tokens?) async {
        self.tokens = tokens
    }
}

#if canImport(Security)
/// One generic-password item in the Keychain, readable only on this device after the
/// first unlock (so a background push can still use it). Tokens and the cached profile
/// each get their own `account` under the same service.
struct KeychainSlot: Sendable {
    let service: String
    let account: String

    private var query: [String: Any] {
        [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: account,
        ]
    }

    func read() -> Data? {
        var q = query
        q[kSecReturnData as String] = true
        q[kSecMatchLimit as String] = kSecMatchLimitOne
        var item: CFTypeRef?
        guard SecItemCopyMatching(q as CFDictionary, &item) == errSecSuccess else { return nil }
        return item as? Data
    }

    /// Nil deletes the item. Delete-then-add is simpler than SecItemUpdate and the
    /// window between the two calls doesn't matter for one app on one device.
    func write(_ data: Data?) {
        SecItemDelete(query as CFDictionary)
        guard let data else { return }
        var q = query
        q[kSecValueData as String] = data
        q[kSecAttrAccessible as String] = kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly
        SecItemAdd(q as CFDictionary, nil)
    }
}

/// Tokens in the Keychain, readable only on this device after first unlock.
public actor KeychainTokenStore: TokenStore {
    private let slot: KeychainSlot

    public init(service: String = "com.soteriaforge.immersive", account: String = "tokens") {
        slot = KeychainSlot(service: service, account: account)
    }

    public func load() async -> Tokens? {
        slot.read().flatMap { try? JSONDecoder().decode(Tokens.self, from: $0) }
    }

    public func save(_ tokens: Tokens?) async {
        slot.write(tokens.flatMap { try? JSONEncoder().encode($0) })
    }
}
#endif

/// Where a sign-in got to.
public enum SignInStep: Sendable, Equatable {
    case signedIn
    /// Staff with an authenticator: call `verifyMFA` with this challenge.
    case needsMFA(challenge: String)
    /// A learner email in several organizations: call `chooseTenant`.
    case chooseTenant(ticket: String, tenants: [EmailVerifyAnswer.TenantChoice])
}

/// What `Auth.restore()` found when the app opened.
public enum RestoredSession: Sendable, Equatable {
    /// The server confirmed who is signed in.
    case signedIn(Me)
    /// The server couldn't be asked (no signal, or it's down), but this device has a
    /// session and remembers whose it is. Open the app on that, with what's saved.
    case offline(Me)
    /// Nobody is signed in, or the server said the session is over.
    case signedOut
}

public struct Auth: Sendable {
    public let api: APIClient
    public let store: TokenStore
    /// The last `me()` answer, kept so the app can open without a connection.
    public let profiles: ProfileStore

    public init(api: APIClient, store: TokenStore, profiles: ProfileStore = MemoryProfileStore()) {
        self.api = api
        self.store = store
        self.profiles = profiles
    }

    /// Pick up where the app left off. Learners open Forge in warehouses and on job sites
    /// with no signal, and their saved lessons only show once they're signed in, so a
    /// failed network call must not sign them out. Only the server saying no (401/403)
    /// does that.
    public func restore() async -> RestoredSession {
        guard let tokens = await store.load(), !tokens.access.isEmpty else { return .signedOut }
        do {
            return .signedIn(try await me())
        } catch let error as APIError where error.endsSession {
            await profiles.save(nil)
            return .signedOut
        } catch {
            guard let saved = await profiles.load() else { return .signedOut }
            if let tenant = saved.tenant?.id {
                await api.setTenant(tenant)
            }
            return .offline(saved)
        }
    }

    /// Email and password (staff, and learners who have a password).
    public func signIn(email: String, password: String, tenant: String?) async throws -> SignInStep {
        struct Body: Encodable {
            let email: String
            let password: String
            let tenant: String?
            let client = "mobile"
            let device: String?
        }
        let device = await store.load()?.device
        let answer: LoginAnswer = try await api.send(
            .post("auth/login", Body(email: email, password: password, tenant: tenant, device: device), authenticated: false)
        )
        if answer.mfaRequired == true, let challenge = answer.challenge {
            return .needsMFA(challenge: challenge)
        }
        try await keep(access: answer.access, refresh: answer.refresh, expiresIn: answer.expiresIn, device: answer.device)
        return .signedIn
    }

    /// The authenticator (or recovery) code after `.needsMFA`.
    public func verifyMFA(challenge: String, code: String) async throws {
        struct Body: Encodable {
            let challenge: String
            let code: String
            let client = "mobile"
        }
        let tokens: Tokens = try await api.send(.post("auth/mfa/verify", Body(challenge: challenge, code: code), authenticated: false))
        try await keep(access: tokens.access, refresh: tokens.refresh, expiresIn: tokens.expiresIn, device: tokens.device)
    }

    /// Learner, personal phone: email a 6-digit code. Always succeeds (no account hints).
    public func startEmailCode(email: String) async throws {
        struct Body: Encodable { let email: String }
        try await api.sendIgnoringBody(.post("auth/email/start", Body(email: email), authenticated: false))
    }

    public func verifyEmailCode(email: String, code: String) async throws -> SignInStep {
        struct Body: Encodable {
            let email: String
            let code: String
            let client = "mobile"
        }
        let answer: EmailVerifyAnswer = try await api.send(
            .post("auth/email/verify", Body(email: email, code: code), authenticated: false)
        )
        if answer.chooseTenant == true, let ticket = answer.ticket {
            return .chooseTenant(ticket: ticket, tenants: answer.tenants ?? [])
        }
        try await keep(access: answer.access, refresh: answer.refresh, expiresIn: answer.expiresIn, device: answer.device)
        return .signedIn
    }

    public func chooseTenant(ticket: String, tenant: String) async throws {
        struct Body: Encodable {
            let ticket: String
            let tenant: String
            let client = "mobile"
        }
        let tokens: Tokens = try await api.send(.post("auth/email/choose", Body(ticket: ticket, tenant: tenant), authenticated: false))
        await api.setTenant(tenant)
        try await keep(access: tokens.access, refresh: tokens.refresh, expiresIn: tokens.expiresIn, device: tokens.device)
    }

    /// Learner, shared iPad: username and PIN in the device's organization.
    public func signIn(username: String, pin: String, tenant: String) async throws {
        struct Body: Encodable {
            let username: String
            let pin: String
            let tenant: String
            let client = "mobile"
            let device: String?
        }
        let device = await store.load()?.device
        let tokens: Tokens = try await api.send(
            .post("auth/pin", Body(username: username, pin: pin, tenant: tenant, device: device), authenticated: false)
        )
        try await keep(access: tokens.access, refresh: tokens.refresh, expiresIn: tokens.expiresIn, device: tokens.device)
    }

    /// "Forgot password": email a reset link. Always succeeds, like the website, so the
    /// answer never reveals whether the address has an account. The link opens the
    /// organization's Forge website, where the new password is set.
    public func requestPasswordReset(email: String, tenant: String) async throws {
        struct Body: Encodable {
            let email: String
            let tenant: String
        }
        try await api.sendIgnoringBody(.post("auth/password-reset", Body(email: email, tenant: tenant), authenticated: false))
    }

    /// Who is signed in, and in which organization.
    public func me() async throws -> Me {
        let me: Me = try await api.send(.get("me"))
        if let tenant = me.tenant?.id {
            await api.setTenant(tenant)
        }
        await profiles.save(me)
        return me
    }

    /// Sign out here and revoke the refresh token on the server (best effort). The
    /// known-device token stays, so the next sign-in on this device isn't treated as new.
    public func signOut() async {
        if let refresh = await store.load()?.refresh {
            struct Body: Encodable {
                let refresh: String
                let client = "mobile"
            }
            if let endpoint = try? Endpoint.post("auth/logout", Body(refresh: refresh)) {
                try? await api.sendIgnoringBody(endpoint)
            }
        }
        let device = await store.load()?.device
        await store.save(device.map { Tokens(access: "", refresh: nil, device: $0) })
        await profiles.save(nil)
    }

    private func keep(access: String?, refresh: String?, expiresIn: Int?, device: String?) async throws {
        guard let access, !access.isEmpty else {
            throw APIError(status: 500, message: "The server didn't return a session.")
        }
        let keptDevice: String?
        if let device {
            keptDevice = device
        } else {
            keptDevice = await store.load()?.device
        }
        await store.save(Tokens(access: access, refresh: refresh, expiresIn: expiresIn, device: keptDevice))
    }
}
