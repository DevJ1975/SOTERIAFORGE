import Foundation
import Observation
import ForgeAPI
import ForgeCore
import ForgeLive

/// The presenter's side of a live class, shared by the instructor window and the
/// student view on the TV or projector.
@MainActor
@Observable
final class PresenterModel {
    var classrooms: [Classroom] = []
    var lessons: [LiveLesson] = []
    var session: LiveSession?
    var error: String?
    var busy = false

    /// B: the big screen goes black (devices are unaffected).
    var blackout = false
    /// F: the big screen holds its current picture while the presenter moves on.
    var frozen = false {
        didSet { frozenPlan = frozen ? session?.plan : nil }
    }
    private(set) var frozenPlan: BeatPlan?
    /// J: the join code and QR over the big screen.
    var showJoin = true

    /// What the big screen shows now.
    var bigScreenPlan: BeatPlan? { frozen ? frozenPlan : session?.plan }

    func load(_ api: LiveAPI) async {
        busy = true
        defer { busy = false }
        do {
            async let rooms = api.classrooms()
            async let decks = api.lessons()
            classrooms = try await rooms
            lessons = try await decks
            error = nil
        } catch {
            self.error = error.localizedDescription
        }
    }

    func start(_ api: LiveAPI, classroom: Classroom, lesson: LiveLesson) async {
        busy = true
        defer { busy = false }
        do {
            let state = try await api.start(classroom: classroom.id, lesson: lesson.lessonId, title: lesson.title)
            await open(api, sessionId: state.id)
        } catch {
            self.error = error.localizedDescription
        }
    }

    /// Open (or reopen, after a restart) a live session.
    func open(_ api: LiveAPI, sessionId: String) async {
        session?.stop()
        let live = LiveSession(sessionId: sessionId, api: api)
        session = live
        blackout = false
        frozen = false
        showJoin = true
        await live.start()
        if let problem = live.error {
            error = problem
        }
    }

    /// What learner devices do (follow, explore, eyes up). Setting it tells the server.
    var deviceMode: FollowMode {
        get { session?.pointer?.followMode ?? .follow }
        set {
            guard let session else { return }
            Task { await session.setFollowMode(newValue) }
        }
    }

    func next() async {
        showJoin = false
        await session?.next()
    }

    func previous() async {
        await session?.previous()
    }

    func end() async {
        await session?.end()
        blackout = false
        frozen = false
    }

    func leave() {
        session?.stop()
        session = nil
    }
}
