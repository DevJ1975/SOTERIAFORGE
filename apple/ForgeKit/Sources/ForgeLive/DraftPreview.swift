import Foundation
import Observation
#if canImport(FoundationNetworking)
import FoundationNetworking
#endif
import ForgeAPI
import ForgeCore

// The Mac's draft preview: a Forge Immersive draft that reloads as it changes, so the
// author sees Claude's edits (through the Forge MCP) land scene by scene.

/// `GET builder/immersive`: a lesson with a Forge Immersive draft.
public struct DraftLesson: Decodable, Sendable, Equatable, Identifiable {
    public var lessonId: String
    public var title: String
    public var courseTitle: String
    public var revision: Int
    public var publishedVersion: Int?
    public var updatedAt: String

    public var id: String { lessonId }
}

/// `GET builder/lessons/<id>/deck`: the draft itself.
public struct Draft: Sendable, Equatable {
    public var lessonId: String
    public var revision: Int
    public var publishedVersion: Int?
    public var lessonJSON: String
    /// Publish blockers (unknown kits, anchors or cameras).
    public var issues: [String]

    public init(data: Data) throws {
        guard
            let object = try JSONSerialization.jsonObject(with: data) as? [String: Any],
            let deck = object["deck"] as? [String: Any],
            let lessonId = object["lessonId"] as? String,
            let revision = object["revision"] as? Int
        else {
            throw APIError(status: 0, message: "The draft didn't download correctly.")
        }
        let text = try JSONSerialization.data(withJSONObject: deck, options: [.sortedKeys])
        self.lessonId = lessonId
        self.revision = revision
        self.publishedVersion = object["publishedVersion"] as? Int
        self.lessonJSON = String(decoding: text, as: UTF8.self)
        let issues = object["issues"] as? [[String: Any]] ?? []
        self.issues = issues.compactMap { $0["message"] as? String }
    }

    /// True for a Forge Immersive lesson (format 2); slide decks preview in Forge admin.
    public var isImmersive: Bool {
        guard
            let object = try? JSONSerialization.jsonObject(with: Data(lessonJSON.utf8)) as? [String: Any]
        else { return false }
        return object["format"] as? Int == 2
    }
}

extension LiveAPI {
    public func drafts() async throws -> [DraftLesson] {
        try await client.send(.get("builder/immersive"))
    }

    /// The draft, or nil while it is still at `since` (a 204: nothing new).
    public func draft(_ lessonId: String, since: Int? = nil) async throws -> Draft? {
        let path = since.map { "builder/lessons/\(lessonId)/deck?since=\($0)" } ?? "builder/lessons/\(lessonId)/deck"
        let data = try await client.data(.get(path))
        return data.isEmpty ? nil : try Draft(data: data)
    }
}

/// One draft, kept current: polls every two seconds and reloads when the revision moves.
/// The author's place (scene and beat) is kept when it still exists.
@MainActor
@Observable
public final class DraftPreview {
    public let lessonId: String
    public private(set) var draft: Draft?
    public private(set) var outline: LessonOutline?
    public private(set) var scene: String?
    public private(set) var beat = 0
    public private(set) var plan: BeatPlan?
    /// When the draft last changed while open, for the "updated" banner.
    public private(set) var changedAt: Date?
    public var error: String?

    private let api: LiveAPI
    private var poller: Task<Void, Never>?

    public init(lessonId: String, api: LiveAPI) {
        self.lessonId = lessonId
        self.api = api
    }

    public func start() async {
        await refresh(initial: true)
        poller?.cancel()
        poller = Task { [weak self] in
            while !Task.isCancelled {
                try? await Task.sleep(nanoseconds: 2_000_000_000)
                guard let self else { return }
                await self.refresh(initial: false)
            }
        }
    }

    public func stop() {
        poller?.cancel()
        poller = nil
    }

    public func show(scene: String, beat: Int = 0) {
        self.scene = scene
        self.beat = beat
        replan()
    }

    public func next() {
        guard let outline, let scene, let to = outline.after(scene: scene, beat: beat) else { return }
        show(scene: to.scene, beat: to.beat)
    }

    public func previous() {
        guard let outline, let scene, let to = outline.before(scene: scene, beat: beat) else { return }
        show(scene: to.scene, beat: to.beat)
    }

    private func refresh(initial: Bool) async {
        do {
            guard let fresh = try await api.draft(lessonId, since: draft?.revision) else { return }
            apply(fresh, announce: !initial)
            error = nil
        } catch {
            self.error = error.localizedDescription
        }
    }

    private func apply(_ fresh: Draft, announce: Bool) {
        draft = fresh
        if announce { changedAt = Date() }
        guard fresh.isImmersive else {
            outline = nil
            plan = nil
            error = "This lesson is a slide deck. Preview it in Forge admin."
            return
        }
        outline = try? LessonOutline(json: fresh.lessonJSON)
        guard let outline else { return }
        if let scene, let found = outline.scene(scene) {
            beat = min(beat, found.beatCount - 1)
        } else {
            scene = outline.scenes.first?.id
            beat = 0
        }
        replan()
    }

    private func replan() {
        guard let draft, let scene else {
            plan = nil
            return
        }
        do {
            plan = try Lessons.plan(draft.lessonJSON, scene: scene, beat: beat)
        } catch {
            plan = nil
            self.error = error.localizedDescription
        }
    }
}
