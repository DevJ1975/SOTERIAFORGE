import Foundation
import ForgeAPI
import ForgeCore
import ForgeLearn
import ForgeLive

/// The endpoints the Mac studio calls. Drafts, ops and publishing are the same ones
/// Claude uses through the Forge MCP, so both see each other's edits.
public struct StudioAPI: Sendable {
    public let client: APIClient

    public init(client: APIClient) {
        self.client = client
    }

    public var live: LiveAPI { LiveAPI(client: client) }

    /// Lessons with a Forge Immersive draft, newest edit first.
    public func drafts() async throws -> [DraftLesson] {
        try await live.drafts()
    }

    public func draft(_ lessonId: String) async throws -> Draft {
        try Draft(data: try await client.data(.get("builder/lessons/\(lessonId)/deck")))
    }

    /// Every scene kit, whole, from the server's library.
    public func kits() async throws -> [SceneKitInfo] {
        let data = try await client.data(.get("builder/kits"))
        guard let list = try JSONSerialization.jsonObject(with: data) as? [Any] else { return [] }
        return list.compactMap { item in
            guard let text = try? JSONSerialization.data(withJSONObject: item) else { return nil }
            return try? SceneKitInfo(json: String(decoding: text, as: UTF8.self))
        }
    }

    /// Start a draft on a slide lesson that has none (`revision` 0).
    public func create(_ lessonId: String, lessonJSON: String) async throws -> Draft {
        let body = "{\"deck\":\(lessonJSON),\"revision\":0}"
        let endpoint = Endpoint("PUT", "builder/lessons/\(lessonId)/deck", body: Data(body.utf8))
        return try Draft(data: try await client.data(endpoint))
    }

    /// Send edits made against `base`. Throws `APIError` 409 when someone else changed
    /// the same scene since: reload and redo.
    public func apply(_ lessonId: String, base: Int, ops: [StudioOp]) async throws -> Draft {
        let body = "{\"baseRevision\":\(base),\"ops\":\(try StudioOp.json(ops))}"
        let endpoint = Endpoint("POST", "builder/lessons/\(lessonId)/ops", body: Data(body.utf8))
        return try Draft(data: try await client.data(endpoint))
    }

    public struct Version: Decodable, Sendable, Equatable {
        public var number: Int
        public var publishedAt: String
    }

    /// Publish the draft at `revision` to learners. A person does this, never Claude.
    public func publish(_ lessonId: String, revision: Int) async throws -> Version {
        struct Body: Encodable { let revision: Int }
        return try await client.send(try .post("builder/lessons/\(lessonId)/publish", Body(revision: revision)))
    }

    // MARK: Adding a lesson

    public func courses() async throws -> [StudioCourse] {
        try await client.send(.get("courses"))
    }

    public func course(_ id: String) async throws -> CourseOutline {
        try await client.send(.get("courses/\(id)"))
    }

    public struct NewLesson: Decodable, Sendable {
        public var id: String
        public var title: String
    }

    /// A new slide lesson at the end of `module`.
    public func addLesson(module: String, title: String, order: Int) async throws -> NewLesson {
        struct Body: Encodable {
            let title: String
            let contentType = "slides"
            let order: Int
        }
        return try await client.send(try .post("modules/\(module)/lessons", Body(title: title, order: order)))
    }

    // MARK: Hazard Boards

    public func boards() async throws -> [HazardBoardSummary] {
        try await live.boards()
    }

    public func board(_ id: String) async throws -> HazardBoardDoc {
        try await client.send(.get("engage/boards/\(id)"))
    }

    public func save(_ board: HazardBoardDoc) async throws -> HazardBoardDoc {
        let body = try JSONEncoder().encode(board)
        if let id = board.id {
            return try await client.send(Endpoint("PUT", "engage/boards/\(id)", body: body))
        }
        return try await client.send(Endpoint("POST", "engage/boards", body: body))
    }

    public func deleteBoard(_ id: String) async throws {
        try await client.sendIgnoringBody(Endpoint("DELETE", "engage/boards/\(id)"))
    }
}
