import Foundation
import ForgeAPI

// Training programs (course folders, PR 132): Forklift Operator, Forge Manufacturing,
// Hazard Communication... A folder only groups courses; progress still comes from
// enrollments, so the app joins the two itself, the way the web Courses page does
// (apps/learner/src/app/pages/folders/course-folders.ts).

/// `GET course-folders`: one training program and its courses in teaching order.
public struct CourseFolder: Codable, Sendable, Hashable, Identifiable {
    public struct Entry: Codable, Sendable, Hashable, Identifiable {
        public var courseId: String
        /// Why this course is here or what to do first, from the author.
        public var note: String
        /// The course's lessons added up; nil when no lesson has an estimate.
        public var minutes: Int?
        public var id: String { courseId }
    }

    public var id: String
    public var slug: String
    public var title: String
    public var summary: String
    /// "Before you start": one point per line.
    public var intro: String
    /// The preview: an `asset:<uuid>` video (or a still picture), "" without one.
    public var trailerRef: String
    /// "video", "image", or "" when there's no preview.
    public var trailerKind: String
    public var posterRef: String
    public var courses: [Entry]

    /// The intro as separate points (the web shows each line as a bullet).
    public var introPoints: [String] {
        intro.split(separator: "\n").map { $0.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty }
    }

    /// Minutes for the whole program, when every course has an estimate.
    public var totalMinutes: Int? {
        let all = courses.compactMap(\.minutes)
        return all.count == courses.count && !all.isEmpty ? all.reduce(0, +) : nil
    }
}

/// `GET courses`: a course the learner can open (whether or not they've started it).
public struct CatalogCourse: Codable, Sendable, Equatable, Identifiable {
    public var id: String
    public var title: String
    public var summary: String?
}

extension LearnAPI {
    public func courseFolders() async throws -> [CourseFolder] {
        try await client.send(.get("course-folders"))
    }

    public func catalog() async throws -> [CatalogCourse] {
        try await client.send(.get("courses"))
    }

    /// Start a published course. Safe to repeat: progress is never reset.
    public func enroll(_ courseId: String) async throws {
        struct Empty: Encodable {}
        try await client.sendIgnoringBody(try .post("courses/\(courseId)/enroll", Empty()))
    }
}
