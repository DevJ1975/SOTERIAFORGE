import SwiftUI
import ForgeAPI
import ForgeBrand
import ForgeLearn
import ForgeLive

/// The iPhone and iPad learner app: work-email sign-in (or username and PIN on a shared
/// iPad), then My training (lessons on your own, offline too) and Join a class.
@main
struct ForgeImmersiveApp: App {
    @UIApplicationDelegateAdaptor(PushDelegate.self) private var push
    @State private var model = AppModel()
    @State private var pendingLink: URL?

    var body: some Scene {
        WindowGroup {
            LearnerRootView(pendingLink: $pendingLink)
                .environment(model)
                .forgeTheme(model.theme)
                .introSplash()
                .task {
                    push.model = model
                    await model.applyManagedTenant()
                    await model.restore()
                }
                .onOpenURL { url in
                    if let link = AppLink(url) { model.openedLink = link }
                }
                .onChange(of: model.openedLink) { _, link in
                    // A class to join goes to Join a class; training stays on My training.
                    if case .join(let url) = link {
                        pendingLink = url
                        model.openedLink = nil
                    }
                }
                .onChange(of: model.me?.member.uid) { _, id in
                    if id != nil { Task { await PushDelegate.requestPermission() } }
                }
        }
    }
}

struct LearnerRootView: View {
    @Environment(AppModel.self) private var model
    @Binding var pendingLink: URL?
    @State private var email = ""
    @State private var code = ""
    @State private var username = ""
    @State private var pin = ""
    @State private var number = ""
    @State private var settingUpDevice = false

    var body: some View {
        switch model.state {
        case .signedIn(let me):
            LearnerTabs(me: me, pendingLink: $pendingLink)
        case .codeSent(let sentTo):
            SignInScreen(title: "Check your email", subtitle: "We emailed a 6-digit code to \(sentTo).") {
                TextField("6-digit code", text: $code)
                    .keyboardType(.numberPad)
                    .textContentType(.oneTimeCode)
                    .font(BrandFont.score(28))
                    .multilineTextAlignment(.center)
                    .forgeField()
                Button("Sign in") { Task { await model.verifyCode(email: sentTo, code: code) } }
                    .buttonStyle(.forgePrimary)
                    .disabled(model.busy || code.count < 6)
                errorText
            }
        case .choosingTenant(let ticket, let tenants):
            SignInScreen(title: "Choose your organization", subtitle: "Your email is used at more than one.") {
                ForEach(tenants) { choice in
                    Button(choice.name) { Task { await model.choose(ticket: ticket, tenant: choice.id) } }
                        .buttonStyle(.forgeSecondary)
                        .frame(maxWidth: .infinity)
                }
                errorText
            }
        default:
            if settingUpDevice {
                deviceSetup
            } else if let device = model.deviceTenant {
                pinSignIn(device)
            } else {
                emailSignIn
            }
        }
    }

    private var emailSignIn: some View {
        SignInScreen(title: "Sign in", subtitle: "Use your work email. We'll send you a code.") {
            TextField("Work email", text: $email)
                .keyboardType(.emailAddress)
                .textContentType(.emailAddress)
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled()
                .forgeField()
            Button("Email me a code") { Task { await model.sendCode(email: email) } }
                .buttonStyle(.forgePrimary)
                .disabled(model.busy || !email.contains("@"))
            errorText
            Button("Set up a shared iPad") {
                model.error = nil
                settingUpDevice = true
            }
            .font(BrandFont.small)
        }
    }

    /// Once per device: the organization's 6-digit Tenant ID (shown in Forge admin).
    private var deviceSetup: some View {
        SignInScreen(title: "Set up a shared iPad", subtitle: "Enter your organization's 6-digit Tenant ID. Your Forge admin can find it in Settings.") {
            TextField("Tenant ID", text: $number)
                .keyboardType(.numberPad)
                .font(BrandFont.score(28))
                .multilineTextAlignment(.center)
                .forgeField()
            Button("Continue") {
                Task {
                    await model.setUpDevice(number: number)
                    if model.deviceTenant != nil { settingUpDevice = false }
                }
            }
            .buttonStyle(.forgePrimary)
            .disabled(model.busy || number.filter(\.isNumber).count != 6)
            errorText
            Button("Cancel") {
                model.error = nil
                settingUpDevice = false
            }
            .font(BrandFont.small)
        }
    }

    private func pinSignIn(_ device: DeviceTenant) -> some View {
        SignInScreen(title: "Sign in", subtitle: "\(device.name). Use your username and PIN.") {
            TextField("Username", text: $username)
                .textContentType(.username)
                .textInputAutocapitalization(.never)
                .autocorrectionDisabled()
                .forgeField()
            SecureField("PIN", text: $pin)
                .keyboardType(.numberPad)
                .textContentType(.password)
                .forgeField()
            Button("Sign in") {
                Task {
                    await model.signIn(username: username, pin: pin)
                    pin = ""
                }
            }
            .buttonStyle(.forgePrimary)
            .disabled(model.busy || username.isEmpty || pin.count < 4)
            errorText
            Menu("Not your organization?") {
                Button("Use a work email instead") { model.deviceTenant = nil }
                Button("Set up for another organization") {
                    model.error = nil
                    settingUpDevice = true
                }
            }
            .font(BrandFont.small)
        }
    }

    @ViewBuilder private var errorText: some View {
        if let error = model.error {
            Text(error).font(BrandFont.small).foregroundStyle(model.theme.danger)
        }
    }
}

/// Signed in: My training and Join a class. A scanned join link switches to Join.
struct LearnerTabs: View {
    enum Tab: Hashable { case training, join }

    @Environment(AppModel.self) private var model
    let me: Me
    @Binding var pendingLink: URL?
    @State private var tab: Tab = .training

    var body: some View {
        TabView(selection: $tab) {
            TrainingListView()
                .tabItem { Label("My training", systemImage: "graduationcap") }
                .tag(Tab.training)
            LearnerHomeView(me: me, pendingLink: $pendingLink)
                .tabItem { Label("Join a class", systemImage: "dot.radiowaves.left.and.right") }
                .tag(Tab.join)
        }
        .onChange(of: pendingLink, initial: true) { _, link in
            if link != nil { tab = .join }
        }
        .onChange(of: model.openedLink, initial: true) { _, link in
            if case .training = link {
                tab = .training
                model.openedLink = nil
            }
        }
    }
}
