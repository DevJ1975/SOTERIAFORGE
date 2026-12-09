import Foundation
import Observation
import ForgeAPI
import ForgeAuth
import ForgeBrand
import ForgeLive

/// What both apps hold: the API, sign-in, and who is signed in.
@MainActor
@Observable
final class AppModel {
    enum State: Equatable {
        case signedOut
        case needsMFA(challenge: String)
        case codeSent(email: String)
        case choosingTenant(ticket: String, tenants: [EmailVerifyAnswer.TenantChoice])
        case signedIn(Me)

        var tenantId: String? {
            if case .signedIn(let me) = self { return me.tenant?.id }
            return nil
        }
    }

    var state: State = .signedOut {
        didSet {
            if case .signedIn(let me) = state, me.tenant?.id != oldValue.tenantId {
                Task { await loadBranding(tenant: me.tenant?.id) }
            } else if case .signedOut = state {
                theme = .forge
            }
        }
    }
    /// The Forge palette with the tenant's branding on top (its colors and logo).
    var theme: ForgeTheme = .forge
    var error: String?
    var busy = false

    let auth: Auth

    init() {
        let base = URL(string: UserDefaults.standard.string(forKey: "forgeAPI") ?? "https://api.soteriaforge.com")!
        let store = KeychainTokenStore()
        auth = Auth(api: APIClient(baseURL: base, store: store), store: store)
    }

    var me: Me? {
        if case .signedIn(let me) = state { return me }
        return nil
    }

    /// The Engage endpoints, on the signed-in client.
    var live: LiveAPI { LiveAPI(client: auth.api) }

    func restore() async {
        await run { self.state = .signedIn(try await self.auth.me()) }
        if case .signedIn = state {} else { error = nil }
    }

    func signIn(email: String, password: String, tenant: String) async {
        await run {
            switch try await self.auth.signIn(email: email, password: password, tenant: tenant.isEmpty ? nil : tenant) {
            case .needsMFA(let challenge): self.state = .needsMFA(challenge: challenge)
            default: self.state = .signedIn(try await self.auth.me())
            }
        }
    }

    func verifyMFA(challenge: String, code: String) async {
        await run {
            try await self.auth.verifyMFA(challenge: challenge, code: code)
            self.state = .signedIn(try await self.auth.me())
        }
    }

    func sendCode(email: String) async {
        await run {
            try await self.auth.startEmailCode(email: email)
            self.state = .codeSent(email: email)
        }
    }

    func verifyCode(email: String, code: String) async {
        await run {
            switch try await self.auth.verifyEmailCode(email: email, code: code) {
            case .chooseTenant(let ticket, let tenants): self.state = .choosingTenant(ticket: ticket, tenants: tenants)
            default: self.state = .signedIn(try await self.auth.me())
            }
        }
    }

    func choose(ticket: String, tenant: String) async {
        await run {
            try await self.auth.chooseTenant(ticket: ticket, tenant: tenant)
            self.state = .signedIn(try await self.auth.me())
        }
    }

    /// The tenant's branding; Forge's own when it has none or it can't be fetched.
    func loadBranding(tenant: String?) async {
        guard let tenant, !tenant.isEmpty else {
            theme = .forge
            return
        }
        do {
            let branding = try await auth.api.branding(tenant: tenant)
            theme = ForgeTheme(
                overrides: branding.branding?.colors ?? [:],
                logoURL: branding.logoURL,
                tenantName: branding.name
            )
        } catch {
            theme = .forge  // branding is cosmetic: never block the app on it
        }
    }

    func signOut() async {
        await auth.signOut()
        state = .signedOut
    }

    private func run(_ work: @escaping () async throws -> Void) async {
        busy = true
        error = nil
        defer { busy = false }
        do {
            try await work()
        } catch {
            self.error = error.localizedDescription
        }
    }
}
