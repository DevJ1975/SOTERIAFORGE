import Foundation
import ForgeAPI

// The lesson endpoints behind the web learner's lesson page
// (apps/learner/src/app/pages/lesson/lesson.component.ts and its children), so the iPad
// plays every lesson type itself instead of sending people to the website.
//
// Shapes follow the zod schemas in libs/shared/src/lib/schemas/learning.ts, which a
// contract test keeps in step with backend/openapi.json. Fields the app doesn't use are
// left out; optional ones are optional so an older server never breaks decoding.

/// `GET lessons/<id>`: one lesson, with its quiz (learner copy: no answer key).
public struct LessonDetail: Codable, Sendable, Equatable, Identifiable {
    public struct KeyPoint: Codable, Sendable, Equatable {
        public var title: String
        public var body: String?
    }

    public struct Alternative: Codable, Sendable, Equatable, Identifiable {
        public var id: String
        public var title: String
    }

    public struct Progress: Codable, Sendable, Equatable {
        public var completedAt: String?
        public var score: Int?
    }

    public var id: String
    public var courseId: String
    public var moduleId: String?
    public var moduleTitle: String?
    public var moduleLabel: String?
    public var title: String
    /// slides, video, scorm, cmi5, unity, game, link, document... (CONTENT_TYPES).
    public var contentType: String
    public var assetRef: String
    public var externalUrl: String
    public var estimatedMinutes: Int?
    public var xpReward: Int?
    public var keyPoints: [KeyPoint]?
    public var transcript: String?
    /// Accessible stand-ins (a simulator's text version): finishing one counts.
    public var alternatives: [Alternative]?
    public var quiz: LessonQuiz?
    public var progress: Progress?

    public var completed: Bool { progress?.completedAt != nil }

    /// `asset:<uuid>` -> the uuid, for lessons whose file is stored on Forge.
    public var assetId: String? { AssetRef.id(assetRef) }

    /// A `game` lesson plays the card game its asset ref names; anything else in that
    /// field (an old external link) falls back to opening the link.
    public var gameId: String? {
        guard contentType == "game" else { return nil }
        let id = assetRef.trimmingCharacters(in: .whitespaces)
        return UUID(uuidString: id) == nil ? nil : id
    }
}

/// A lesson's questions. `check`: one at a time, graded as you go. `graded`: answer
/// them all, then submit once (attempts may be limited).
public struct LessonQuiz: Codable, Sendable, Equatable, Identifiable {
    public struct Answered: Codable, Sendable, Equatable {
        public var firstCorrect: Bool
        public var solved: Bool
    }

    public var id: String
    public var title: String
    public var mode: String
    public var passThreshold: Int
    public var maxAttempts: Int?
    public var questions: [Question]
    /// Check mode: what this learner already answered, by question id.
    public var answered: [String: Answered]?

    public var isCheck: Bool { mode == "check" }
}

public struct Question: Codable, Sendable, Equatable, Identifiable {
    /// A picture on a question, an answer or a matching item: an `asset:` ref (shown
    /// through `AssetStore`, so a saved course shows it offline) or an https link, and
    /// what it shows. Many Forge learners read little; pictures carry the question.
    public struct Picture: Codable, Sendable, Equatable, Hashable {
        public var src: String
        public var alt: String

        public init(src: String, alt: String) {
            self.src = src
            self.alt = alt
        }
    }

    public struct Option: Codable, Sendable, Equatable, Identifiable, Hashable {
        public var id: String
        /// Blank when the option is a picture; `name` reads its description instead.
        public var text: String
        public var image: Picture?

        /// What the option is called: its words, or its picture's description.
        public var name: String { text.isEmpty ? (image?.alt ?? "") : text }
    }

    public struct Matching: Codable, Sendable, Equatable {
        public var left: [String]
        public var right: [String]
        /// Pictures by item text. A pictured left item becomes a photo the learner drops
        /// (or taps) the right-hand word onto.
        public var images: [String: Picture]?
    }

    public var id: String
    /// mcq, multi_select, true_false, ordering, matching, fill_in.
    public var type: String
    public var prompt: String
    public var points: Int
    public var options: [Option]
    public var matching: Matching?
    /// A photo of what the question is about.
    public var image: Picture?
    /// A recorded Coach Ray clip reading the question and its answers aloud. Without
    /// one, the Listen button uses the device's own voice.
    public var audio: String?

    /// What Listen says when there's no clip: the question, then each answer with its
    /// letter ("A: ... B: ..."), pictures by their description. Same as the web
    /// (knowledge-check.component.ts `speech`).
    public var speech: String {
        var parts = [prompt]
        switch type {
        case "matching":
            let left = matching?.left ?? []
            let images = matching?.images ?? [:]
            if !left.isEmpty { parts.append(left.map { images[$0]?.alt ?? $0 }.joined(separator: ". ")) }
            if let right = matching?.right, !right.isEmpty { parts.append(right.joined(separator: ". ")) }
        case "ordering":
            parts.append(options.enumerated().map { "\($0.offset + 1): \($0.element.name)" }.joined(separator: ". "))
        case "fill_in":
            break
        default:
            parts.append(options.enumerated().map { index, option in
                "\(Character(UnicodeScalar(65 + index)!)): \(option.name)"
            }.joined(separator: ". "))
        }
        return parts.filter { !$0.trimmingCharacters(in: .whitespaces).isEmpty }.joined(separator: ". ")
    }
}

/// One answer, as the API takes it: option ids for choices, `"left:right"` pairs for
/// matching, `text` for fill-in, `order` for ordering.
public struct QuestionAnswer: Codable, Sendable, Equatable {
    public var questionId: String
    public var selectedOptionIds: [String]?
    public var text: String?
    public var order: [String]?

    public init(questionId: String, selectedOptionIds: [String]? = nil, text: String? = nil, order: [String]? = nil) {
        self.questionId = questionId
        self.selectedOptionIds = selectedOptionIds
        self.text = text
        self.order = order
    }

    /// Enough to send: something picked, typed or ordered.
    public var isComplete: Bool {
        !(selectedOptionIds ?? []).isEmpty || !(text ?? "").trimmingCharacters(in: .whitespaces).isEmpty || !(order ?? []).isEmpty
    }
}

/// What a first completion earned (the award overlay): XP, level, streak, badges.
public struct Award: Codable, Sendable, Equatable {
    public struct Badge: Codable, Sendable, Equatable, Identifiable {
        public var id: String
        public var name: String
        public var icon: String
    }

    public var awarded: Int
    public var totalXp: Int
    public var level: Int
    public var leveledUp: Bool
    public var streakDays: Int
    public var streakExtended: Bool
    public var badges: [Badge]
}

/// `POST lessons/<id>/check`: one check-mode answer graded.
public struct CheckResult: Codable, Sendable, Equatable {
    public var questionId: String
    public var correct: Bool
    public var firstTry: Bool
    public var solved: Bool
    public var feedback: String?
    public var completion: LessonCompletion?
}

/// `POST lessons/<id>/attempts`: a graded quiz scored.
public struct AttemptResult: Codable, Sendable, Equatable {
    public struct PerQuestion: Codable, Sendable, Equatable {
        public var questionId: String
        public var correct: Bool
        public var awardedPoints: Int
    }

    public var earnedPoints: Int
    public var totalPoints: Int
    public var scorePct: Int
    public var passed: Bool
    public var perQuestion: [PerQuestion]
    public var attemptsUsed: Int
    public var attemptsRemaining: Int?
    public var completion: LessonCompletion?
}

/// `POST lessons/<id>/complete` and the completion part of the other answers. The
/// plain `Completion` (LearnModels.swift) is what the offline outbox keeps.
public struct LessonCompletion: Codable, Sendable, Equatable {
    /// Course progress after this lesson, 0-100.
    public var progressPct: Int
    /// The whole course is finished (not just this lesson).
    public var completed: Bool
    public var firstCompletion: Bool
    /// Only on a first completion; a replay never pays twice.
    public var award: Award?
}

/// `GET games/<id>`: a card game and its no-code config (libs/games card-game.model.ts).
public struct GameDetail: Codable, Sendable, Equatable {
    public var id: String
    public var title: String
    public var config: JSONObject
}

/// `POST lessons/<id>/activity`: the server's grade of a game run.
public struct ActivityResult: Codable, Sendable, Equatable {
    public struct Item: Codable, Sendable, Equatable {
        public var id: String
        public var correct: Bool
        /// The right answer(s); empty until the lesson is complete.
        public var expected: [String]
        public var feedback: String?
    }

    public struct Grade: Codable, Sendable, Equatable {
        public var kind: String
        public var totalItems: Int
        public var correctCount: Int
        /// 0-100; nil for flip_reveal, which only counts finishing. A Double because the
        /// grader may send 66.7 for two of three.
        public var score: Double?
        public var passMark: Double?
        public var passed: Bool
        /// A safety-critical item was answered the unsafe way: never a pass.
        public var unsafe: Bool
        public var items: [Item]
    }

    public var result: Grade
    public var completion: LessonCompletion?
}

/// `GET assets/<id>/url`: a short-lived signed link to a stored file.
public struct AssetLink: Codable, Sendable, Equatable {
    public var url: String
    public var expiresIn: Int
}

/// `asset:<uuid>` references, as lessons and decks store them.
public enum AssetRef {
    public static func id(_ ref: String) -> String? {
        guard ref.hasPrefix("asset:") else { return nil }
        let id = String(ref.dropFirst("asset:".count))
        return UUID(uuidString: id) == nil ? nil : id
    }
}

/// Free-form JSON (game configs), decoded without a fixed schema.
public typealias JSONObject = [String: JSONAny]

/// A JSON value of any shape. Small on purpose: the game screens read what they need.
public enum JSONAny: Codable, Sendable, Equatable {
    case null
    case bool(Bool)
    case number(Double)
    case string(String)
    case array([JSONAny])
    case object([String: JSONAny])

    public init(from decoder: Decoder) throws {
        let c = try decoder.singleValueContainer()
        if c.decodeNil() { self = .null }
        else if let v = try? c.decode(Bool.self) { self = .bool(v) }
        else if let v = try? c.decode(Double.self) { self = .number(v) }
        else if let v = try? c.decode(String.self) { self = .string(v) }
        else if let v = try? c.decode([JSONAny].self) { self = .array(v) }
        else { self = .object(try c.decode([String: JSONAny].self)) }
    }

    public func encode(to encoder: Encoder) throws {
        var c = encoder.singleValueContainer()
        switch self {
        case .null: try c.encodeNil()
        case .bool(let v): try c.encode(v)
        case .number(let v): try c.encode(v)
        case .string(let v): try c.encode(v)
        case .array(let v): try c.encode(v)
        case .object(let v): try c.encode(v)
        }
    }

    public subscript(key: String) -> JSONAny? {
        if case .object(let o) = self { return o[key] }
        return nil
    }

    public var string: String? { if case .string(let s) = self { s } else { nil } }
    public var number: Double? { if case .number(let n) = self { n } else { nil } }
    public var bool: Bool? { if case .bool(let b) = self { b } else { nil } }
    public var array: [JSONAny] { if case .array(let a) = self { a } else { [] } }
}

extension LearnAPI {
    public func lesson(_ id: String) async throws -> LessonDetail {
        try await client.send(.get("lessons/\(id)"))
    }

    /// Finish a lesson. `score` only for kinds that report one themselves.
    public func completeLesson(_ id: String) async throws -> LessonCompletion {
        struct Empty: Encodable {}
        return try await client.send(try .post("lessons/\(id)/complete", Empty()))
    }

    /// Seconds the lesson was open and on screen since the last report (seat time, which
    /// some courses require before they count as done).
    public func seatTime(_ id: String, seconds: Int) async throws {
        struct Body: Encodable { let seconds: Int }
        try await client.sendIgnoringBody(try .post("lessons/\(id)/time", Body(seconds: seconds)))
    }

    public func check(_ lessonId: String, _ answer: QuestionAnswer) async throws -> CheckResult {
        try await client.send(try .post("lessons/\(lessonId)/check", answer))
    }

    /// `key` makes a resend after a dropped connection safe: the server answers with the
    /// first result instead of spending another attempt.
    public func submitQuiz(_ lessonId: String, _ answers: [QuestionAnswer], key: String) async throws -> AttemptResult {
        struct Body: Encodable { let responses: [QuestionAnswer] }
        var endpoint = try Endpoint.post("lessons/\(lessonId)/attempts", Body(responses: answers))
        endpoint.headers["Idempotency-Key"] = key
        return try await client.send(endpoint)
    }

    public func game(_ id: String) async throws -> GameDetail {
        try await client.send(.get("games/\(id)"))
    }

    public func submitActivity(_ lessonId: String, responses: ActivityResponses) async throws -> ActivityResult {
        struct Body: Encodable { let responses: ActivityResponses }
        return try await client.send(try .post("lessons/\(lessonId)/activity", Body(responses: responses)))
    }

    public func assetLink(_ assetId: String) async throws -> AssetLink {
        try await client.send(.get("assets/\(assetId)/url"))
    }

    /// The bytes of a stored file, through the API (for keeping it on the device).
    public func assetFile(_ assetId: String) async throws -> Data {
        try await client.data(.get("assets/\(assetId)/file"))
    }

    public func slideAnswers(_ lessonId: String) async throws -> [SlideAnswer] {
        try await client.send(.get("builder/lessons/\(lessonId)/answers"))
    }

    public func answerSlide(_ lessonId: String, blockId: String, choiceIds: [String]) async throws -> SlideAnswer {
        struct Body: Encodable {
            let blockId: String
            let choiceIds: [String]
        }
        return try await client.send(try .post("builder/lessons/\(lessonId)/answers", Body(blockId: blockId, choiceIds: choiceIds)))
    }
}
