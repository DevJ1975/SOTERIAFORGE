import Foundation
import ForgeAPI

// Phase 8: push notifications (backend/apps/notify). The app sends its APNs token after
// sign-in and drops it on sign-out; the server tells the learner about new training,
// training coming due, a class starting, and announcements (from their organization's
// admins, or from Soteria Forge to everyone). A tap opens the message's link.

/// Where a notification (or any `forgeimmersive://` link) should take the app.
public enum AppLink: Equatable, Sendable {
    /// `forgeimmersive://join?code=...&tenant=...`
    case join(URL)
    /// `forgeimmersive://training` or `...training?course=<id>`
    case training(course: String?)
    /// `forgeimmersive://updates` or `...updates?id=<announcement>`
    case updates(id: String?)

    public static let scheme = "forgeimmersive"

    public init?(_ url: URL) {
        guard url.scheme == Self.scheme else { return nil }
        switch url.host {
        case "join": self = .join(url)
        case "training":
            let course = URLComponents(url: url, resolvingAgainstBaseURL: false)?
                .queryItems?.first { $0.name == "course" }?.value
            self = .training(course: course)
        case "updates":
            let id = URLComponents(url: url, resolvingAgainstBaseURL: false)?
                .queryItems?.first { $0.name == "id" }?.value
            self = .updates(id: id)
        default: return nil
        }
    }
}

public enum PushEnvironment: String, Codable, Sendable {
    case production, sandbox

    /// Debug builds get tokens from Apple's sandbox.
    public static var current: PushEnvironment {
        #if DEBUG
        .sandbox
        #else
        .production
        #endif
    }
}

/// An APNs device token as the server wants it: lowercase hex.
public func pushTokenHex(_ data: Data) -> String {
    data.map { String(format: "%02x", $0) }.joined()
}

extension LearnAPI {
    public func registerPush(token: String, bundleId: String, environment: PushEnvironment = .current) async throws {
        struct Body: Encodable {
            let token: String
            let bundleId: String
            let environment: PushEnvironment
        }
        try await client.sendIgnoringBody(
            try .post("notify/devices", Body(token: token, bundleId: bundleId, environment: environment))
        )
    }

    public func unregisterPush(token: String) async throws {
        struct Body: Encodable { let token: String }
        try await client.sendIgnoringBody(
            Endpoint("DELETE", "notify/devices", body: try JSONEncoder().encode(Body(token: token)))
        )
    }
}
