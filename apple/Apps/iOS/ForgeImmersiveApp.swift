import SwiftUI

/// The iPhone and iPad learner app. Phase 0: work-email sign-in and the core check.
/// Shared-iPad PIN sign-in and live classes come in phases 2 and 5.
@main
struct ForgeImmersiveApp: App {
    @State private var model = AppModel()

    var body: some Scene {
        WindowGroup {
            LearnerRootView()
                .environment(model)
                .task { await model.restore() }
        }
    }
}

struct LearnerRootView: View {
    @Environment(AppModel.self) private var model
    @State private var email = ""
    @State private var code = ""

    var body: some View {
        switch model.state {
        case .signedIn(let me):
            SignedInView(
                name: me.member.displayName ?? "Signed in",
                role: me.member.role,
                organization: me.tenant?.name ?? ""
            )
        case .codeSent(let sentTo):
            Form {
                Text("We emailed a 6-digit code to \(sentTo).")
                TextField("Code", text: $code)
                    .keyboardType(.numberPad)
                    .textContentType(.oneTimeCode)
                Button("Sign in") { Task { await model.verifyCode(email: sentTo, code: code) } }
                    .disabled(model.busy || code.count < 6)
                errorText
            }
        case .choosingTenant(let ticket, let tenants):
            List(tenants) { choice in
                Button(choice.name) { Task { await model.choose(ticket: ticket, tenant: choice.id) } }
            }
        default:
            Form {
                Text("Sign in with your work email").font(.title2)
                TextField("Work email", text: $email)
                    .keyboardType(.emailAddress)
                    .textContentType(.emailAddress)
                    .textInputAutocapitalization(.never)
                Button("Email me a code") { Task { await model.sendCode(email: email) } }
                    .disabled(model.busy || !email.contains("@"))
                errorText
            }
        }
    }

    @ViewBuilder private var errorText: some View {
        if let error = model.error {
            Text(error).foregroundStyle(.red)
        }
    }
}
