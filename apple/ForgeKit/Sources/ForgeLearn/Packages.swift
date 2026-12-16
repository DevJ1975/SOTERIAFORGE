import Foundation
import ForgeAPI

// Phase 8: SCORM, cmi5 and Unity lessons in the iPhone/iPad app (backend/apps/standards).
// The content runs in a web view, on its own origin, exactly as on the web:
// - SCORM: the app hosts the player page and saves each commit through the API.
// - cmi5 and Unity: the content reports to the LRS itself; the app only reads the result.

public enum PackageKind: String, Sendable {
    case scorm, cmi5, unity

    public init?(contentType: String) {
        self.init(rawValue: contentType)
    }
}

/// A SCORM launch (`POST standards/lessons/<id>/launch`).
public struct ScormLaunch: Decodable, Sendable, Equatable {
    public var id: String
    public var url: String
    /// The content origin the player runs on.
    public var origin: String
    public var expiresAt: String
    /// The origin the app hosts the player page under (the player only talks to it).
    public var nativeOrigin: String?
}

public struct ScormCommitResult: Decodable, Sendable, Equatable {
    public struct Completion: Decodable, Sendable, Equatable {
        public var completed: Bool?
        public var passed: Bool?
    }

    public var sequence: Int
    public var completion: Completion?
}

/// A cmi5 launch (`POST standards/lessons/<id>/cmi5/launch`).
public struct AuLaunch: Decodable, Sendable, Equatable {
    public var id: String
    public var auUrl: String
    public var endpoint: String
    public var fetch: String
    public var actor: String
    public var registration: String
    public var activityId: String
    public var expiresAt: String

    /// The AU's URL with the cmi5 launch parameters, as the web launcher builds it.
    public var launchURL: URL? {
        guard var parts = URLComponents(string: auUrl) else { return nil }
        let keep = (parts.queryItems ?? []).filter {
            !["endpoint", "fetch", "actor", "registration", "activityId"].contains($0.name)
        }
        parts.queryItems = keep + [
            URLQueryItem(name: "endpoint", value: endpoint),
            URLQueryItem(name: "fetch", value: fetch),
            URLQueryItem(name: "actor", value: actor),
            URLQueryItem(name: "registration", value: registration),
            URLQueryItem(name: "activityId", value: activityId),
        ]
        return parts.url
    }
}

/// What a cmi5 / Unity lesson has reported (`GET standards/cmi5/sessions/<id>`).
public struct AuSession: Decodable, Sendable, Equatable {
    public var id: String
    public var completed: Bool
    public var success: Bool?
    public var terminated: Bool
    public var score: Int?
}

extension LearnAPI {
    public func scormLaunch(_ lessonId: String) async throws -> ScormLaunch {
        try await client.send(try .post("standards/lessons/\(lessonId)/launch", [String: String]()))
    }

    /// Save one SCORM commit. `cmiJSON` is the runtime's `cmi` object, as JSON.
    public func scormCommit(_ launchId: String, sequence: Int, cmiJSON: Data) async throws -> ScormCommitResult {
        guard let cmi = try JSONSerialization.jsonObject(with: cmiJSON) as? [String: Any] else {
            throw URLError(.cannotParseResponse)
        }
        let body = try JSONSerialization.data(withJSONObject: ["sequence": sequence, "cmi": cmi])
        return try await client.send(Endpoint("POST", "standards/launches/\(launchId)/commit", body: body))
    }

    /// `challenge: "daily"` (from the Arcade) launches today's shared daily-challenge run.
    public func cmi5Launch(_ lessonId: String, challenge: String? = nil) async throws -> AuLaunch {
        let body = challenge.map { ["challenge": $0] } ?? [:]
        return try await client.send(try .post("standards/lessons/\(lessonId)/cmi5/launch", body))
    }

    public func cmi5Session(_ sessionId: String) async throws -> AuSession {
        try await client.send(.get("standards/cmi5/sessions/\(sessionId)"))
    }
}
