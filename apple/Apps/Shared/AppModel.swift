import Foundation
import Observation
import ForgeAPI
import ForgeAuth
import ForgeBrand
import ForgeLearn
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

        var memberId: String? {
            if case .signedIn(let me) = self { return me.member.uid }
            return nil
        }
    }

    var state: State = .signedOut {
        didSet {
            if case .signedIn(let me) = state {
                // A different person (even in the same organization, on a shared iPad)
                // gets their own outbox, so their answers only ever go out as them.
                if me.member.uid != oldValue.memberId || me.tenant?.id != oldValue.tenantId {
                    // Never show one person's messages (or unread count) to the next.
                    messages = []
                    unreadMessages = 0
                    Task { await loadMessages() }
                    library = OfflineLibrary(tenant: me.tenant?.id ?? "none", member: me.member.uid)
                    // Anything this person left queued last time (signed out offline on a
                    // shared iPad) goes out now, under their own session.
                    Task { await syncOutbox() }
                }
                if me.tenant?.id != oldValue.tenantId {
                    // Course files are per organization (see AssetStore); signed links
                    // cached for the last one are no use to this one.
                    assets = AssetStore(tenant: me.tenant?.id ?? "none", api: learn)
                    Task { await loadBranding(tenant: me.tenant?.id) }
                }
                if let tenant = me.tenant?.id { lastTenant = tenant }
                Task { await registerPush() }
            } else if case .signedOut = state {
                theme = .forge
                library = OfflineLibrary(tenant: "none")
                messages = []
                unreadMessages = 0
            }
        }
    }
    /// The Forge palette with the tenant's branding on top (its colors and logo).
    var theme: ForgeTheme = .forge
    var error: String?
    var busy = false
    /// Lessons saved on this device and answers waiting to be sent, for the signed-in
    /// organization.
    private(set) var library = OfflineLibrary(tenant: "none")
    /// Pictures, narration and video clips of the signed-in organization's lessons:
    /// saved copies first, signed links otherwise.
    private(set) var assets: AssetStore
    /// A shared iPad's organization (set once with its 6-digit Tenant ID): the sign-in
    /// screen then asks for username and PIN.
    var deviceTenant: DeviceTenant? = DeviceTenant.saved {
        didSet { DeviceTenant.save(deviceTenant) }
    }

    /// This install's APNs token, once Apple hands it over (iPhone and iPad).
    private(set) var pushToken: String?
    /// A notification tapped or a link opened, for the screens to act on.
    var openedLink: AppLink?
    /// Announcements for the signed-in person (company and Soteria Forge), newest first.
    private(set) var messages: [Announcement] = []
    /// How many of `messages` this person hasn't opened on this device: the Messages badge.
    private(set) var unreadMessages = 0
    /// What the server says about this build: nothing, "update available" or "update required".
    private(set) var update: AppUpdateStatus = .current
    private(set) var updateInfo: AppVersionInfo?

    /// The live class this device is following (iPhone/iPad), if any.
    var liveSession: LiveSession?

    func leaveClass() {
        liveSession?.stop()
        liveSession = nil
    }

    let auth: Auth

    static let productionAPI = "https://api.soteriaforge.online"

    init() {
        // Production lives on soteriaforge.online (the .com domain is parked). An MDM can
        // point the app at another deployment; a developer can override it in defaults.
        let base = URL(string: ManagedConfig.apiBase ?? UserDefaults.standard.string(forKey: "forgeAPI") ?? AppModel.productionAPI)!
        let store = KeychainTokenStore()
        auth = Auth(api: APIClient(baseURL: base, store: store), store: store)
        assets = AssetStore(tenant: "none", api: LearnAPI(client: auth.api))
    }

    var me: Me? {
        if case .signedIn(let me) = state { return me }
        return nil
    }

    /// The Engage endpoints, on the signed-in client.
    var live: LiveAPI { LiveAPI(client: auth.api) }

    /// The Forge website for this API (https://soteriaforge.online for
    /// api.soteriaforge.online). Embedded YouTube players need it as their Referer.
    var webOrigin: URL? {
        guard let host = auth.api.baseURL.host, let dot = host.firstIndex(of: ".") else { return nil }
        return URL(string: "https://" + host[host.index(after: dot)...])
    }

    /// The learner endpoints (My training, lessons on your own).
    var learn: LearnAPI { LearnAPI(client: auth.api) }

    /// Fetch Messages. Quiet on failure (offline): the last list stays on screen.
    func loadMessages() async {
        guard let member = me?.member.uid else { return }
        guard let list = try? await learn.announcements() else { return }
        // Signed out (or someone else signed in) while we waited: drop the answer.
        guard me?.member.uid == member else { return }
        messages = list
        unreadMessages = ReadMessages(member: member).unread(in: list)
    }

    /// Opening Messages reads them all; the badge goes away.
    func markMessagesRead() {
        guard let member = me?.member.uid else { return }
        ReadMessages(member: member).markRead(messages.map(\.id), inbox: messages)
        unreadMessages = 0
    }

    /// Ask the server whether this build is out of date. Runs on launch and when the app
    /// comes back to the front, before sign-in too: a build that's too old may not be
    /// able to sign in, and this is how it finds out why.
    func checkForUpdate() async {
        let installed = Bundle.main.object(forInfoDictionaryKey: "CFBundleShortVersionString") as? String ?? "0"
        guard let info = try? await learn.appVersion() else { return }
        updateInfo = info
        update = info.status(installed: installed)
    }

    /// Send answers and completions saved while offline. Quiet: they stay queued on failure.
    func syncOutbox() async {
        _ = await library.flush(using: learn)
    }

    func restore() async {
        await run { self.state = .signedIn(try await self.auth.me()) }
        if case .signedIn = state {} else { error = nil }
    }

    /// The organization (Forge site name, e.g. "acme" for acme.soteriaforge.online) of
    /// the last sign-in on this device. Password sign-in and "forgot password" need it,
    /// because an email address is only unique inside one organization.
    var lastTenant: String = UserDefaults.standard.string(forKey: "forgeLastTenant") ?? "" {
        didSet { UserDefaults.standard.set(lastTenant, forKey: "forgeLastTenant") }
    }

    /// Face ID / Touch ID sign-in with a passkey. `perform` shows the system sheet (it
    /// needs the view's window, so the sign-in screen passes it in) and returns what the
    /// device signed. A shared iPad only accepts passkeys from its own organization.
    func signInWithPasskey(_ perform: @escaping @MainActor (PasskeyChallenge) async throws -> PasskeyAssertion?) async {
        await run {
            let tenant = self.deviceTenant?.id
            let challenge = try await self.auth.passkeyChallenge(tenant: tenant)
            // Nil means the learner closed the sheet: not an error worth showing.
            guard let assertion = try await perform(challenge) else { return }
            try await self.auth.finishPasskey(challenge, assertion, tenant: tenant)
            self.state = .signedIn(try await self.auth.me())
        }
    }

    /// Ask for a reset link. True once asked (the answer is the same whether or not the
    /// address has an account, so there's nothing more to report).
    func requestPasswordReset(email: String, tenant: String) async -> Bool {
        var sent = false
        await run {
            try await self.auth.requestPasswordReset(email: email, tenant: tenant)
            sent = true
        }
        return sent
    }

    func signIn(email: String, password: String, tenant: String) async {
        await run {
            switch try await self.auth.signIn(email: email, password: password, tenant: tenant.isEmpty ? nil : tenant) {
            case .needsMFA(let challenge): self.state = .needsMFA(challenge: challenge)
            default: self.state = .signedIn(try await self.auth.me())
            }
        }
    }

    /// A device enrolled in MDM with forgeTenantNumber set: become that organization's
    /// shared device without anyone typing the Tenant ID. A changed number re-points it.
    func applyManagedTenant() async {
        guard let number = ManagedConfig.tenantNumber, number != deviceTenant?.number else { return }
        await setUpDevice(number: number)
    }

    /// Shared iPad: find the organization by its 6-digit Tenant ID and remember it.
    func setUpDevice(number: String) async {
        await run {
            let found = try await self.auth.api.lookupTenant(number: number)
            self.deviceTenant = DeviceTenant(id: found.id, name: found.name, number: number.filter(\.isNumber))
        }
    }

    /// Shared iPad: username and PIN in the device's organization.
    func signIn(username: String, pin: String) async {
        guard let tenant = deviceTenant else { return }
        await run {
            try await self.auth.signIn(username: username, pin: pin, tenant: tenant.id)
            self.state = .signedIn(try await self.auth.me())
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

    /// Apple gave this install a push token: tell the server who it belongs to.
    func setPushToken(_ token: String) async {
        pushToken = token
        await registerPush()
    }

    private func registerPush() async {
        guard case .signedIn = state, let pushToken, let bundle = Bundle.main.bundleIdentifier else { return }
        // Best effort: a missed registration only means no notifications until next launch.
        try? await learn.registerPush(token: pushToken, bundleId: bundle)
    }

    /// The profile picture changed (Account): show it everywhere without asking the
    /// server for the whole profile again.
    func updateAvatar(_ avatar: AvatarState) {
        guard case .signedIn(var me) = state else { return }
        me.member.avatar = avatar.avatar
        me.avatarUrl = avatar.avatarUrl
        state = .signedIn(me)
    }

    func signOut() async {
        leaveClass()
        // The next person on a shared iPad mustn't get this person's notifications.
        if let pushToken { try? await learn.unregisterPush(token: pushToken) }
        // Send what's queued while this person's session still works. If the iPad is
        // offline the rest stays in *their* outbox (it is keyed by member, so the next
        // person can't send it) and goes out the next time they sign in. The old code
        // deleted the whole library here, which silently lost offline work.
        await syncOutbox()
        if deviceTenant != nil { await library.forgetMember() }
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

/// The organization a shared iPad is set up for.
struct DeviceTenant: Codable, Equatable {
    var id: String
    var name: String
    var number: String

    private static let key = "forgeDeviceTenant"

    static var saved: DeviceTenant? {
        UserDefaults.standard.data(forKey: key).flatMap { try? JSONDecoder().decode(DeviceTenant.self, from: $0) }
    }

    static func save(_ value: DeviceTenant?) {
        if let value, let data = try? JSONEncoder().encode(value) {
            UserDefaults.standard.set(data, forKey: key)
        } else {
            UserDefaults.standard.removeObject(forKey: key)
        }
    }
}

/// Managed app configuration pushed by an MDM (Jamf, Intune, Apple Business Essentials…).
/// Keys are documented in docs/apple-mdm.md.
enum ManagedConfig {
    private static var values: [String: Any] {
        UserDefaults.standard.dictionary(forKey: "com.apple.configuration.managed") ?? [:]
    }

    /// The 6-digit Tenant ID that makes this a shared device for one organization.
    static var tenantNumber: String? {
        let raw = (values["forgeTenantNumber"] as? String) ?? (values["forgeTenantNumber"] as? Int).map(String.init)
        let digits = raw?.filter(\.isNumber) ?? ""
        return digits.count == 6 ? digits : nil
    }

    /// Another Forge API, for a private deployment. HTTPS only.
    static var apiBase: String? {
        guard let value = values["forgeAPI"] as? String, value.hasPrefix("https://"), URL(string: value) != nil else { return nil }
        return value
    }
}
