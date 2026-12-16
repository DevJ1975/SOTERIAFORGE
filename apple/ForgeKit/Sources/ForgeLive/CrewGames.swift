import Foundation
import ForgeAPI

// Phase 7: crew games in a live class (backend/apps/engage/crew_games.py;
// rust/forge-deck/src/games.rs). Hazard Bingo, Two Safe One Not, Safety Tug-of-War.

/// The crew game in the session state (`game`).
public struct CrewGameState: Decodable, Sendable, Equatable {
    public enum Kind: String, Decodable, Sendable {
        case hazardBingo = "hazard_bingo"
        case twoSafeOneNot = "two_safe_one_not"
        case tugOfWar = "tug_of_war"

        public var title: String {
            switch self {
            case .hazardBingo: "Hazard Bingo"
            case .twoSafeOneNot: "Two Safe, One Not"
            case .tugOfWar: "Safety Tug-of-War"
            }
        }
    }

    public struct Option: Decodable, Sendable, Equatable, Identifiable {
        public var id: String
        public var text: String
    }

    public struct Count: Decodable, Sendable, Equatable {
        public var optionId: String
        public var count: Int
    }

    public struct MyAnswer: Decodable, Sendable, Equatable {
        public var optionId: String
        public var correct: Bool?
        public var points: Int?
    }

    /// A question round (Two Safe One Not, Tug-of-War).
    public struct Round: Decodable, Sendable, Equatable {
        public var index: Int
        public var prompt: String
        public var options: [Option]
        /// Hosts always; everyone else after the reveal.
        public var correct: String?
        public var explain: String?
        public var opensAt: String?
        public var closesAt: String?
        /// `open`, `closed` or `revealed`.
        public var status: String
        public var answered: Int
        public var counts: [Count]?
        public var myAnswer: MyAnswer?

        public var isOpen: Bool { status == "open" }
        public var isRevealed: Bool { status == "revealed" }

        public func count(_ option: String) -> Int {
            counts?.first { $0.optionId == option }?.count ?? 0
        }
    }

    public struct Bingo: Decodable, Sendable, Equatable {
        public struct Cell: Decodable, Sendable, Equatable, Identifiable {
            public var id: String
            public var text: String
            public var marked: Bool
        }

        public var size: Int
        public var called: [Option]
        /// This learner's card, row by row (none for hosts).
        public var card: [Cell]?
        public var myLines: Int
        public var winnerCount: Int
        public var myPlace: Int?
        /// Hosts only, for the instructor view (never the big screen).
        public var winnerNames: [String]?
    }

    public struct Team: Decodable, Sendable, Equatable, Identifiable {
        public var id: String
        public var name: String
        public var score: Int?
        public var players: Int
        public var right: Int?
    }

    public struct Tug: Decodable, Sendable, Equatable {
        public var teams: [Team]
        /// -100 (the second crew has won) to 100 (the first crew has won).
        public var position: Int
        public var pullToWin: Int
    }

    public var id: String
    public var kind: Kind
    public var title: String
    public var status: String
    /// The round on screen, -1 before the first (bingo: calls so far minus one).
    public var round: Int
    public var rounds: Int
    public var revealed: Bool
    public var roundState: Round?
    public var bingo: Bingo?
    public var teams: [Team]?
    public var tug: Tug?
    public var myPoints: Int?

    public var isPlaying: Bool { status == "playing" }
    public var isLastRound: Bool { round + 1 >= rounds }
}

/// A crew game set as hosts list them (`GET /api/engage/games/sets`).
public struct GameSetSummary: Decodable, Sendable, Equatable, Identifiable {
    public var id: String
    public var kind: CrewGameState.Kind
    public var title: String
    public var rounds: Int
    public var updatedAt: String
}

extension LiveAPI {
    public func gameSets() async throws -> [GameSetSummary] {
        try await client.send(.get("engage/games/sets"))
    }

    /// Start a game set, or a Hazard Board played as Tug-of-War.
    public func startGame(_ session: String, gameSet: String? = nil, board: String? = nil) async throws -> LiveState {
        struct Body: Encodable {
            let gameSetId: String?
            let boardId: String?
        }
        return try await client.send(try .post("engage/sessions/\(session)/game", Body(gameSetId: gameSet, boardId: board)))
    }

    public func nextRound(_ session: String, seconds: Int = 20) async throws -> LiveState {
        struct Body: Encodable { let seconds: Int }
        return try await client.send(try .post("engage/sessions/\(session)/game/next", Body(seconds: seconds)))
    }

    public func revealRound(_ session: String) async throws -> LiveState {
        try await client.send(Endpoint("POST", "engage/sessions/\(session)/game/reveal"))
    }

    public func finishGame(_ session: String) async throws -> LiveState {
        try await client.send(Endpoint("POST", "engage/sessions/\(session)/game/finish"))
    }

    /// Answer the open round, or mark a bingo square.
    public func gameMove(_ session: String, option: String? = nil, cell: Int? = nil) async throws -> LiveState {
        struct Body: Encodable {
            let optionId: String?
            let cell: Int?
        }
        return try await client.send(try .post("engage/sessions/\(session)/game/move", Body(optionId: option, cell: cell)))
    }
}
