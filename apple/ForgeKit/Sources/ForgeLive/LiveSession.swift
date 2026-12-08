import Foundation
import Observation
import ForgeAPI
import ForgeCore

/// One device's view of a live Forge Immersive session: the lesson (downloaded once),
/// the latest pointer, and the beat plan to draw. Events arrive over SSE; while the
/// stream is down it polls every 5 seconds, so a lost event only delays an update.
@MainActor
@Observable
public final class LiveSession {
    public let sessionId: String
    public let api: LiveAPI

    public private(set) var state: LiveState?
    public private(set) var lesson: SessionLesson?
    public private(set) var outline: LessonOutline?
    public private(set) var pointer: Pointer?
    /// What the pointer shows, from the Rust core.
    public private(set) var plan: BeatPlan?
    public private(set) var streaming = false
    public private(set) var ended = false
    public var error: String?

    private var running: Task<Void, Never>?

    public init(sessionId: String, api: LiveAPI) {
        self.sessionId = sessionId
        self.api = api
    }

    public var isHost: Bool { state?.me.isHost ?? false }

    /// Download the lesson and state, then follow events until `stop()`.
    public func start() async {
        do {
            let fresh = try await api.state(sessionId)
            apply(state: fresh)
            if fresh.pointer != nil {
                let downloaded = try await api.lesson(sessionId)
                lesson = downloaded
                outline = try LessonOutline(json: downloaded.lessonJSON)
                replan()
            }
        } catch {
            self.error = error.localizedDescription
            return
        }
        running?.cancel()
        running = Task { [weak self] in await self?.follow() }
    }

    public func stop() {
        running?.cancel()
        running = nil
    }

    // MARK: Hosts

    public func move(scene: String, beat: Int, followMode: FollowMode? = nil) async {
        do {
            apply(state: try await api.move(sessionId, scene: scene, beat: beat, followMode: followMode))
        } catch {
            self.error = error.localizedDescription
        }
    }

    public func next() async {
        guard let pointer, let to = outline?.after(scene: pointer.sceneId, beat: pointer.beatIndex) else { return }
        await move(scene: to.scene, beat: to.beat)
    }

    public func previous() async {
        guard let pointer, let to = outline?.before(scene: pointer.sceneId, beat: pointer.beatIndex) else { return }
        await move(scene: to.scene, beat: to.beat)
    }

    public func setFollowMode(_ mode: FollowMode) async {
        guard let pointer else { return }
        await move(scene: pointer.sceneId, beat: pointer.beatIndex, followMode: mode)
    }

    public func end() async {
        do {
            apply(state: try await api.end(sessionId))
        } catch {
            self.error = error.localizedDescription
        }
        stop()
    }

    /// The plan for any beat of the lesson (the presenter's "next" preview, free mode).
    public func previewPlan(scene: String, beat: Int) -> BeatPlan? {
        guard let lesson else { return nil }
        return try? Lessons.plan(lesson.lessonJSON, scene: scene, beat: beat)
    }

    // MARK: Following

    private func follow() async {
        let sessionId = self.sessionId
        let poller = Task { [weak self] in
            var beats = 0
            while !Task.isCancelled {
                try? await Task.sleep(nanoseconds: 5_000_000_000)
                guard let self else { return }
                beats += 5
                if !self.streaming { await self.refresh() }
                if beats % 30 == 0 { try? await self.api.heartbeat(sessionId) }
            }
        }
        defer { poller.cancel() }
        try? await api.heartbeat(sessionId)
        let stream = api.events(sessionId) { [weak self] up in
            guard let self else { return }
            await self.setStreaming(up)
        }
        for await event in stream {
            if let pointer = event.pointer {
                take(pointer)
            }
            if event.version > (state?.version ?? 0) {
                await refresh()
            }
        }
    }

    private func setStreaming(_ up: Bool) {
        streaming = up
    }

    private func refresh() async {
        guard let fresh = try? await api.state(sessionId) else { return }
        apply(state: fresh)
    }

    private func apply(state fresh: LiveState) {
        if let current = state, fresh.version < current.version { return }
        state = fresh
        ended = !fresh.isLive
        if let pointer = fresh.pointer { take(pointer) }
        if ended { stop() }
    }

    private func take(_ next: Pointer) {
        if let pointer, next.seq < pointer.seq { return }
        let moved = pointer.map { ($0.sceneId, $0.beatIndex) != (next.sceneId, next.beatIndex) } ?? true
        pointer = next
        if moved || plan == nil { replan() }
    }

    private func replan() {
        guard let pointer, let lesson else { return }
        do {
            plan = try Lessons.plan(lesson.lessonJSON, scene: pointer.sceneId, beat: pointer.beatIndex)
        } catch {
            self.error = error.localizedDescription
        }
    }
}
