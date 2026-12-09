import Foundation
import Observation
import ForgeAPI
import ForgeCore
import ForgeLive

/// One lesson open in the Mac studio. Every change is an edit op: it applies at once on
/// the Mac (the same Rust code the server runs), then goes to the server in order. The
/// server is the truth: when someone else (or Claude) changed the same scene first, the
/// studio reloads and says so.
@MainActor
@Observable
public final class StudioDocument {
    public let lessonId: String
    public let title: String
    public private(set) var revision: Int
    public private(set) var publishedVersion: Int?
    public private(set) var lessonJSON: String
    public private(set) var lesson: StudioLesson
    /// Publish blockers from the server (unknown kits, anchors or cameras).
    public private(set) var issues: [String]
    public private(set) var saving = false
    public private(set) var lastSaved: Date?
    /// A problem or notice to show the author, cleared by the next edit.
    public var message: String?

    public var sceneId: String?
    public var beatIndex = 0
    public var elementId: String?

    private let api: StudioAPI
    private var queue: [StudioOp] = []

    public init(draft: Draft, title: String, api: StudioAPI) throws {
        let json = try Lessons.normalize(draft.lessonJSON)
        self.lessonId = draft.lessonId
        self.title = title
        self.revision = draft.revision
        self.publishedVersion = draft.publishedVersion
        self.lessonJSON = json
        self.lesson = try StudioLesson(json: json)
        self.issues = draft.issues
        self.api = api
        sceneId = lesson.scenes.first?.id
    }

    // MARK: Selection

    public var scene: StudioScene? { lesson.scene(sceneId) }

    public var beat: StudioBeat? {
        guard let scene, scene.beats.indices.contains(beatIndex) else { return nil }
        return scene.beats[beatIndex]
    }

    public var element: Element? {
        scene?.element(elementId)
    }

    /// What the stage shows at the selected beat.
    public var plan: BeatPlan? {
        guard let sceneId else { return nil }
        return try? Lessons.plan(lessonJSON, scene: sceneId, beat: beatIndex)
    }

    public func select(scene id: String, beat: Int = 0) {
        sceneId = id
        beatIndex = beat
        elementId = nil
    }

    private func keepSelectionValid() {
        if lesson.scene(sceneId) == nil { sceneId = lesson.scenes.first?.id }
        let count = scene?.beats.count ?? 0
        beatIndex = min(max(beatIndex, 0), max(count - 1, 0))
        if let elementId, scene?.element(elementId) == nil { self.elementId = nil }
    }

    /// True while edits are waiting to reach the server.
    public var hasUnsavedEdits: Bool { saving || !queue.isEmpty }

    // MARK: Editing

    /// Apply `ops` now and send them. Nothing changes if the Rust core refuses them.
    public func edit(_ ops: [StudioOp]) {
        guard !ops.isEmpty else { return }
        do {
            let result = try Lessons.apply(ops: try StudioOp.json(ops), to: lessonJSON)
            lessonJSON = result.lessonJSON
            lesson = try StudioLesson(json: result.lessonJSON)
            message = nil
            keepSelectionValid()
            queue += ops
            if !saving { Task { await send() } }
        } catch {
            message = Self.describe(error)
        }
    }

    public func edit(_ op: StudioOp) { edit([op]) }

    private func send() async {
        saving = true
        defer { saving = false }
        while !queue.isEmpty {
            let batch = Array(queue.prefix(200))
            queue.removeFirst(batch.count)
            do {
                let draft = try await api.apply(lessonId, base: revision, ops: batch)
                revision = draft.revision
                issues = draft.issues
                publishedVersion = draft.publishedVersion
                lastSaved = Date()
                // Take the server's copy when nothing else is waiting: it has anyone
                // else's edits to other scenes too.
                if queue.isEmpty { adopt(draft) }
            } catch let error as APIError where error.status == 409 {
                queue = []
                await reload()
                message = "Someone else changed this scene while you were editing. It's reloaded; make your change again."
            } catch {
                queue = []
                let why = Self.describe(error)
                await reload()
                message = "That change wasn't saved: \(why)"
            }
        }
    }

    private func adopt(_ draft: Draft) {
        guard let json = try? Lessons.normalize(draft.lessonJSON), let parsed = try? StudioLesson(json: json) else { return }
        revision = draft.revision
        issues = draft.issues
        publishedVersion = draft.publishedVersion
        lessonJSON = json
        lesson = parsed
        keepSelectionValid()
    }

    /// Re-read the draft from the server (after a conflict, or to see Claude's edits).
    public func reload() async {
        do {
            adopt(try await api.draft(lessonId))
        } catch {
            message = Self.describe(error)
        }
    }

    /// Publish the draft to learners. Waits for edits to save first.
    public func publish() async -> Bool {
        while hasUnsavedEdits { try? await Task.sleep(for: .milliseconds(150)) }
        do {
            let version = try await api.publish(lessonId, revision: revision)
            publishedVersion = version.number
            message = "Published version \(version.number). Learners get it from their next lesson start."
            return true
        } catch {
            message = Self.describe(error)
            return false
        }
    }

    static func describe(_ error: Error) -> String {
        if let error = error as? APIError { return error.message }
        let text = "\(error)"
        // Rust errors arrive as `Invalid(message: "...")`: show only the message.
        if let start = text.range(of: "message: \""), let end = text.range(of: "\"", options: .backwards), start.upperBound < end.lowerBound {
            return String(text[start.upperBound..<end.lowerBound])
        }
        return error.localizedDescription
    }

    // MARK: Scenes

    /// Add a scene after the selected one and select it.
    public func addScene(title: String, stage: Stage) {
        let id = lesson.newId(title)
        var scene = StudioScene(id: id, title: title, stage: stage, beats: [StudioBeat(id: lesson.newId("\(id)-b1"))])
        if stage.kind == .flat {
            scene.panel = Panel(layout: "title", dock: .full, blocks: [])
        }
        edit(.addScene(scene, after: sceneId))
        select(scene: id)
    }

    public func change(scene id: String, _ update: (inout StudioOp.SceneChange) -> Void) {
        var change = StudioOp.SceneChange(id: id)
        update(&change)
        edit(.updateScene(change))
    }

    public func removeScene(_ id: String) {
        guard lesson.scenes.count > 1 else {
            message = "A lesson needs at least one scene."
            return
        }
        edit(.removeScene(id))
    }

    /// Move a scene one place up (-1) or down (+1).
    public func moveScene(_ id: String, by step: Int) {
        guard let at = lesson.scenes.firstIndex(where: { $0.id == id }) else { return }
        let to = at + step
        guard lesson.scenes.indices.contains(to) else { return }
        var order = lesson.scenes.map(\.id)
        order.remove(at: at)
        order.insert(id, at: to)
        edit(.moveScene(id, after: to == 0 ? nil : order[to - 1]))
    }

    // MARK: Beats

    public func addBeat() {
        guard let scene else { return }
        let id = lesson.newId("\(scene.id)-b\(scene.beats.count + 1)")
        let after = beat?.id
        edit(.addBeat(scene: scene.id, StudioBeat(id: id), after: after))
        if let index = self.scene?.beats.firstIndex(where: { $0.id == id }) { beatIndex = index }
    }

    /// Change the selected beat.
    public func changeBeat(_ update: (inout StudioBeat) -> Void) {
        guard var beat else { return }
        update(&beat)
        if beat != self.beat { edit(.updateBeat(beat)) }
    }

    public func removeBeat() {
        guard let scene, let beat else { return }
        guard scene.beats.count > 1 else {
            message = "A scene needs at least one beat."
            return
        }
        edit(.removeBeat(beat.id))
    }

    public func moveBeat(by step: Int) {
        guard let scene, let beat else { return }
        let to = beatIndex + step
        guard scene.beats.indices.contains(to) else { return }
        var order = scene.beats.map(\.id)
        order.remove(at: beatIndex)
        order.insert(beat.id, at: to)
        edit(.moveBeat(beat.id, after: to == 0 ? nil : order[to - 1]))
        beatIndex = to
    }

    // MARK: Elements

    /// Add an element to the selected scene on `anchor`, show it from the selected beat
    /// on, and select it.
    public func addElement(_ type: Element.Kind, anchor: String) {
        guard let scene else { return }
        let base: String
        switch type {
        case .hotspot: base = "hotspot"
        case .label: base = "label"
        case .callout: base = "callout"
        }
        let id = lesson.newId("\(anchor)-\(base)")
        var ops: [StudioOp] = [.addElement(scene: scene.id, .new(type, id: id, anchor: anchor))]
        if var beat {
            beat.show = (beat.show ?? []) + [id]
            ops.append(.updateBeat(beat))
        }
        edit(ops)
        elementId = id
    }

    public func update(_ element: Element) {
        if element != self.scene?.element(element.id) { edit(.updateElement(element)) }
    }

    public func removeElement(_ id: String) {
        edit(.removeElement(id))
    }
}
