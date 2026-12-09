import Foundation
import ForgeAPI

// Live-session shapes (backend/apps/engage; docs/forge-immersive.md "Live sessions").

/// What learner devices do in a Forge Immersive session.
public enum FollowMode: String, Codable, Sendable, CaseIterable {
    /// Devices show the presenter's beat.
    case follow
    /// Devices explore the lesson on their own.
    case free
    /// Devices dim and point at the big screen.
    case eyesUp = "eyes_up"
}

/// Where the class is: the one small piece of shared state every device renders from.
public struct Pointer: Codable, Sendable, Equatable {
    public var lessonId: String
    public var deckVersionId: String
    public var deckVersion: Int
    public var sceneId: String
    public var beatIndex: Int
    /// The server's clock, ISO 8601. Changes only when the scene or beat changes.
    public var beatStartedAt: String?
    public var followMode: FollowMode
    /// Goes up on every move: a device ignores a pointer older than the one it has.
    public var seq: Int
}

/// The parts of `GET sessions/<id>/state` the Immersive apps use.
public struct LiveState: Decodable, Sendable, Equatable {
    public struct Me: Decodable, Sendable, Equatable {
        public var isHost: Bool
        public var removed: Bool
    }

    public var id: String
    public var classroomId: String
    public var title: String
    public var status: String
    /// The class video: `livekit` (Forge's own) or `zoom`.
    public var provider: String?
    public var version: Int
    public var serverTime: String
    public var me: Me
    /// Hosts only, while the session is live.
    public var joinCode: String?
    public var pointer: Pointer?
    /// The Hazard Board game, while one has been played in the session.
    public var board: BoardState?
    /// The crew game (Hazard Bingo, Two Safe One Not, Tug-of-War), while one is played.
    public var game: CrewGameState?

    public var isLive: Bool { status == "live" }
    public var usesZoom: Bool { provider == "zoom" }
}

/// `GET sessions/<id>/lesson`. `lessonJSON` goes straight to the Rust core.
public struct SessionLesson: Sendable, Equatable {
    public var lessonId: String
    public var deckVersionId: String
    public var deckVersion: Int
    /// True for hosts: answers and presenter notes included.
    public var full: Bool
    public var lessonJSON: String

    init(data: Data) throws {
        guard
            let object = try JSONSerialization.jsonObject(with: data) as? [String: Any],
            let lesson = object["lesson"],
            let lessonId = object["lessonId"] as? String,
            let versionId = object["deckVersionId"] as? String,
            let version = object["deckVersion"] as? Int
        else {
            throw APIError(status: 0, message: "The lesson didn't download correctly.")
        }
        let text = try JSONSerialization.data(withJSONObject: lesson, options: [.sortedKeys])
        self.lessonId = lessonId
        self.deckVersionId = versionId
        self.deckVersion = version
        self.full = object["full"] as? Bool ?? false
        self.lessonJSON = String(decoding: text, as: UTF8.self)
    }
}

/// `POST /api/engage/join`.
public struct JoinAnswer: Decodable, Sendable, Equatable {
    public var sessionId: String
    public var classroomId: String
    public var title: String
    public var hasLesson: Bool
}

/// `GET /api/engage/classrooms`.
public struct Classroom: Decodable, Sendable, Equatable, Identifiable {
    public var id: String
    public var title: String
    public var cohortName: String?
    public var liveSessionId: String?
}

/// `GET /api/engage/lessons`: lessons a live session can follow.
public struct LiveLesson: Decodable, Sendable, Equatable, Identifiable {
    public var lessonId: String
    public var title: String
    public var courseTitle: String
    public var deckVersion: Int
    public var format: Int

    public var id: String { lessonId }
}

/// `POST sessions/<id>/events-ticket`.
public struct EventsTicket: Decodable, Sendable, Equatable {
    public var ticket: String
    public var path: String
    public var expiresIn: Int
}

/// One server-sent `state` event.
public struct LiveEvent: Decodable, Sendable, Equatable {
    public var sessionId: String
    public var version: Int
    public var pointer: Pointer?
}

/// The text a join QR code holds: `forgeimmersive://join?code=K7M2QX&tenant=acme`.
public enum JoinLink {
    public static let scheme = "forgeimmersive"

    public static func url(code: String, tenant: String?) -> URL? {
        var parts = URLComponents()
        parts.scheme = scheme
        parts.host = "join"
        parts.queryItems = [URLQueryItem(name: "code", value: code)]
            + (tenant.map { [URLQueryItem(name: "tenant", value: $0)] } ?? [])
        return parts.url
    }

    /// The code (and tenant, when present) from a scanned or opened link. A bare code
    /// (letters and digits) is accepted too.
    public static func parse(_ text: String) -> (code: String, tenant: String?)? {
        if let parts = URLComponents(string: text), parts.scheme == scheme, parts.host == "join" {
            let items = parts.queryItems ?? []
            guard let code = items.first(where: { $0.name == "code" })?.value, !code.isEmpty else { return nil }
            return (code, items.first { $0.name == "tenant" }?.value)
        }
        let code = text.uppercased().filter { $0.isLetter || $0.isNumber }
        return code.count == 6 ? (code, nil) : nil
    }
}
