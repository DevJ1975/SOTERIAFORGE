import SwiftUI
import ForgeBrand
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
                .forgeTheme(model.theme)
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
            }
        }
    }

    @ViewBuilder private var errorText: some View {
        if let error = model.error {
            Text(error).font(BrandFont.small).foregroundStyle(model.theme.danger)
        }
    }
}
