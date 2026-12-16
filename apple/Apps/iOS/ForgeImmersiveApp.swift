import SwiftUI
import ForgeAPI
import ForgeBrand
import ForgeLearn
import ForgeLive

/// The iPhone and iPad learner app.
///
/// Signed out it shows the sign-in screens (SignInViews.swift); signed in, the learner
/// shell (LearnerShell.swift): a sidebar on an iPad or an unfolded iPhone Duo, a tab
/// bar on a phone. Everything the screens share (the API, who is signed in, the offline
/// library, a live class in progress) lives on `AppModel`.
@main
struct ForgeImmersiveApp: App {
    @UIApplicationDelegateAdaptor(PushDelegate.self) private var push
    @State private var model = AppModel()

    var body: some Scene {
        WindowGroup {
            LearnerRootView()
                .environment(model)
                .forgeTheme(model.theme)
                .introSplash()
                .task {
                    push.model = model
                    await model.applyManagedTenant()
                    await model.restore()
                }
                .onOpenURL { url in
                    // Join links (a QR code scanned with the Camera app) and notification
                    // links land here; the shell picks the right section for them.
                    if let link = AppLink(url) { model.openedLink = link }
                }
                .onChange(of: model.me?.member.uid) { _, id in
                    if id != nil { Task { await PushDelegate.requestPermission() } }
                }
        }
    }
}

/// Signed in: the learner shell. Otherwise the sign-in flow for this device.
struct LearnerRootView: View {
    @Environment(AppModel.self) private var model

    var body: some View {
        switch model.state {
        case .signedIn(let me):
            LearnerShell(me: me)
        default:
            SignInFlow()
        }
    }
}
