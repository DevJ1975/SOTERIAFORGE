import SwiftUI
import UIKit
import UserNotifications
import ForgeLearn

/// Push notifications on iPhone and iPad: asks once after sign-in, hands Apple's token to
/// the app model, and turns a tapped notification into an `AppLink`.
@MainActor
final class PushDelegate: NSObject, UIApplicationDelegate, UNUserNotificationCenterDelegate {
    /// Set by the app once its model exists.
    var model: AppModel?

    func application(
        _ application: UIApplication,
        didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]? = nil
    ) -> Bool {
        UNUserNotificationCenter.current().delegate = self
        return true
    }

    func application(_ application: UIApplication, didRegisterForRemoteNotificationsWithDeviceToken deviceToken: Data) {
        let token = pushTokenHex(deviceToken)
        Task { await model?.setPushToken(token) }
    }

    func application(_ application: UIApplication, didFailToRegisterForRemoteNotificationsWithError error: Error) {
        // Simulators and builds without the push entitlement land here; the app works without.
    }

    /// Ask (once; iOS remembers the answer) and register with Apple.
    static func requestPermission() async {
        let center = UNUserNotificationCenter.current()
        let granted = (try? await center.requestAuthorization(options: [.alert, .sound, .badge])) ?? false
        if granted { UIApplication.shared.registerForRemoteNotifications() }
    }

    // Show a notification while the app is open too (a class starting matters), and
    // pick up a new announcement so the Messages badge counts it straight away.
    nonisolated func userNotificationCenter(
        _ center: UNUserNotificationCenter,
        willPresent notification: UNNotification
    ) async -> UNNotificationPresentationOptions {
        // Announcements are the notifications whose link opens Messages.
        if let text = notification.request.content.userInfo["link"] as? String,
           let url = URL(string: text), case .messages? = AppLink(url) {
            await refreshMessages()
        }
        return [.banner, .sound]
    }

    private func refreshMessages() async {
        await model?.loadMessages()
    }

    nonisolated func userNotificationCenter(
        _ center: UNUserNotificationCenter,
        didReceive response: UNNotificationResponse
    ) async {
        guard let text = response.notification.request.content.userInfo["link"] as? String,
              let url = URL(string: text), let link = AppLink(url) else { return }
        await MainActor.run { self.model?.openedLink = link }
    }
}
