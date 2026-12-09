import SwiftUI

/// The Mac app: presenter (and, from phase 6, studio). Two windows: the instructor view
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
                .frame(minWidth: 980, minHeight: 620)
                .task { await model.restore() }
        }
        Window(StudentScreen.title, id: StudentScreen.windowId) {
            StudentScreenView(tenant: model.me?.tenant?.id)
                .environment(presenter)
                .frame(minWidth: 640, minHeight: 360)
        }
        .defaultSize(width: 1280, height: 720)
        Window(DraftPreviewWindow.title, id: DraftPreviewWindow.id) {
            DraftPreviewRoot()
                .environment(model)
                .frame(minWidth: 900, minHeight: 560)
        }
        .defaultSize(width: 1200, height: 720)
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
            Form {
                Text("Enter the code from your authenticator app.")
                TextField("6-digit code", text: $code)
                Button("Verify") { Task { await model.verifyMFA(challenge: challenge, code: code) } }
                    .keyboardShortcut(.defaultAction)
                    .disabled(model.busy || code.isEmpty)
                errorText
            }
            .padding(32)
            .frame(maxWidth: 420)
        default:
            Form {
                Text("Sign in to Forge Immersive").font(.title2)
                TextField("Organization ID", text: $tenant)
                TextField("Work email", text: $email)
                SecureField("Password", text: $password)
                Button("Sign in") { Task { await model.signIn(email: email, password: password, tenant: tenant) } }
                    .keyboardShortcut(.defaultAction)
                    .disabled(model.busy || email.isEmpty || password.isEmpty)
                errorText
            }
            .padding(32)
            .frame(maxWidth: 420)
        }
    }

    @ViewBuilder private var errorText: some View {
        if let error = model.error {
            Text(error).foregroundStyle(.red)
        }
    }
}
