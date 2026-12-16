import Foundation
import ForgeAPI

// My progress (the web's progress.component.ts): badges with their signed credentials,
// the crew leaderboard, and completion certificates. The score card itself (`ScoreCard`,
// GET me/progress) lives in LearnModels.swift because Home uses it too.

/// `GET me/badges`: the learner's badge catalog, earned or not.
public struct Badge: Codable, Sendable, Equatable, Identifiable {
    public struct Progress: Codable, Sendable, Equatable {
        public var current: Int
        public var target: Int
    }

    public var id: String
    public var key: String
    public var name: String
    public var description: String
    /// The web's icon name (badge-recruit...). The app draws its own symbol.
    public var icon: String
    /// "mission" or "credential".
    public var kind: String
    /// earned, credential, progress or locked.
    public var state: String
    public var progress: Progress?
    public var earnedAt: String?
    /// Set once earned: the award behind the signed credential.
    public var awardId: String?

    public var isEarned: Bool { awardId != nil }
    public var isCredential: Bool { kind == "credential" }
}

/// `GET me/badges/<id>/credential`: an earned badge as an Open Badges credential.
public struct SignedCredential: Codable, Sendable, Equatable {
    /// The credential signed (compact JWS): the file a verifier or a wallet imports.
    public var jwt: String
    /// The public page where anyone can check it.
    public var verifyUrl: String
}

/// `GET leaderboard/crews`: crews ranked by average XP. Individuals are never ranked.
public struct CrewBoard: Codable, Sendable, Equatable {
    public struct Row: Codable, Sendable, Equatable, Identifiable {
        public var rank: Int
        public var crewId: String
        public var name: String
        /// Average XP per crew member for the period.
        public var score: Double
        public var memberCount: Int
        public var mine: Bool
        public var id: String { crewId }
    }

    public var period: String
    /// How the board is scored, in words, shown under it.
    public var scoring: String
    public var crews: [Row]
}

public enum CrewBoardPeriod: String, CaseIterable, Sendable, Identifiable {
    case daily, weekly, allTime
    public var id: String { rawValue }
    public var label: String {
        switch self {
        case .daily: "Today"
        case .weekly: "This week"
        case .allTime: "All time"
        }
    }
}

extension LearnAPI {
    public func badges() async throws -> [Badge] {
        try await client.send(.get("me/badges"))
    }

    /// 503 when the server has no signing key yet (the badge is still recorded).
    public func credential(_ badgeId: String) async throws -> SignedCredential {
        try await client.send(.get("me/badges/\(badgeId)/credential"))
    }

    public func crewBoard(_ period: CrewBoardPeriod) async throws -> CrewBoard {
        try await client.send(.get("leaderboard/crews?period=\(period.rawValue)"))
    }

    /// The Certificate of Completion for a finished course, as a PDF. Learners can get
    /// their own; anything unfinished is a 404.
    public func certificate(_ enrollmentId: String) async throws -> Data {
        // The client's usual "Accept: application/json" is left alone on purpose: DRF
        // checks it before the view runs, and the view answers with the PDF anyway.
        try await client.data(.get("reports/certificates/\(enrollmentId)"))
    }
}
