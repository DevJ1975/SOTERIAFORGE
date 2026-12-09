import SwiftUI
import ForgeBrand

/// The Mac app: presenter and studio. Two windows: the instructor view
/// on the Mac, and the student view, which goes to the TV or projector (HDMI or AirPlay).
@main
struct ForgeImmersiveMacApp: App {
    @State private var model = AppModel()
    @State private var presenter = PresenterModel()

    var body: some Scene {
        WindowGroup("Forge Immersive") {
            StaffRootView()
                .environment(model)
                .environment(presenter)
                .forgeTheme(model.theme)
                .frame(minWidth: 980, minHeight: 620)
                .introSplash()
                .task { await model.restore() }
        }
        Window(StudentScreen.title, id: StudentScreen.windowId) {
            StudentScreenView(tenant: model.me?.tenant?.id)
                .environment(presenter)
                .forgeTheme(model.theme)
                .frame(minWidth: 640, minHeight: 360)
        }
        .defaultSize(width: 1280, height: 720)
        Window(DraftPreviewWindow.title, id: DraftPreviewWindow.id) {
            DraftPreviewRoot()
                .environment(model)
                .forgeTheme(model.theme)
                .frame(minWidth: 900, minHeight: 560)
        }
        .defaultSize(width: 1200, height: 720)
        Window(StudioWindow.title, id: StudioWindow.id) {
            StudioRoot()
                .environment(model)
                .forgeTheme(model.theme)
                .frame(minWidth: 1180, minHeight: 680)
        }
        .defaultSize(width: 1440, height: 860)
        .keyboardShortcut("e", modifiers: [.command, .shift])
    }
}

struct StaffRootView: View {
    @Environment(AppModel.self) private var model
    @State private var email = ""
    @State private var password = ""
    @State private var tenant = ""
    @State private var code = ""

    var body: some View {
        switch model.state {
        case .signedIn(let me):
            PresenterRootView(me: me)
        case .needsMFA(let challenge):
            SignInScreen(title: "Two-step sign-in", subtitle: "Enter the code from your authenticator app.") {
                TextField("6-digit code", text: $code)
                    .textFieldStyle(.plain)
                    .forgeField()
                Button("Verify") { Task { await model.verifyMFA(challenge: challenge, code: code) } }
                    .buttonStyle(.forgePrimary)
                    .keyboardShortcut(.defaultAction)
                    .disabled(model.busy || code.isEmpty)
                errorText
            }
        default:
            SignInScreen(title: "Sign in to present", subtitle: "Instructors and admins sign in with their Forge account.") {
                TextField("Organization ID", text: $tenant)
                    .textFieldStyle(.plain)
                    .forgeField()
                TextField("Work email", text: $email)
                    .textFieldStyle(.plain)
                    .forgeField()
                SecureField("Password", text: $password)
                    .textFieldStyle(.plain)
                    .forgeField()
                Button("Sign in") { Task { await model.signIn(email: email, password: password, tenant: tenant) } }
                    .buttonStyle(.forgePrimary)
                    .keyboardShortcut(.defaultAction)
                    .disabled(model.busy || email.isEmpty || password.isEmpty)
                errorText
            }
        }
    }

    @ViewBuilder private var errorText: some View {
        if let error = model.error {
            Text(error).font(BrandFont.small).foregroundStyle(model.theme.danger)
        }
    }
}
