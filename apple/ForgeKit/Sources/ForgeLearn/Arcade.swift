import Foundation
import ForgeAPI

// Forge Arcade (apps/learner/src/app/pages/arcade, backend/apps/arcade): the ranked
// training games (fire extinguisher, forklift...), today's shared daily challenge, and
// the season boards. Scores are the server's replay of each run; the app only shows
// them. A game is played by opening its lesson, so playing here is the same Unity player
// as in a course.
//
// Privacy rules the screens keep: someone is only on a public board after choosing to
// join (adults only), shown as "J. Lee"; crews in the league are employers with enough
// players, never small groups.

/// `GET arcade/games`: every game this member can see, with their best ranked run.
public struct ArcadeGames: Codable, Sendable, Equatable {
    public struct Best: Codable, Sendable, Equatable {
        public var score: Double
        public var clean: Bool
        public var passed: Bool
        public var rankedAttempts: Int
    }

    public struct Game: Codable, Sendable, Equatable, Identifiable {
        public var key: String
        public var title: String
        /// construction, general-industry, equipment or cross-industry.
        public var category: String
        public var ranked: Bool
        public var daily: Bool
        /// The lesson that plays it, and whether the member can open it yet.
        public var lessonId: String?
        public var courseId: String?
        public var enrolled: Bool
        public var best: Best?
        public var id: String { key }
    }

    public var season: String
    public var games: [Game]
}

/// Where the member stands on a board: an exact rank near the top, a band below it.
public struct ArcadePlace: Codable, Sendable, Equatable {
    public var rank: Int?
    /// "Top 10%"... when not in the visible top rows.
    public var band: String?
    public var of: Int?
    public var onBoard: Bool
    public var points: Double?
    public var score: Double?

    /// "#3 of 40", "Top 10%", or nil when there's nothing to say yet.
    public var summary: String? {
        if let rank { return of.map { "#\(rank) of \($0)" } ?? "#\(rank)" }
        return band
    }
}

/// `GET arcade/daily`: today's challenge, the same run for everyone.
public struct ArcadeDaily: Codable, Sendable, Equatable {
    public struct Game: Codable, Sendable, Equatable {
        public var key: String
        public var title: String
        public var category: String
    }

    public var day: String
    public var game: Game?
    public var lessonId: String?
    /// The one ranked try of the day has been used (more runs are practice).
    public var rankedAttemptUsed: Bool?
}

/// `GET arcade/standings`: the season's top players across companies.
public struct ArcadeStandings: Codable, Sendable, Equatable {
    public struct Row: Codable, Sendable, Equatable, Identifiable {
        public var rank: Int
        public var handle: String
        public var crew: String
        public var points: Double
        public var cleanRuns: Int
        public var games: Int
        public var id: String { "\(rank)-\(handle)" }
    }

    public var season: String
    public var top: [Row]
    public var me: ArcadePlace?
}

/// `GET arcade/me`: whether the member shows on the public boards.
public struct ArcadeProfile: Codable, Sendable, Equatable {
    /// The name the boards would show ("J. Lee").
    public var name: String
    public var joined: Bool
    public var handle: String?
    public var onBoards: Bool
    /// The company switched the public boards on.
    public var tenantAllowsBoards: Bool
    /// The company's crews take part in the league between companies.
    public var tenantInLeague: Bool?
}

extension LearnAPI {
    public func arcadeGames() async throws -> ArcadeGames {
        try await client.send(.get("arcade/games"))
    }

    public func arcadeDaily() async throws -> ArcadeDaily {
        try await client.send(.get("arcade/daily"))
    }

    public func arcadeStandings() async throws -> ArcadeStandings {
        try await client.send(.get("arcade/standings?season=current"))
    }

    public func arcadeProfile() async throws -> ArcadeProfile {
        try await client.send(.get("arcade/me"))
    }

    /// Show up on the public boards. `confirmAdult`: the member said they're 18 or over.
    public func joinArcade(confirmAdult: Bool) async throws -> ArcadeProfile {
        struct Body: Encodable { let confirmAdult: Bool }
        var endpoint = try Endpoint.post("arcade/me", Body(confirmAdult: confirmAdult))
        endpoint.method = "PUT"
        return try await client.send(endpoint)
    }

    /// Leave every public board; `erase` also deletes the member's arcade results.
    public func leaveArcade(erase: Bool) async throws {
        try await client.sendIgnoringBody(Endpoint("DELETE", erase ? "arcade/me?erase=1" : "arcade/me"))
    }
}
