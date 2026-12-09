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

        /// Slide lessons (format 1 decks and Forge Immersive lessons) play in the app.
        public var playsInApp: Bool { contentType == "slides" }
    }

    public struct Module: Codable, Sendable, Equatable, Identifiable {
        public var id: String
        public var title: String
        public var lessons: [LessonSummary]
    }

    public var id: String
    public var title: String
    public var summary: String?
    public var availableOffline: Bool?
    public var modules: [Module]

    public var lessons: [LessonSummary] { modules.flatMap(\.lessons) }
}

/// `GET builder/lessons/<id>/published`: the learner copy of a lesson, kept as JSON text
/// for the Rust core. Format 1 decks are upgraded to format 2 by `Lessons.normalize`.
public struct PublishedLesson: Codable, Sendable, Equatable {
    public var lessonId: String
    public var version: Int
    public var lessonJSON: String

    public init(lessonId: String, version: Int, lessonJSON: String) {
        self.lessonId = lessonId
        self.version = version
        self.lessonJSON = lessonJSON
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
        self.init(lessonId: lessonId, version: version, lessonJSON: String(decoding: text, as: UTF8.self))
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

    public func complete(_ lessonId: String) async throws -> Completion {
        struct Empty: Encodable {}
        return try await client.send(try .post("lessons/\(lessonId)/complete", Empty()))
    }
}
