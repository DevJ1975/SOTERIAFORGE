import Foundation
import ForgeAPI

// Phase 8: Zoom from the apps. When a class runs on Zoom (ENGAGE_VIDEO_PROVIDER=zoom,
// docs/zoom-setup.md), the apps open the Zoom app on the same meeting: the presenter
// as host (with the host key), learners as attendees. Forge Immersive itself stays in
// charge of the lesson, the answers and the games.

/// `GET engage/sessions/<id>/zoom`.
public struct ZoomJoin: Decodable, Sendable, Equatable {
    public var meetingNumber: String
    public var passcode: String
    public var joinUrl: String
    public var userName: String
    /// 1 for the host, 0 for attendees.
    public var role: Int
    /// Host only: lets the Zoom app start the meeting as the class host.
    public var zak: String?

    /// The Zoom app's own link (`zoommtg` on the Mac, `zoomus` on iPhone and iPad).
    public func appURL(scheme: String) -> URL? {
        var parts = URLComponents()
        parts.scheme = scheme
        parts.host = "zoom.us"
        let number = meetingNumber.filter(\.isNumber)
        if role == 1, let zak, !zak.isEmpty {
            parts.path = "/start"
            parts.queryItems = [
                URLQueryItem(name: "action", value: "start"),
                URLQueryItem(name: "confno", value: number),
                URLQueryItem(name: "zak", value: zak),
            ]
        } else {
            parts.path = "/join"
            parts.queryItems = [
                URLQueryItem(name: "action", value: "join"),
                URLQueryItem(name: "confno", value: number),
                URLQueryItem(name: "pwd", value: passcode),
                URLQueryItem(name: "uname", value: userName),
            ]
        }
        return parts.url
    }

    /// The meeting in a browser, when the Zoom app isn't installed.
    public var webURL: URL? { URL(string: joinUrl) }
}

extension LiveAPI {
    public func zoom(_ session: String) async throws -> ZoomJoin {
        try await client.send(.get("engage/sessions/\(session)/zoom"))
    }
}
