import Foundation

// The five no-code card games (libs/games/src/lib/card-game.model.ts), read from the
// `config` a game lesson carries.
//
// The learner's copy never holds the answer key (which bucket a card goes in, which
// scenario choice is right, which spot is a defect): the server keeps it and grades
// the run in rust/forge-deck/src/activity.rs. So the app only collects what the learner
// did, as `ActivityResponses`, and shows the grade the server sends back.

/// One game's settings. Every kind shares this one struct, with the fields of the
/// other kinds left nil, because that keeps decoding forgiving: a field a newer
/// server adds is ignored, and a kind this build doesn't know shows a polite message.
public struct CardGameConfig: Decodable, Sendable, Equatable {
    public struct Card: Decodable, Sendable, Equatable, Identifiable, Hashable {
        public var id: String
        public var label: String
        /// An `asset:<uuid>` ref or a web address; optional on every card.
        public var imageUrl: String?
        /// flip_reveal: what's on the back.
        public var revealText: String?
        /// What the picture shows; the label stands in when there's none.
        public var imageAlt: String?
        /// Show the picture without the word (for learners who don't read). The label is
        /// still the card's spoken name for VoiceOver and Listen.
        public var pictureOnly: Bool?
    }

    public struct Pair: Decodable, Sendable, Equatable, Identifiable {
        public var id: String
        public var question: Card
        public var answer: Card
    }

    public struct Bucket: Decodable, Sendable, Equatable, Identifiable, Hashable {
        public var id: String
        public var label: String
        /// A picture of the real bin or cabinet, so the box reads without words.
        public var imageUrl: String?
        public var imageAlt: String?
    }

    public struct Scenario: Decodable, Sendable, Equatable, Identifiable {
        public struct Choice: Decodable, Sendable, Equatable, Identifiable, Hashable {
            public var id: String
            public var text: String
        }

        public var id: String
        public var prompt: String
        public var choices: [Choice]
    }

    public struct Spot: Decodable, Sendable, Equatable, Identifiable {
        public var id: String
        public var label: String
        /// Centre of the spot as a percentage (0-100) of the picture's width and height.
        public var x: Double
        public var y: Double
        public var finding: String
    }

    public enum Kind: String, Sendable {
        case flipReveal = "flip_reveal"
        case matchPairs = "match_pairs"
        case sortBuckets = "sort_buckets"
        case scenarioCards = "scenario_cards"
        case inspectHotspots = "inspect_hotspots"
    }

    public var kind: String
    public var title: String
    public var cards: [Card]?
    public var pairs: [Pair]?
    public var shuffle: Bool?
    public var buckets: [Bucket]?
    public var scenarios: [Scenario]?
    public var imageUrl: String?
    public var imageAlt: String?
    public var spots: [Spot]?
    public var removeLabel: String?
    public var proceedLabel: String?
    /// A recorded Coach Ray clip reading the title and instructions.
    public var audioUrl: String?
    /// scenario_cards: "cards" (default), "story" or "document".
    public var mode: String?

    /// What Listen reads when there's no clip: the title, how to play and the names of
    /// everything on screen; never the answers. Same as the web's `gameSpeech`
    /// (libs/games/src/lib/game-player.component.ts).
    public var speech: String {
        let trimmed = title.trimmingCharacters(in: .whitespaces)
        var parts = [trimmed.last.map { ".!?".contains($0) } == true ? trimmed : "\(trimmed)."]
        switch knownKind {
        case .sortBuckets:
            parts.append("Drag each card into the box where it belongs.")
            parts.append("The boxes are: \((buckets ?? []).map(\.label).joined(separator: ", ")).")
            parts.append("The cards are: \((cards ?? []).map(\.label).joined(separator: ", ")).")
        case .matchPairs:
            parts.append("Turn over two cards at a time and find the pairs that go together.")
        case .flipReveal:
            parts.append("Tap each card to turn it over.")
        case .inspectHotspots:
            parts.append("Look at every marked spot on the picture. Say if each one is OK or a defect, then decide.")
        case .scenarioCards:
            parts.append("For each situation, pick the best thing to do.")
            if (mode ?? "cards") == "cards" {
                for scenario in scenarios ?? [] {
                    parts.append(scenario.prompt)
                    parts.append(scenario.choices.map(\.text).joined(separator: ". "))
                }
            }
        case nil:
            break
        }
        return parts.filter { !$0.trimmingCharacters(in: .whitespaces).isEmpty }.joined(separator: " ")
    }

    /// Nil for a kind this build doesn't know.
    public var knownKind: Kind? { Kind(rawValue: kind) }

    /// Read a game's free-form config. Nil when it isn't a card game at all.
    public init?(_ config: JSONObject) {
        guard let data = try? JSONEncoder().encode(config),
              let parsed = try? JSONDecoder().decode(CardGameConfig.self, from: data) else { return nil }
        self = parsed
    }
}

/// What the learner did in a game. Each kind fills its own field and leaves the rest
/// nil, so only that field is sent (nil optionals are left out of the JSON).
public struct ActivityResponses: Encodable, Sendable, Equatable {
    /// sort_buckets: card id -> bucket id, for every card.
    public var placements: [String: String]?
    /// inspect_hotspots: spot id -> "ok" or "defect", for every spot.
    public var verdicts: [String: String]?
    /// inspect_hotspots: "remove" (tag it out) or "proceed" (put it to work).
    public var decision: String?
    /// scenario_cards: scenario id -> choice id, for every scenario.
    public var choices: [String: String]?
    /// match_pairs: how many pairs of cards were turned over.
    public var attempts: Int?
    /// flip_reveal: the cards turned over (all of them).
    public var revealed: [String]?

    public init(
        placements: [String: String]? = nil,
        verdicts: [String: String]? = nil,
        decision: String? = nil,
        choices: [String: String]? = nil,
        attempts: Int? = nil,
        revealed: [String]? = nil
    ) {
        self.placements = placements
        self.verdicts = verdicts
        self.decision = decision
        self.choices = choices
        self.attempts = attempts
        self.revealed = revealed
    }
}
