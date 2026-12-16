import Foundation

// Slide decks (lesson format 1): how almost every Forge course is written today
// (Forklift, Forge Manufacturing, HazCom). The format lives in rust/forge-deck/src/deck.rs;
// the web player is apps/learner/src/app/pages/lesson/slides-lesson.component.ts.
//
// The iPad reads the deck directly rather than through the format 2 upgrade the
// Immersive player uses, because the upgrade keeps only text-like blocks: questions,
// pictures, videos, games and recorded narration need their own screens here.
//
// Decoding is forgiving on purpose. A block type this build doesn't know (a newer
// server) becomes `.unknown` and is skipped, so an old app never refuses a lesson.

public struct SlideDeck: Codable, Sendable, Equatable {
    public var format: Int
    public var slides: [Slide]

    /// What learners page through: hidden slides are the author's drafts.
    public var visibleSlides: [Slide] { slides.filter { $0.hidden != true } }

    public init(format: Int = 1, slides: [Slide]) {
        self.format = format
        self.slides = slides
    }

    /// Parse the deck JSON a published lesson carries. Nil for format 2 lessons.
    public static func parse(_ json: String) -> SlideDeck? {
        guard let deck = try? JSONDecoder().decode(SlideDeck.self, from: Data(json.utf8)), deck.format == 1 else {
            return nil
        }
        return deck
    }
}

public struct Slide: Codable, Sendable, Equatable, Identifiable {
    public struct Narration: Codable, Sendable, Equatable {
        public var script: String
        public var voice: String?
    }

    public enum Background: Codable, Sendable, Equatable {
        case color(String)
        case picture(assetRef: String, dim: Bool)

        private enum Keys: String, CodingKey { case kind, color, assetRef, dim }

        public init(from decoder: Decoder) throws {
            let c = try decoder.container(keyedBy: Keys.self)
            if (try c.decodeIfPresent(String.self, forKey: .kind)) == "picture" {
                self = .picture(
                    assetRef: try c.decodeIfPresent(String.self, forKey: .assetRef) ?? "",
                    dim: try c.decodeIfPresent(Bool.self, forKey: .dim) ?? true
                )
            } else {
                self = .color(try c.decodeIfPresent(String.self, forKey: .color) ?? "#1E1E1E")
            }
        }

        public func encode(to encoder: Encoder) throws {
            var c = encoder.container(keyedBy: Keys.self)
            switch self {
            case .color(let color):
                try c.encode("color", forKey: .kind)
                try c.encode(color, forKey: .color)
            case .picture(let ref, let dim):
                try c.encode("picture", forKey: .kind)
                try c.encode(ref, forKey: .assetRef)
                try c.encode(dim, forKey: .dim)
            }
        }
    }

    public var id: String
    public var title: String
    /// title, text, split, picture... (deck.rs `Layout`). The iPad picks its own
    /// arrangement from the blocks, so this is only a hint for picture-first slides.
    public var layout: String?
    public var blocks: [SlideBlock]
    public var narration: Narration?
    public var hidden: Bool?
    public var background: Background?
}

public struct SlideChoice: Codable, Sendable, Equatable, Identifiable, Hashable {
    public var id: String
    public var text: String
}

public enum SlideBlock: Codable, Sendable, Equatable, Identifiable {
    case text(id: String, text: String)
    case bullets(id: String, items: [String])
    case picture(id: String, assetRef: String, alt: String)
    /// A Vimeo or YouTube link. `mustFinish`: the lesson needs it watched to the end.
    case video(id: String, url: String, mustFinish: Bool)
    case callout(id: String, tone: String, text: String)
    /// A question from the lesson's quiz, by id (answered like a check-mode quiz).
    case check(id: String, questionId: String)
    case game(id: String, gameId: String)
    /// "I understand": must be pressed before moving on.
    case acknowledge(id: String, text: String)
    /// A question written on the slide. Graded by the server; never carries its key.
    case question(id: String, prompt: String, choices: [SlideChoice], multiple: Bool, xp: Int)
    case unknown(id: String)

    public var id: String {
        switch self {
        case .text(let id, _), .bullets(let id, _), .picture(let id, _, _), .video(let id, _, _),
             .callout(let id, _, _), .check(let id, _), .game(let id, _), .acknowledge(let id, _),
             .question(let id, _, _, _, _), .unknown(let id):
            id
        }
    }

    /// Blocks the learner has to do something with before Next.
    public var isInteractive: Bool {
        switch self {
        case .check, .game, .acknowledge, .question: true
        default: false
        }
    }

    private enum Keys: String, CodingKey {
        case type, id, text, items, assetRef, alt, url, mustFinish, tone, questionId, gameId, prompt, choices, multiple, xp
    }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: Keys.self)
        let id = try c.decodeIfPresent(String.self, forKey: .id) ?? UUID().uuidString
        func string(_ key: Keys) throws -> String { try c.decodeIfPresent(String.self, forKey: key) ?? "" }
        switch try c.decodeIfPresent(String.self, forKey: .type) ?? "" {
        case "text": self = .text(id: id, text: try string(.text))
        case "bullets": self = .bullets(id: id, items: try c.decodeIfPresent([String].self, forKey: .items) ?? [])
        case "picture": self = .picture(id: id, assetRef: try string(.assetRef), alt: try string(.alt))
        case "video": self = .video(id: id, url: try string(.url), mustFinish: try c.decodeIfPresent(Bool.self, forKey: .mustFinish) ?? false)
        case "callout": self = .callout(id: id, tone: try string(.tone), text: try string(.text))
        case "check": self = .check(id: id, questionId: try string(.questionId))
        case "game": self = .game(id: id, gameId: try string(.gameId))
        case "acknowledge": self = .acknowledge(id: id, text: try string(.text))
        case "question":
            self = .question(
                id: id,
                prompt: try string(.prompt),
                choices: try c.decodeIfPresent([SlideChoice].self, forKey: .choices) ?? [],
                multiple: try c.decodeIfPresent(Bool.self, forKey: .multiple) ?? false,
                xp: try c.decodeIfPresent(Int.self, forKey: .xp) ?? 0
            )
        default: self = .unknown(id: id)
        }
    }

    public func encode(to encoder: Encoder) throws {
        var c = encoder.container(keyedBy: Keys.self)
        try c.encode(id, forKey: .id)
        switch self {
        case .text(_, let text):
            try c.encode("text", forKey: .type); try c.encode(text, forKey: .text)
        case .bullets(_, let items):
            try c.encode("bullets", forKey: .type); try c.encode(items, forKey: .items)
        case .picture(_, let ref, let alt):
            try c.encode("picture", forKey: .type); try c.encode(ref, forKey: .assetRef); try c.encode(alt, forKey: .alt)
        case .video(_, let url, let mustFinish):
            try c.encode("video", forKey: .type); try c.encode(url, forKey: .url); try c.encode(mustFinish, forKey: .mustFinish)
        case .callout(_, let tone, let text):
            try c.encode("callout", forKey: .type); try c.encode(tone, forKey: .tone); try c.encode(text, forKey: .text)
        case .check(_, let question):
            try c.encode("check", forKey: .type); try c.encode(question, forKey: .questionId)
        case .game(_, let game):
            try c.encode("game", forKey: .type); try c.encode(game, forKey: .gameId)
        case .acknowledge(_, let text):
            try c.encode("acknowledge", forKey: .type); try c.encode(text, forKey: .text)
        case .question(_, let prompt, let choices, let multiple, let xp):
            try c.encode("question", forKey: .type); try c.encode(prompt, forKey: .prompt)
            try c.encode(choices, forKey: .choices); try c.encode(multiple, forKey: .multiple); try c.encode(xp, forKey: .xp)
        case .unknown:
            try c.encode("unknown", forKey: .type)
        }
    }
}

/// `GET/POST builder/lessons/<id>/answers`: the learner's state on one slide question.
public struct SlideAnswer: Codable, Sendable, Equatable {
    public struct XP: Codable, Sendable, Equatable {
        public var awarded: Int
    }

    public var blockId: String
    public var firstCorrect: Bool
    public var solved: Bool
    public var attempts: Int
    public var xpAwarded: Int
    /// Empty until the question is solved, so the key never leaks early.
    public var correctChoiceIds: [String]
    public var explain: String
    /// On an answer just given: whether it was right.
    public var correct: Bool?
    public var award: XP?
}

extension Slide {
    /// White text on this slide's background (true), or near-black (false). Same rule
    /// as the web (`textColorOn` in libs/lms-core/src/lib/deck-edit.ts): whichever has
    /// more contrast. Nil when the slide has no background of its own.
    public var prefersLightText: Bool? {
        switch background {
        case .picture(_, let dim): return dim ? true : nil
        case .color(let hex): return Slide.prefersLightText(on: hex)
        case nil: return nil
        }
    }

    public static func prefersLightText(on hex: String) -> Bool {
        let text = hex.hasPrefix("#") ? String(hex.dropFirst()) : hex
        guard text.count == 6, let value = UInt32(text, radix: 16) else { return false }
        func linear(_ shift: UInt32) -> Double {
            let c = Double((value >> shift) & 0xFF) / 255
            return c <= 0.03928 ? c / 12.92 : pow((c + 0.055) / 1.055, 2.4)
        }
        let luminance = 0.2126 * linear(16) + 0.7152 * linear(8) + 0.0722 * linear(0)
        // Contrast against white vs. near-black (#111827); pick the larger.
        return 1.05 / (luminance + 0.05) > (luminance + 0.05) / 0.0627
    }

    /// The block an uploaded clip stands in for: the first video, else the first picture
    /// (nil: the clip goes under the blocks). Same rule as the web slide view.
    public var clipBlockId: String? {
        if let video = blocks.first(where: { if case .video = $0 { true } else { false } }) { return video.id }
        return blocks.first(where: { if case .picture = $0 { true } else { false } })?.id
    }
}
