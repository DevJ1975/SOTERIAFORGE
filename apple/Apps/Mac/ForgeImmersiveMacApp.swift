import SwiftUI

/// The Mac app: studio and presenter. Phase 0: staff sign-in and the core check.
/// Phase 2 adds the instructor window and the student view for the TV or projector.
@main
struct ForgeImmersiveMacApp: App {
    @State private var model = AppModel()

    var body: some Scene {
        WindowGroup("Forge Immersive") {
            StaffRootView()
                .environment(model)
                .frame(minWidth: 720, minHeight: 480)
                .task { await model.restore() }
        }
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
            SignedInView(
                name: me.member.displayName ?? me.member.email ?? "Signed in",
                role: me.member.role,
                organization: me.tenant?.name ?? "Platform"
            )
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
