import Foundation
import ForgeAPI
import ForgeCore
import ForgeLive

// Phase 5: lessons taken on your own (backend/apps/learning, apps/builder;
// docs/forge-immersive.md).

/// `GET enrollments/me`: a course the learner is enrolled in, with what's next.
public struct MyEnrollment: Codable, Sendable, Equatable, Identifiable {
    public struct CourseRef: Codable, Sendable, Equatable {
        public var id: String
        public var title: String
    }

    public struct NextLesson: Codable, Sendable, Equatable {
        public var id: String
        public var title: String
        public var moduleTitle: String?
        public var estimatedMinutes: Int?
    }

    public var id: String
    public var courseId: String
    public var progressPct: Int
    public var dueAt: String?
    public var completedAt: String?
    /// True when the company assigned it (as opposed to a course the learner opened).
    public var assigned: Bool?
    public var lastActivityAt: String?
    public var createdAt: String?
    public var course: CourseRef
    public var nextLesson: NextLesson?
}

/// `GET courses/<id>`: the course outline with what this learner has done.
public struct CourseOutline: Codable, Sendable, Equatable, Identifiable {
    public struct LessonSummary: Codable, Sendable, Equatable, Identifiable {
        public var id: String
        public var title: String
        public var contentType: String
        public var estimatedMinutes: Int?
        public var hasQuiz: Bool?
        public var completed: Bool?
        public var alternativeFor: String?

        public init(id: String, title: String, contentType: String, estimatedMinutes: Int? = nil) {
            self.id = id
            self.title = title
            self.contentType = contentType
            self.estimatedMinutes = estimatedMinutes
        }

        /// Slide lessons (format 1 decks and Forge Immersive lessons): the lessons that
        /// can be saved whole for offline use.
        public var playsInApp: Bool { contentType == "slides" }
        /// Everything the iPad plays itself. Only a plain web link (a document, a page on
        /// another site) still opens in Safari.
        public var opensInApp: Bool {
            ["slides", "video", "game", "scorm", "cmi5", "unity", "quiz"].contains(contentType)
        }
    }

    public struct Module: Codable, Sendable, Equatable, Identifiable {
        public var id: String
        public var title: String
        public var lessons: [LessonSummary]
    }

    /// The learner's enrollment, when they have one.
    public struct Enrollment: Codable, Sendable, Equatable {
        public var progressPct: Double?
    }

    public var id: String
    public var title: String
    public var summary: String?
    public var availableOffline: Bool?
    /// draft or published. Only a published course can be started.
    public var status: String?
    public var enrollment: Enrollment?
    public var modules: [Module]

    public var lessons: [LessonSummary] { modules.flatMap(\.lessons) }
}

/// `GET builder/lessons/<id>/published`: the learner copy of a lesson, kept as JSON text
/// for the Rust core. Format 1 decks are upgraded to format 2 by `Lessons.normalize`.
public struct PublishedLesson: Codable, Sendable, Equatable {
    public var lessonId: String
    public var version: Int
    public var lessonJSON: String
    /// Slide decks only: recorded narration by slide id (`asset:<uuid>` audio).
    public var narration: [String: String]?
    /// Slide decks only: an uploaded video clip by slide id, shown instead of its picture.
    public var clips: [String: String]?

    public init(lessonId: String, version: Int, lessonJSON: String, narration: [String: String]? = nil, clips: [String: String]? = nil) {
        self.lessonId = lessonId
        self.version = version
        self.lessonJSON = lessonJSON
        self.narration = narration
        self.clips = clips
    }

    /// The slide deck, when this is a format 1 lesson (most courses).
    public var slideDeck: SlideDeck? { SlideDeck.parse(lessonJSON) }

    /// Every stored file the lesson shows or plays, for saving it offline.
    public var assetRefs: Set<String> {
        var refs = Set((narration ?? [:]).values).union((clips ?? [:]).values)
        for slide in slideDeck?.slides ?? [] {
            if case .picture(let ref, _)? = slide.background { refs.insert(ref) }
            for block in slide.blocks {
                if case .picture(_, let ref, _) = block { refs.insert(ref) }
            }
        }
        return refs.filter { AssetRef.id($0) != nil }
    }

    public init(data: Data) throws {
        guard
            let object = try JSONSerialization.jsonObject(with: data) as? [String: Any],
            let deck = object["deck"] as? [String: Any],
            let version = object["version"] as? Int
        else {
            throw APIError(status: 0, message: "The lesson didn't download correctly.")
        }
        let lessonId = (object["lessonId"] as? String) ?? ""
        let text = try JSONSerialization.data(withJSONObject: deck, options: [.sortedKeys])
        self.init(
            lessonId: lessonId,
            version: version,
            lessonJSON: String(decoding: text, as: UTF8.self),
            narration: object["narration"] as? [String: String],
            clips: object["clips"] as? [String: String]
        )
    }
}

/// `POST` / `GET builder/lessons/<id>/beats`: how the learner did on an activity. The
/// first answer settles the XP, so the answer key comes back from then on, with the
/// hidden elements a hunt's targets point at (`reveal`) for the player to show.
public struct BeatAttemptResult: Decodable, Sendable, Equatable {
    public struct Award: Decodable, Sendable, Equatable {
        public var awarded: Int?
    }

    public var beatId: String
    public var kind: String
    public var firstPassed: Bool?
    public var passed: Bool
    public var attempts: Int
    public var xpAwarded: Int
    public var result: Grade
    public var sceneId: String?
    public var reveal: [Element]
    public var award: Award?
}

/// `POST lessons/<id>/complete`.
public struct Completion: Decodable, Sendable, Equatable {
    public var progressPct: Int
    public var completed: Bool
    public var firstCompletion: Bool
}

/// `GET /api/me/progress`: the learner's own score card (XP, level, streak, crew).
/// Computed on the server from the XP ledger; the app only shows it.
public struct ScoreCard: Codable, Sendable, Equatable {
    public struct Crew: Codable, Sendable, Equatable {
        public var id: String
        public var name: String
        public var isLead: Bool
        public var rank: Int?
        public var score: Double
    }

    public var totalXp: Int
    public var todayXp: Int
    public var level: Int
    public var xpIntoLevel: Int
    /// XP the whole current level costs, so `xpIntoLevel / xpToNext` fills the bar.
    public var xpToNext: Int
    public var streakDays: Int
    /// The last 14 days, oldest first; the last one is today.
    public var strip: [Bool]
    public var crew: Crew?

    public var levelFraction: Double {
        xpToNext > 0 ? min(1, Double(xpIntoLevel) / Double(xpToNext)) : 0
    }
}

extension MyEnrollment {
    /// Which course Home offers to continue: the unfinished one with a next lesson that
    /// was touched most recently. Same rule as the web Home
    /// (pickContinueEnrollment in apps/learner/src/app/pages/home/home.models.ts).
    public static func toContinue(_ items: [MyEnrollment]) -> MyEnrollment? {
        // ISO 8601 strings in UTC sort the same as the times they name, so comparing
        // the text is enough here.
        items.filter { $0.completedAt == nil && $0.nextLesson != nil }
            .max { $0.activityStamp < $1.activityStamp }
    }

    /// When the learner last did anything in this course; when they enrolled if never.
    var activityStamp: String { lastActivityAt ?? createdAt ?? "" }

    /// Due date as a Date (the API sends ISO 8601, with or without fractional seconds).
    public var dueDate: Date? {
        guard let dueAt else { return nil }
        return ISO8601DateFormatter.forge.date(from: dueAt) ?? ISO8601DateFormatter.forgeFractional.date(from: dueAt)
    }
}

extension ISO8601DateFormatter {
    nonisolated(unsafe) public static let forge = ISO8601DateFormatter()
    nonisolated(unsafe) public static let forgeFractional: ISO8601DateFormatter = {
        let f = ISO8601DateFormatter()
        f.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        return f
    }()
}

/// The learner endpoints the iPhone and iPad app calls.
public struct LearnAPI: Sendable {
    public let client: APIClient

    public init(client: APIClient) {
        self.client = client
    }

    public func enrollments() async throws -> [MyEnrollment] {
        try await client.send(.get("enrollments/me"))
    }

    public func course(_ id: String) async throws -> CourseOutline {
        try await client.send(.get("courses/\(id)"))
    }

    public func published(_ lessonId: String) async throws -> PublishedLesson {
        try PublishedLesson(data: try await client.data(.get("builder/lessons/\(lessonId)/published")))
    }

    public func attempts(_ lessonId: String) async throws -> [BeatAttemptResult] {
        try await client.send(.get("builder/lessons/\(lessonId)/beats"))
    }

    public func answer(_ lessonId: String, _ body: BeatAnswerBody) async throws -> BeatAttemptResult {
        try await client.send(try .post("builder/lessons/\(lessonId)/beats", body))
    }

    public func scoreCard() async throws -> ScoreCard {
        try await client.send(.get("me/progress"))
    }

    public func complete(_ lessonId: String) async throws -> Completion {
        struct Empty: Encodable {}
        return try await client.send(try .post("lessons/\(lessonId)/complete", Empty()))
    }
}
