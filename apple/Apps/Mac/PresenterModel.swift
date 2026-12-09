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
    var boards: [HazardBoardSummary] = []
    var gameSets: [GameSetSummary] = []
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
    /// R: the class's answers over the big screen (always on at a reveal beat).
    var showResults = false
    /// Hazard Board: the big screen shows the board instead of the lesson.
    var boardOnScreen = true
    /// Hazard Board: back to the grid after a reveal.
    var showBoardGrid = true

    /// The Hazard Board being played, if any.
    var board: BoardState? {
        guard let board = session?.state?.board, board.isPlaying else { return nil }
        return board
    }

    /// The crew game being played, if any. It takes the big screen while it runs.
    var game: CrewGameState? {
        guard let game = session?.state?.game, game.isPlaying else { return nil }
        return game
    }

    /// The results the big screen shows now, if any.
    var bigScreenResults: BeatResults? {
        guard let results = session?.results, let plan = session?.plan else { return nil }
        return showResults || plan.reveal == results.beatId ? results : nil
    }

    /// What the big screen shows now.
    var bigScreenPlan: BeatPlan? { frozen ? frozenPlan : session?.plan }

    func load(_ api: LiveAPI) async {
        busy = true
        defer { busy = false }
        do {
            async let rooms = api.classrooms()
            async let decks = api.lessons()
            async let games = api.boards()
            classrooms = try await rooms
            lessons = try await decks
            boards = try await games
            gameSets = (try? await api.gameSets()) ?? []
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
        showResults = false
        await session?.next()
    }

    func openClue(_ category: Int, _ index: Int) async {
        showBoardGrid = false
        await session?.openClue(category: category, index: index)
    }

    func startBoard(_ id: String) async {
        showBoardGrid = true
        boardOnScreen = true
        await session?.startBoard(id)
    }

    func previous() async {
        showResults = false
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
