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

    /// This device's answer to the beat on screen, this round (nil until answered).
    public private(set) var currentAnswer: BeatAnswerResult?
    /// Revealed answers, by beat id: what this device got right and missed.
    public private(set) var revealedAnswers: [String: BeatAnswerResult] = [:]
    /// Hosts: the class's answers to the beat on screen, or to the beat it reveals.
    public private(set) var results: BeatResults?
    /// Server clock minus this device's clock, from the last state.
    public private(set) var clockOffset: TimeInterval = 0
    public private(set) var submitting = false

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

    /// Now, by the server's clock.
    public func serverNow() -> Date { Date().addingTimeInterval(clockOffset) }

    /// When the interaction on screen closes (server clock), if it has a time limit.
    public var deadline: Date? {
        guard let limit = plan?.interaction?.timeLimitS, let started = ServerTime.parse(pointer?.beatStartedAt) else { return nil }
        return started.addingTimeInterval(TimeInterval(limit))
    }

    /// Answer the interaction on screen.
    public func submit(_ body: BeatAnswerBody) async {
        submitting = true
        defer { submitting = false }
        do {
            currentAnswer = try await api.answer(sessionId, body)
            error = nil
        } catch {
            self.error = error.localizedDescription
        }
    }

    /// Answer the open Hazard Board clue.
    public func answerClue(_ option: String) async {
        do {
            apply(state: try await api.answerClue(sessionId, option: option))
        } catch {
            self.error = error.localizedDescription
        }
    }

    /// Answer the crew game's open round, or mark a bingo square.
    public func gameMove(option: String? = nil, cell: Int? = nil) async {
        do {
            apply(state: try await api.gameMove(sessionId, option: option, cell: cell))
            error = nil
        } catch {
            self.error = error.localizedDescription
        }
    }

    // MARK: Hosts

    public func startGame(gameSet: String? = nil, board: String? = nil) async {
        await hostAction { try await self.api.startGame(self.sessionId, gameSet: gameSet, board: board) }
    }

    public func nextRound(seconds: Int = 20) async {
        await hostAction { try await self.api.nextRound(self.sessionId, seconds: seconds) }
    }

    public func revealRound() async {
        await hostAction { try await self.api.revealRound(self.sessionId) }
    }

    public func finishGame() async {
        await hostAction { try await self.api.finishGame(self.sessionId) }
    }

    public func startBoard(_ board: String) async {
        await hostAction { try await self.api.startBoard(self.sessionId, board: board) }
    }

    public func openClue(category: Int, index: Int, seconds: Int = 30) async {
        await hostAction { try await self.api.openClue(self.sessionId, category: category, index: index, seconds: seconds) }
    }

    public func revealClue() async {
        await hostAction { try await self.api.revealClue(self.sessionId) }
    }

    public func finishBoard() async {
        await hostAction { try await self.api.finishBoard(self.sessionId) }
    }

    private func hostAction(_ work: @escaping () async throws -> LiveState) async {
        do {
            apply(state: try await work())
            error = nil
        } catch {
            self.error = error.localizedDescription
        }
    }

    /// The beat whose results the presenter wants: the one on screen if it has an
    /// interaction, or the one it reveals.
    public var resultsBeatId: String? {
        guard let plan else { return nil }
        if plan.interaction != nil { return plan.beatId }
        return plan.reveal
    }

    public func refreshResults() async {
        guard isHost, let beat = resultsBeatId else {
            results = nil
            return
        }
        results = try? await api.results(sessionId, beat: beat)
    }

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
            var ticks = 0
            while !Task.isCancelled {
                try? await Task.sleep(nanoseconds: 2_000_000_000)
                guard let self else { return }
                ticks += 1
                // Answers don't ping the room, so hosts poll what changes with them.
                let hostWatching = self.isHost && (self.resultsBeatId != nil || self.state?.board?.clue?.isOpen == true || self.state?.game?.roundState?.isOpen == true || self.state?.game?.kind == .hazardBingo)
                if hostWatching || (!self.streaming && ticks % 3 == 0) { await self.refresh() }
                if self.isHost && self.resultsBeatId != nil { await self.refreshResults() }
                if ticks % 15 == 0 { try? await self.api.heartbeat(sessionId) }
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
        if let server = ServerTime.parse(fresh.serverTime) {
            clockOffset = server.timeIntervalSinceNow
        }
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
        currentAnswer = nil
        results = nil
        Task { await afterMove() }
    }

    /// After a move: pick up an answer this device already gave (after a reconnect),
    /// fetch what a reveal beat reveals, and the presenter's results.
    private func afterMove() async {
        guard let plan else { return }
        let round = pointer?.beatStartedAt
        if plan.interaction != nil, !isHost,
           let mine = try? await api.myAnswer(sessionId, beat: plan.beatId),
           ServerTime.parse(mine.answeredAt).map({ $0 >= (ServerTime.parse(round) ?? .distantPast) }) ?? false {
            currentAnswer = mine
        }
        if let revealed = plan.reveal, !isHost, let mine = try? await api.myAnswer(sessionId, beat: revealed) {
            revealedAnswers[revealed] = mine
        }
        await refreshResults()
    }
}
