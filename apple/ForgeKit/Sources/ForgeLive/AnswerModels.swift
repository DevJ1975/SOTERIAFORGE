import Foundation
import ForgeCore

// Phase 3 shapes: answers to beats, the class's results, and Hazard Board
// (backend/apps/engage; docs/forge-immersive.md).

/// An answer to the current beat. Set the one field the interaction needs.
public struct BeatAnswerBody: Encodable, Sendable, Equatable {
    public var beatId: String
    public var taps: [Tap]?
    public var order: [String]?
    public var opened: [String]?
    public var optionId: String?

    public init(beatId: String, taps: [Tap]? = nil, order: [String]? = nil, opened: [String]? = nil, optionId: String? = nil) {
        self.beatId = beatId
        self.taps = taps
        self.order = order
        self.opened = opened
        self.optionId = optionId
    }

    public static func hunt(_ beat: String, taps: [Tap]) -> Self { Self(beatId: beat, taps: taps) }
    public static func sequence(_ beat: String, order: [String]) -> Self { Self(beatId: beat, order: order) }
    public static func inspect(_ beat: String, opened: [String]) -> Self { Self(beatId: beat, opened: opened) }
    public static func vote(_ beat: String, option: String) -> Self { Self(beatId: beat, optionId: option) }
}

/// A grade, as the device may see it. Hunts hide which targets were missed (only how
/// many) and sequences hide the right order until the reveal.
public struct Grade: Decodable, Sendable, Equatable {
    public var kind: String
    public var passed: Bool?
    public var xp: Int
    public var found: [String]?
    public var missed: [String]?
    public var missedCount: Int?
    public var wrongTaps: Int?
    public var inPlace: Int?
    public var correctOrder: [String]?
    public var optionId: String?
}

/// `POST` / `GET sessions/<id>/answers`.
public struct BeatAnswerResult: Decodable, Sendable, Equatable {
    public var beatId: String
    public var answeredAt: String
    public var revealed: Bool
    public var result: Grade
}

/// `GET sessions/<id>/results`: the class's answers to a beat, counts only.
public struct BeatResults: Decodable, Sendable, Equatable {
    public struct OptionCount: Decodable, Sendable, Equatable, Identifiable {
        public var id: String
        public var text: String
        public var count: Int
    }

    public struct TargetCount: Decodable, Sendable, Equatable, Identifiable {
        public var id: String
        public var text: String
        public var found: Int
    }

    public var beatId: String
    public var kind: String?
    public var prompt: String
    public var answered: Int
    public var present: Int
    public var passed: Int
    public var averageXp: Double
    public var options: [OptionCount]?
    public var targets: [TargetCount]?
    public var steps: [Step]?
    public var averageInPlace: Double?
}

// MARK: Hazard Board

/// A board as the presenter lists them (`GET /api/engage/boards`).
public struct HazardBoardSummary: Decodable, Sendable, Equatable, Identifiable {
    public struct Category: Decodable, Sendable, Equatable {
        public var title: String
    }

    public var id: String
    public var title: String
    public var categories: [Category]
    public var updatedAt: String
}

/// The game in the session state (`board`).
public struct BoardState: Decodable, Sendable, Equatable {
    public struct Cell: Decodable, Sendable, Equatable {
        public var points: Int
        public var used: Bool
    }

    public struct Category: Decodable, Sendable, Equatable {
        public var title: String
        public var clues: [Cell]
    }

    public struct Team: Decodable, Sendable, Equatable, Identifiable {
        public var id: String
        public var name: String
        public var score: Int
        public var players: Int
    }

    public var id: String
    public var boardId: String
    public var title: String
    public var status: String
    public var categories: [Category]
    public var clue: BoardClue?
    public var teams: [Team]
    public var myPoints: Int
    public var myTeamId: String?

    public var isPlaying: Bool { status == "playing" }
}

public struct BoardClue: Decodable, Sendable, Equatable {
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

    public var category: Int
    public var index: Int
    public var categoryTitle: String
    public var points: Int
    public var prompt: String
    public var options: [Option]
    public var opensAt: String
    public var closesAt: String
    /// `open`, `closed` (time's up) or `revealed`.
    public var status: String
    public var answered: Int
    /// Hosts always; everyone else after the reveal.
    public var correctOptionId: String?
    public var explain: String?
    public var counts: [Count]?
    public var myAnswer: MyAnswer?

    public var isOpen: Bool { status == "open" }
    public var isRevealed: Bool { status == "revealed" }

    public func count(_ option: String) -> Int {
        counts?.first { $0.optionId == option }?.count ?? 0
    }
}

/// Times from the server (ISO 8601 with microseconds and an offset, as Django writes them).
public enum ServerTime {
    public static func parse(_ text: String?) -> Date? {
        guard var text else { return nil }
        // ISO8601DateFormatter takes at most three fractional digits.
        if let dot = text.firstIndex(of: "."),
           let end = text[dot...].firstIndex(where: { $0 == "+" || $0 == "-" || $0 == "Z" }) {
            let digits = text[text.index(after: dot)..<end]
            text.replaceSubrange(dot..<end, with: "." + digits.prefix(3).padding(toLength: 3, withPad: "0", startingAt: 0))
        }
        let withFraction = ISO8601DateFormatter()
        withFraction.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        if let date = withFraction.date(from: text) { return date }
        return ISO8601DateFormatter().date(from: text)
    }
}
