import SwiftUI
import AuthenticationServices
import ForgeAPI
import ForgeAuth
import ForgeBrand

/// Every way into the app, matching the website's sign-in page:
///
/// - Face ID / Touch ID with a passkey (made on the website, synced by iCloud Keychain).
/// - Work email and a 6-digit code (no password needed, works for most learners).
/// - Email and password, for people who set one. Needs their organization, because an
///   email address is only unique inside one organization.
/// - Username and PIN on a shared iPad that was set up for one organization.
///
/// Company sign-in (Entra, Google, Okta) is not on the server yet; when it lands it
/// becomes one more button here.
struct SignInFlow: View {
    @Environment(AppModel.self) private var model

    /// Which form the personal-device screen shows.
    enum Method: Hashable { case emailCode, password, forgotPassword }

    @State private var method: Method = .emailCode
    @State private var settingUpDevice = false

    var body: some View {
        switch model.state {
        case .codeSent(let sentTo):
            CodeEntryScreen(email: sentTo)
        case .choosingTenant(let ticket, let tenants):
            SignInScreen(title: "Choose your organization", subtitle: "Your email is used at more than one.") {
                ForEach(tenants) { choice in
                    Button(choice.name) { Task { await model.choose(ticket: ticket, tenant: choice.id) } }
                        .buttonStyle(.forgeSecondary)
                        .frame(maxWidth: .infinity)
                }
                SignInError()
                BackToStart()
            }
        case .needsMFA(let challenge):
            MFAScreen(challenge: challenge)
        default:
            if settingUpDevice {
                DeviceSetupScreen(done: { settingUpDevice = false })
            } else if let device = model.deviceTenant {
                PinSignInScreen(device: device, setUpAnother: { settingUpDevice = true })
            } else {
                PersonalSignInScreen(method: $method, setUpSharedDevice: {
                    model.error = nil
                    settingUpDevice = true
                })
            }
        }
    }
}

/// A personal iPhone or iPad: passkey first (one tap when the learner has one), then
/// email code or password.
private struct PersonalSignInScreen: View {
    @Environment(AppModel.self) private var model
    @Environment(\.forgeTheme) private var theme
    @Binding var method: SignInFlow.Method
    let setUpSharedDevice: () -> Void

    @State private var email = ""
    @State private var password = ""
    @State private var tenant = ""
    @State private var resetSent = false

    var body: some View {
        SignInScreen(title: title, subtitle: subtitle) {
            if method != .forgotPassword {
                PasskeyButton()
                OrDivider()
            }
            TextField("Work email", text: $email)
                .accessibilityIdentifier("signin.email")
                .keyboardType(.emailAddress)
                .textContentType(.username)
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled()
                .forgeField()
            switch method {
            case .emailCode:
                Button("Email me a code") { Task { await model.sendCode(email: email) } }
                    .buttonStyle(.forgePrimary)
                    .disabled(model.busy || !email.contains("@"))
                    .keyboardShortcut(.defaultAction)
                Button("Use my password instead") { switchTo(.password) }
                    .font(BrandFont.small)
            case .password:
                SecureField("Password", text: $password)
                    .textContentType(.password)
                    .forgeField()
                    .onSubmit(signInWithPassword)
                TenantField(tenant: $tenant)
                Button("Sign in", action: signInWithPassword)
                    .buttonStyle(.forgePrimary)
                    .disabled(model.busy || !email.contains("@") || password.isEmpty || tenant.isEmpty)
                    .keyboardShortcut(.defaultAction)
                HStack {
                    Button("Email me a code instead") { switchTo(.emailCode) }
                    Spacer()
                    Button("Forgot password?") { switchTo(.forgotPassword) }
                }
                .font(BrandFont.small)
            case .forgotPassword:
                TenantField(tenant: $tenant)
                if resetSent {
                    Label("If that email has a Forge account, a reset link is on its way. Open it on any device to choose a new password.", systemImage: "envelope.badge")
                        .font(BrandFont.body)
                        .foregroundStyle(theme.ink2)
                } else {
                    Button("Email me a reset link") {
                        Task { resetSent = await model.requestPasswordReset(email: email, tenant: tenant) }
                    }
                    .buttonStyle(.forgePrimary)
                    .disabled(model.busy || !email.contains("@") || tenant.isEmpty)
                }
                Button("Back to sign in") { switchTo(.password) }
                    .font(BrandFont.small)
            }
            SignInError()
            // Shared-device mode is for iPads that stay at a site (a break room, a training
            // cart). A phone is personal, so the link would only confuse people there.
            // An MDM-managed phone can still be put in shared mode with the managed config.
            if UIDevice.current.userInterfaceIdiom == .pad {
                Divider().padding(.vertical, BrandMetric.space1)
                Button("Set up a shared iPad", action: setUpSharedDevice)
                    .font(BrandFont.small)
            }
        }
        .onAppear { if tenant.isEmpty { tenant = model.lastTenant } }
    }

    private var title: String {
        method == .forgotPassword ? "Reset your password" : "Sign in"
    }

    private var subtitle: String {
        switch method {
        case .emailCode: "Use your work email. We'll send you a code."
        case .password: "Use the email and password you set on Forge."
        case .forgotPassword: "We'll email you a link to choose a new one."
        }
    }

    private func switchTo(_ next: SignInFlow.Method) {
        model.error = nil
        resetSent = false
        method = next
    }

    private func signInWithPassword() {
        guard !password.isEmpty, !tenant.isEmpty else { return }
        Task {
            await model.signIn(email: email, password: password, tenant: tenant.lowercased())
            password = ""
        }
    }
}

/// The organization box for password sign-in: the first part of the learner's Forge web
/// address, shown with the rest of it so people recognise it.
private struct TenantField: View {
    @Environment(\.forgeTheme) private var theme
    @Binding var tenant: String

    var body: some View {
        HStack(spacing: 0) {
            TextField("your-company", text: $tenant)
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled()
                .textContentType(.organizationName)
            Text(".soteriaforge.online")
                .font(BrandFont.small)
                .foregroundStyle(theme.muted)
                .lineLimit(1)
                .layoutPriority(1)
        }
        .forgeField()
        .accessibilityElement(children: .combine)
        .accessibilityLabel("Your organization's Forge site")
    }
}

/// "Sign in with Face ID". Uses whichever passkey this Apple account has for Forge; on a
/// shared iPad the server only accepts one from the iPad's organization.
struct PasskeyButton: View {
    @Environment(AppModel.self) private var model
    @Environment(\.authorizationController) private var authorizationController

    var body: some View {
        Button {
            Task { await model.signInWithPasskey(perform) }
        } label: {
            Label("Sign in with Face ID or Touch ID", systemImage: "faceid")
                .frame(maxWidth: .infinity)
        }
        .buttonStyle(.forgeSecondary)
        .disabled(model.busy)
    }

    /// Show Apple's passkey sheet for this challenge. Nil when the learner cancels.
    @MainActor
    private func perform(_ challenge: PasskeyChallenge) async throws -> PasskeyAssertion? {
        let provider = ASAuthorizationPlatformPublicKeyCredentialProvider(relyingPartyIdentifier: challenge.relyingParty)
        let request = provider.createCredentialAssertionRequest(challenge: challenge.challenge)
        do {
            let result = try await authorizationController.performRequest(request)
            guard case .passkeyAssertion(let assertion) = result else { return nil }
            return PasskeyAssertion(
                credentialID: assertion.credentialID,
                clientDataJSON: assertion.rawClientDataJSON,
                authenticatorData: assertion.rawAuthenticatorData,
                signature: assertion.signature,
                userID: assertion.userID
            )
        } catch let error as ASAuthorizationError where error.code == .canceled {
            return nil
        } catch let error as ASAuthorizationError where error.code == .failed || error.code == .notHandled {
            // Usually "no passkey for this site on this device yet".
            throw APIError(status: 0, message: "No Forge passkey on this device yet. Sign in another way, then add one from Account.")
        }
    }
}

private struct OrDivider: View {
    @Environment(\.forgeTheme) private var theme

    var body: some View {
        HStack {
            Rectangle().fill(theme.line).frame(height: 1)
            Text("or").font(BrandFont.caption).foregroundStyle(theme.muted)
            Rectangle().fill(theme.line).frame(height: 1)
        }
        .accessibilityHidden(true)
    }
}

/// The 6-digit code from the sign-in email.
private struct CodeEntryScreen: View {
    @Environment(AppModel.self) private var model
    let email: String
    @State private var code = ""

    var body: some View {
        SignInScreen(title: "Check your email", subtitle: "We emailed a 6-digit code to \(email).") {
            TextField("6-digit code", text: $code)
                .accessibilityIdentifier("signin.code")
                .keyboardType(.numberPad)
                .textContentType(.oneTimeCode)
                .font(BrandFont.score(28))
                .multilineTextAlignment(.center)
                .forgeField()
                .onChange(of: code) { _, value in
                    // iOS fills the code from the email; sign in as soon as it's all there.
                    if value.westernDigits.count == 6 && !model.busy { submit() }
                }
            Button("Sign in", action: submit)
                .buttonStyle(.forgePrimary)
                .disabled(model.busy || code.westernDigits.count < 6)
                .keyboardShortcut(.defaultAction)
            SignInError()
            HStack {
                Button("Send a new code") { Task { await model.sendCode(email: email) } }
                Spacer()
                BackToStart()
            }
            .font(BrandFont.small)
        }
    }

    private func submit() {
        Task { await model.verifyCode(email: email, code: code) }
    }
}

/// The authenticator app code, for people who turned on two-step sign-in.
private struct MFAScreen: View {
    @Environment(AppModel.self) private var model
    let challenge: String
    @State private var code = ""

    var body: some View {
        SignInScreen(title: "Two-step sign-in", subtitle: "Enter the 6-digit code from your authenticator app, or one of your recovery codes.") {
            TextField("Code", text: $code)
                .textContentType(.oneTimeCode)
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled()
                .font(BrandFont.score(24))
                .multilineTextAlignment(.center)
                .forgeField()
            Button("Verify") { Task { await model.verifyMFA(challenge: challenge, code: code) } }
                .buttonStyle(.forgePrimary)
                .disabled(model.busy || code.count < 6)
                .keyboardShortcut(.defaultAction)
            SignInError()
            BackToStart().font(BrandFont.small)
        }
    }
}

/// Once per shared iPad: the organization's 6-digit Tenant ID (shown in Forge admin).
private struct DeviceSetupScreen: View {
    @Environment(AppModel.self) private var model
    let done: () -> Void
    @State private var number = ""

    var body: some View {
        SignInScreen(title: "Set up a shared iPad", subtitle: "Enter your organization's 6-digit Tenant ID. Your Forge admin can find it in Settings.") {
            TextField("Tenant ID", text: $number)
                .accessibilityIdentifier("device.tenantId")
                .keyboardType(.numberPad)
                .font(BrandFont.score(28))
                .multilineTextAlignment(.center)
                .forgeField()
            Button("Continue") {
                Task {
                    await model.setUpDevice(number: number)
                    if model.deviceTenant != nil { done() }
                }
            }
            .buttonStyle(.forgePrimary)
            .disabled(model.busy || DeviceTenant.normalizedNumber(number) == nil)
            SignInError()
            Button("Cancel") {
                model.error = nil
                done()
            }
            .font(BrandFont.small)
        }
    }
}

/// A shared iPad: username and PIN in the iPad's organization (or a passkey from it).
private struct PinSignInScreen: View {
    @Environment(AppModel.self) private var model
    let device: DeviceTenant
    let setUpAnother: () -> Void
    @State private var username = ""
    @State private var pin = ""

    var body: some View {
        SignInScreen(title: "Sign in", subtitle: "\(device.name). Use your username and PIN.") {
            TextField("Username", text: $username)
                .accessibilityIdentifier("pin.username")
                .textContentType(.username)
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled()
                .forgeField()
            SecureField("PIN", text: $pin)
                .accessibilityIdentifier("pin.pin")
                .keyboardType(.numberPad)
                .textContentType(.password)
                .forgeField()
                .onSubmit(submit)
            Button("Sign in", action: submit)
                .buttonStyle(.forgePrimary)
                .disabled(model.busy || username.isEmpty || pin.westernDigits.count < 4)
                .keyboardShortcut(.defaultAction)
            SignInError()
            Menu("Not your organization?") {
                Button("Use a work email instead") { model.deviceTenant = nil }
                Button("Set up for another organization") {
                    model.error = nil
                    setUpAnother()
                }
            }
            .font(BrandFont.small)
        }
    }

    private func submit() {
        guard !username.isEmpty, pin.westernDigits.count >= 4 else { return }
        Task {
            await model.signIn(username: username, pin: pin)
            // A PIN never stays on screen for the next person in line.
            pin = ""
        }
    }
}

private struct SignInError: View {
    @Environment(AppModel.self) private var model
    @Environment(\.forgeTheme) private var theme

    var body: some View {
        if let error = model.error {
            Text(error)
                .font(BrandFont.small)
                .foregroundStyle(theme.danger)
                .accessibilityAddTraits(.isStaticText)
        }
    }
}

/// From a later step (code, MFA, organization choice) back to the first screen.
private struct BackToStart: View {
    @Environment(AppModel.self) private var model

    var body: some View {
        Button("Start over") {
            model.error = nil
            model.state = .signedOut
        }
    }
}
