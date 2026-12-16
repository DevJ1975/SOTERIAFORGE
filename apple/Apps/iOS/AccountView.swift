import SwiftUI
import AuthenticationServices
import ForgeAPI
import ForgeAuth
import ForgeBrand

/// Account: who is signed in, Face ID sign-in (passkeys), and sign out.
///
/// The profile picture, certificates and badges join this screen in a later phase; the
/// web app's Profile page (apps/learner/src/app/pages/profile.component.ts) is the model.
struct AccountView: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme
    let me: Me

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    HStack(spacing: BrandMetric.space4) {
                        Image(systemName: "person.crop.circle.fill")
                            .font(.system(size: 52))
                            .foregroundStyle(theme.ember)
                            .accessibilityHidden(true)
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

                // A shared iPad is used by many people: personal passkeys don't belong on it.
                if app.deviceTenant == nil {
                    PasskeySection()
                }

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
