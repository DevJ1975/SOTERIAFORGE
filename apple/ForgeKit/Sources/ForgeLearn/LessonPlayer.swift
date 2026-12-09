import Foundation
import Observation
import ForgeAPI
import ForgeCore
import ForgeLive

/// A lesson taken on your own, online or offline. Steps through scenes and beats, sends
/// activity answers (queued while offline), shows what a hunt missed once the server has
/// graded it, and completes the lesson at the end.
@MainActor
@Observable
public final class LessonPlayer {
    public let lessonId: String
    public let title: String
    public private(set) var lessonJSON: String?
    public private(set) var outline: LessonOutline?
    public private(set) var scene: String?
    public private(set) var beat = 0
    public private(set) var plan: BeatPlan?
    /// Graded attempts by beat id.
    public private(set) var attempts: [String: BeatAttemptResult] = [:]
    /// Beats answered offline, waiting to be graded.
    public private(set) var queued: Set<String> = []
    public private(set) var submitting = false
    public private(set) var finished = false
    /// True when the lesson came from the device, not the server.
    public private(set) var playingOffline = false
    public var error: String?

    private let api: LearnAPI
    private let library: OfflineLibrary

    public init(lessonId: String, title: String, api: LearnAPI, library: OfflineLibrary) {
        self.lessonId = lessonId
        self.title = title
        self.api = api
        self.library = library
    }

    /// Download the lesson (falling back to the saved copy) and earlier attempts.
    public func load() async {
        var published: PublishedLesson?
        do {
            published = try await api.published(lessonId)
            playingOffline = false
        } catch {
            published = await library.lesson(lessonId)
            playingOffline = published != nil
            if published == nil {
                self.error = isOffline(error)
                    ? "You're offline and this lesson isn't saved on this device."
                    : error.localizedDescription
                return
            }
        }
        guard let published else { return }
        do {
            let json = try Lessons.normalize(published.lessonJSON)  // format 1 decks upgrade
            lessonJSON = json
            outline = try LessonOutline(json: json)
        } catch {
            self.error = error.localizedDescription
            return
        }
        if !playingOffline {
            if let previous = try? await api.attempts(lessonId) {
                attempts = Dictionary(previous.map { ($0.beatId, $0) }, uniquingKeysWith: { _, last in last })
            }
        }
        queued = Set(await library.pending().filter { $0.lessonId == lessonId }.compactMap { $0.answer?.beatId })
        show(scene: outline?.playable.first?.id, beat: 0)
    }

    public var atEnd: Bool {
        guard let outline, let scene else { return false }
        return outline.after(scene: scene, beat: beat) == nil
    }

    public var atStart: Bool {
        guard let outline, let scene else { return true }
        return outline.before(scene: scene, beat: beat) == nil
    }

    /// Position in the lesson, 0...1, for the progress bar.
    public var progress: Double {
        guard let outline, let scene else { return 0 }
        var total = 0
        var done = 0
        for item in outline.playable {
            if item.id == scene { done = total + beat + 1 }
            total += item.beatCount
        }
        return total == 0 ? 0 : Double(done) / Double(total)
    }

    public func next() async {
        guard let outline, let scene else { return }
        if let to = outline.after(scene: scene, beat: beat) {
            show(scene: to.scene, beat: to.beat)
        } else {
            await finish()
        }
    }

    public func previous() {
        guard let outline, let scene, let to = outline.before(scene: scene, beat: beat) else { return }
        show(scene: to.scene, beat: to.beat)
    }

    /// The current beat's attempt, if any.
    public var currentAttempt: BeatAttemptResult? {
        plan.flatMap { attempts[$0.beatId] }
    }

    /// Whether the current beat's activity can be moved past: answered (or queued), or
    /// a beat without one.
    public var canContinue: Bool {
        guard let plan, plan.interaction != nil else { return true }
        return attempts[plan.beatId] != nil || queued.contains(plan.beatId)
    }

    public func submit(_ body: BeatAnswerBody) async {
        submitting = true
        defer { submitting = false }
        do {
            let result = try await api.answer(lessonId, body)
            attempts[body.beatId] = result
            error = nil
            replan()
        } catch let error where isOffline(error) {
            do {
                try await library.enqueue(answer: body, lessonId: lessonId)
                queued.insert(body.beatId)
                self.error = nil
            } catch {
                self.error = error.localizedDescription
            }
        } catch {
            self.error = error.localizedDescription
        }
    }

    /// Send anything queued (call when the connection comes back).
    public func sync() async {
        let report = await library.flush(using: api)
        for (beat, result) in report.results {
            attempts[beat] = result
            queued.remove(beat)
        }
        if report.remaining == 0 { queued = [] }
        replan()
    }

    private func finish() async {
        do {
            _ = try await api.complete(lessonId)
        } catch let error where isOffline(error) {
            try? await library.enqueue(completion: lessonId)
        } catch {
            self.error = error.localizedDescription
            return
        }
        finished = true
    }

    private func show(scene: String?, beat: Int) {
        self.scene = scene
        self.beat = beat
        replan()
    }

    /// The beat plan, plus what a graded hunt revealed: on the hunt beat once answered,
    /// and on the beat that reveals it.
    private func replan() {
        guard let lessonJSON, let scene else {
            plan = nil
            return
        }
        do {
            var next = try Lessons.plan(lessonJSON, scene: scene, beat: beat)
            for key in [next.beatId, next.reveal].compactMap({ $0 }) {
                guard let attempt = attempts[key], !attempt.reveal.isEmpty else { continue }
                let shown = Set(next.visible.map(\.id))
                let extra = attempt.reveal.filter { !shown.contains($0.id) }
                next.visible += extra
                next.emphasized += extra.map(\.id)
            }
            plan = next
        } catch {
            plan = nil
            self.error = error.localizedDescription
        }
    }
}
