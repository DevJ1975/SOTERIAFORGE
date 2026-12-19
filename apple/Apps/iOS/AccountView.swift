import SwiftUI
import AuthenticationServices
import ForgeAPI
import ForgeAuth
import ForgeBrand
import ForgeLearn

/// Account: who is signed in, their profile picture, Face ID sign-in (passkeys), sign
/// out, the privacy policy, and asking for the account to be deleted. Certificates and
/// badges are on My progress.
struct AccountView: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme
    let me: Me

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    HStack(spacing: BrandMetric.space4) {
                        AvatarImage(me: me, size: 64)
                        VStack(alignment: .leading, spacing: 2) {
                            Text(me.member.displayName ?? me.member.username ?? "You")
                                .font(BrandFont.sectionTitle)
                                .foregroundStyle(theme.ink)
                            if let email = me.member.email {
                                Text(email).font(BrandFont.small).foregroundStyle(theme.ink2)
                            }
                            if let tenant = me.tenant?.name {
                                Text(tenant).font(BrandFont.small).foregroundStyle(theme.muted)
                            }
                        }
                    }
                    .padding(.vertical, BrandMetric.space2)
                }

                AvatarSection(me: me)

                // A shared iPad is used by many people: personal passkeys don't belong on it.
                if app.deviceTenant == nil {
                    PasskeySection()
                }

                // One row per link: in a Form, two links side by side become a single
                // row that VoiceOver reads (and taps) as one.
                Section {
                    Link("Privacy policy", destination: ForgePages.url("privacy", webOrigin: app.webOrigin))
                    Link("Terms of use", destination: ForgePages.url("terms", webOrigin: app.webOrigin))
                }

                DeleteAccountSection(me: me)

                Section {
                    Button("Sign out", role: .destructive) {
                        Task { await app.signOut() }
                    }
                } footer: {
                    if app.deviceTenant != nil {
                        Text("This iPad is shared by \(app.deviceTenant?.name ?? "your organization"). Sign out when you're done so the next person starts fresh.")
                    }
                }
            }
            .scrollContentBackground(.hidden)
            .background(theme.cream.ignoresSafeArea())
            .navigationTitle("Account")
        }
    }
}

/// "Delete my account". App Review guideline 5.1.1(v) asks apps with accounts to let
/// people start deleting theirs from inside the app.
///
/// A Forge account belongs to the learner's employer: the company created it, and its
/// training records are the company's compliance record. So the app doesn't delete
/// anything itself. It opens a support ticket, which lands with the company's Forge
/// admins (the same people who answer every other ticket), and they carry it out with
/// the data-erasure tools on their side. The learner gets the ticket number to follow.
private struct DeleteAccountSection: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme
    let me: Me

    @State private var confirming = false
    @State private var sending = false
    /// The ticket number once the request went through.
    @State private var sentAs: String?
    @State private var error: String?

    var body: some View {
        Section {
            if let sentAs {
                Label("Request \(sentAs) sent. You'll find the answer in Help & support.", systemImage: "checkmark.circle")
                    .foregroundStyle(theme.ink2)
            } else if confirming {
                // The question is asked right here in the list, not in an alert. On
                // iPad neither an alert nor a confirmation dialog would show from this
                // Form (the UI tests caught it), and inline it reads the same on every
                // device and stays on screen while the learner thinks it over.
                Text("Ask to delete your Forge account?")
                    .font(BrandFont.sectionTitle)
                    .foregroundStyle(theme.ink)
                Text("Once it's deleted you can't sign in or see your certificates here. Download any you need from My progress first.")
                    .font(BrandFont.small)
                    .foregroundStyle(theme.ink2)
                Button("Send request", role: .destructive) { Task { await send() } }
                    .disabled(sending)
                Button("Cancel") { confirming = false }
                    .disabled(sending)
            } else {
                Button("Delete my account", role: .destructive) { confirming = true }
            }
            if let error {
                Text(error).font(BrandFont.small).foregroundStyle(theme.danger)
            }
        } footer: {
            Text("Your company's Forge admin deletes the account and confirms it with you. Some training records may have to be kept by law.")
        }
    }

    private func send() async {
        sending = true
        defer { sending = false }
        let who = [me.member.displayName, me.member.email, me.member.username].compactMap { $0 }.joined(separator: ", ")
        do {
            let ticket = try await app.learn.openTicket(
                subject: "Please delete my Forge account",
                body: "Please delete my Forge account (\(who)) and tell me when it's done. Sent from Account in the Forge Immersive app.",
                category: "other",
                priority: "normal"
            )
            sentAs = ticket.number
            error = nil
        } catch {
            self.error = isOffline(error)
                ? "You're offline. Try again when you have a connection."
                : error.localizedDescription
        }
    }
}

/// Face ID / Touch ID sign-in: the passkeys on this account, and adding one for this
/// device. The same passkeys work on the Forge website.
private struct PasskeySection: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme
    @Environment(\.authorizationController) private var authorizationController

    @State private var status: PasskeyStatus?
    @State private var askingPassword = false
    @State private var password = ""
    @State private var working = false
    @State private var error: String?

    var body: some View {
        Section {
            if let status {
                ForEach(status.passkeys) { key in
                    HStack {
                        Image(systemName: key.synced ? "key.icloud" : "key")
                            .foregroundStyle(theme.ember)
                        VStack(alignment: .leading) {
                            Text(key.name).foregroundStyle(theme.ink)
                            Text(key.synced ? "Synced with iCloud Keychain" : "This device only")
                                .font(BrandFont.caption)
                                .foregroundStyle(theme.muted)
                        }
                    }
                    .swipeActions {
                        Button("Remove", role: .destructive) { Task { await remove(key) } }
                    }
                }
                if status.canAdd {
                    Button {
                        if status.needsPassword { askingPassword = true } else { Task { await add(password: nil) } }
                    } label: {
                        Label("Add Face ID sign-in", systemImage: "faceid")
                    }
                    .disabled(working)
                } else if !status.reason.isEmpty {
                    Text(status.reason).font(BrandFont.small).foregroundStyle(theme.muted)
                }
            } else if error == nil {
                ProgressView()
            }
            if let error {
                Text(error).font(BrandFont.small).foregroundStyle(theme.danger)
            }
        } header: {
            Text("Face ID sign-in")
        } footer: {
            Text("Sign in with your face or fingerprint instead of a code or password. Works here and on the Forge website.")
        }
        .task { await load() }
        .alert("Confirm your password", isPresented: $askingPassword) {
            SecureField("Password", text: $password)
            Button("Continue") { Task { await add(password: password) } }
            Button("Cancel", role: .cancel) { password = "" }
        } message: {
            Text("So nobody else can add a passkey to your account.")
        }
    }

    private func load() async {
        do {
            status = try await app.auth.passkeyStatus()
            error = nil
        } catch {
            self.error = error.localizedDescription
        }
    }

    private func add(password: String?) async {
        working = true
        defer {
            working = false
            self.password = ""
        }
        do {
            let challenge = try await app.auth.passkeyRegistrationChallenge(password: password)
            let provider = ASAuthorizationPlatformPublicKeyCredentialProvider(relyingPartyIdentifier: challenge.relyingParty)
            let request = provider.createCredentialRegistrationRequest(
                challenge: challenge.challenge,
                name: challenge.userName,
                userID: challenge.userID
            )
            let result = try await authorizationController.performRequest(request)
            guard case .passkeyRegistration(let made) = result, let attestation = made.rawAttestationObject else { return }
            let registration = PasskeyRegistration(
                credentialID: made.credentialID,
                clientDataJSON: made.rawClientDataJSON,
                attestationObject: attestation
            )
            try await app.auth.finishPasskeyRegistration(challenge, registration, name: UIDevice.current.name)
            await load()
        } catch let failure as ASAuthorizationError where failure.code == .canceled {
            // Closed the sheet: nothing to report.
        } catch {
            self.error = error.localizedDescription
        }
    }

    private func remove(_ key: PasskeyStatus.Passkey) async {
        do {
            try await app.auth.removePasskey(id: key.id)
            await load()
        } catch {
            self.error = error.localizedDescription
        }
    }
}
