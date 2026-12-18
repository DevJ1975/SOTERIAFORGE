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
    var deviceTenant: DeviceTenant? = DeviceTenant.saved() {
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

    /// True when the app opened without reaching the server and is running on the saved
    /// profile. Cleared as soon as `me` gets through again.
    private(set) var openedOffline = false

    /// The live class this device is following (iPhone/iPad), if any.
    var liveSession: LiveSession?

    func leaveClass() {
        liveSession?.stop()
        liveSession = nil
    }

    let auth: Auth

    init() {
        // An MDM can point the app at a company's own Forge; a developer can set
        // `forgeAPI` in defaults. Everyone else gets production.
        let base = APIAddress.resolve(
            managed: ManagedConfig.current().apiBase,
            override: UserDefaults.standard.string(forKey: "forgeAPI")
        )
        #if DEBUG && os(iOS)
        if let stub = UITestServer.configuration() {
            // UI test runs (`-ForgeUITest`): canned answers, nothing kept between launches.
            let api = APIClient(baseURL: base, store: stub.tokens, session: stub.session)
            auth = Auth(api: api, store: stub.tokens, profiles: stub.profiles)
            assets = AssetStore(tenant: "none", api: LearnAPI(client: api))
            // Read again: the property's default ran before the test run wiped defaults.
            deviceTenant = DeviceTenant.saved()
            lastTenant = ""
            listenForSessionEnd()
            return
        }
        #endif
        let store = KeychainTokenStore()
        auth = Auth(api: APIClient(baseURL: base, store: store), store: store, profiles: KeychainProfileStore())
        assets = AssetStore(tenant: "none", api: LearnAPI(client: auth.api))
        listenForSessionEnd()
    }

    /// When the server refuses the refresh token mid-use, every screen would otherwise
    /// sit there showing "Please sign in again." on its own. Go to the sign-in screen
    /// once, and say why.
    private func listenForSessionEnd() {
        let api = auth.api
        Task {
            await api.onSessionEnded { [weak self] in
                await self?.sessionDidEnd()
            }
        }
    }

    private func sessionDidEnd() async {
        guard me != nil else { return }
        leaveClass()
        // Same tidy-up as signing out on a shared iPad, minus the server calls (the
        // session is already gone): the next person mustn't see this one's courses.
        if deviceTenant != nil { await library.forgetMember() }
        await auth.profiles.save(nil)
        state = .signedOut
        error = "Your session ended. Please sign in again. Anything you finished offline is still saved."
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

    /// On launch: carry on as whoever was signed in. With no connection the app opens on
    /// the saved profile (see `Auth.restore`) so offline lessons are still reachable.
    func restore() async {
        switch await auth.restore() {
        case .signedIn(let me):
            openedOffline = false
            state = .signedIn(me)
        case .offline(let me):
            openedOffline = true
            state = .signedIn(me)
        case .signedOut:
            break
        }
    }

    /// Back in the foreground after opening offline: check the session with the server
    /// now that there may be a signal. A refused session ends through `sessionDidEnd`.
    func confirmSessionIfOffline() async {
        guard openedOffline, me != nil else { return }
        guard let fresh = try? await auth.me() else { return }
        openedOffline = false
        state = .signedIn(fresh)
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
        let email = email.trimmingCharacters(in: .whitespacesAndNewlines)
        let tenant = tenant.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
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
        guard let number = ManagedConfig.current().tenantNumber, number != deviceTenant?.number else { return }
        await setUpDevice(number: number)
    }

    /// Shared iPad: find the organization by its 6-digit Tenant ID and remember it.
    func setUpDevice(number: String) async {
        guard let digits = DeviceTenant.normalizedNumber(number) else {
            error = "A Tenant ID is 6 digits. Your Forge admin can find it in Settings."
            return
        }
        await run {
            do {
                let found = try await self.auth.api.lookupTenant(number: digits)
                self.deviceTenant = DeviceTenant(id: found.id, name: found.name, number: digits)
            } catch let failure as APIError where failure.status == 404 {
                // The server's own 404 text is a generic "Not found."
                throw APIError(status: 404, message: "No organization has that Tenant ID. Check it with your Forge admin.")
            }
        }
    }

    /// Shared iPad: username and PIN in the device's organization.
    func signIn(username: String, pin: String) async {
        guard let tenant = deviceTenant else { return }
        // Usernames are stored lowercase without spaces, but people type "Pat.Lee " with
        // the autocorrect space still on the end.
        let name = username.trimmingCharacters(in: .whitespacesAndNewlines)
        await run {
            try await self.auth.signIn(username: name, pin: pin.westernDigits, tenant: tenant.id)
            self.state = .signedIn(try await self.auth.me())
        }
    }

    func verifyMFA(challenge: String, code: String) async {
        await run {
            // An authenticator code is all digits (maybe typed on an Arabic number pad);
            // a recovery code has letters and is sent as typed, minus any spaces.
            let typed = code.filter { !$0.isWhitespace }
            let digitsOnly = typed.allSatisfy { $0.wholeNumberValue != nil }
            try await self.auth.verifyMFA(challenge: challenge, code: digitsOnly ? typed.westernDigits : typed)
            self.state = .signedIn(try await self.auth.me())
        }
    }

    func sendCode(email: String) async {
        // The keyboard's autocomplete leaves a trailing space after the address.
        let email = email.trimmingCharacters(in: .whitespacesAndNewlines)
        await run {
            try await self.auth.startEmailCode(email: email)
            self.state = .codeSent(email: email)
        }
    }

    func verifyCode(email: String, code: String) async {
        await run {
            switch try await self.auth.verifyEmailCode(email: email, code: code.westernDigits) {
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
