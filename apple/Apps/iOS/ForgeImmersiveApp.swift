import SwiftUI
import ForgeLive

/// The iPhone and iPad learner app: work-email sign-in, then join a live class by its
/// code or QR and follow it. Shared-iPad PIN sign-in comes in phase 5.
@main
struct ForgeImmersiveApp: App {
    @State private var model = AppModel()
    @State private var pendingLink: URL?

    var body: some Scene {
        WindowGroup {
            LearnerRootView(pendingLink: $pendingLink)
                .environment(model)
                .task { await model.restore() }
                .onOpenURL { url in
                    if url.scheme == JoinLink.scheme { pendingLink = url }
                }
        }
    }
}

struct LearnerRootView: View {
    @Environment(AppModel.self) private var model
    @Binding var pendingLink: URL?
    @State private var email = ""
    @State private var code = ""

    var body: some View {
        switch model.state {
        case .signedIn(let me):
            LearnerHomeView(me: me, pendingLink: $pendingLink)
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
