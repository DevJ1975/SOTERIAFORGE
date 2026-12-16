import Foundation
#if canImport(FoundationNetworking)
import FoundationNetworking
#endif
import ForgeAPI

/// The Engage endpoints the Immersive apps call.
public struct LiveAPI: Sendable {
    public let client: APIClient

    public init(client: APIClient) {
        self.client = client
    }

    // MARK: Everyone

    /// Join a live session by the code on the big screen.
    public func join(code: String) async throws -> JoinAnswer {
        struct Body: Encodable { let code: String }
        return try await client.send(try .post("engage/join", Body(code: code)))
    }

    public func state(_ session: String) async throws -> LiveState {
        try await client.send(.get("engage/sessions/\(session)/state"))
    }

    /// The lesson, once, at join. Hosts get the full lesson; learners the learner copy.
    public func lesson(_ session: String) async throws -> SessionLesson {
        try SessionLesson(data: try await client.data(.get("engage/sessions/\(session)/lesson")))
    }

    public func eventsTicket(_ session: String) async throws -> EventsTicket {
        try await client.send(Endpoint("POST", "engage/sessions/\(session)/events-ticket"))
    }

    /// Attendance: call every 30 seconds while in the session.
    public func heartbeat(_ session: String) async throws {
        try await client.sendIgnoringBody(Endpoint("POST", "engage/sessions/\(session)/heartbeat"))
    }

    /// Answer the beat the class is on. The first answer of a round stands.
    public func answer(_ session: String, _ body: BeatAnswerBody) async throws -> BeatAnswerResult {
        try await client.send(try .post("engage/sessions/\(session)/answers", body))
    }

    /// Your answer to a beat (with what was missed, once revealed). Nil if you haven't.
    public func myAnswer(_ session: String, beat: String) async throws -> BeatAnswerResult? {
        do {
            return try await client.send(.get("engage/sessions/\(session)/answers?beatId=\(query(beat))"))
        } catch let error as APIError where error.status == 404 {
            return nil
        }
    }

    /// Answer the open Hazard Board clue.
    public func answerClue(_ session: String, option: String) async throws -> LiveState {
        struct Body: Encodable { let optionId: String }
        return try await client.send(try .post("engage/sessions/\(session)/board/answer", Body(optionId: option)))
    }

    // MARK: Hosts

    /// The class's answers to a beat: counts, no names.
    public func results(_ session: String, beat: String) async throws -> BeatResults {
        try await client.send(.get("engage/sessions/\(session)/results?beatId=\(query(beat))"))
    }

    public func boards() async throws -> [HazardBoardSummary] {
        try await client.send(.get("engage/boards"))
    }

    public func startBoard(_ session: String, board: String) async throws -> LiveState {
        struct Body: Encodable { let boardId: String }
        return try await client.send(try .post("engage/sessions/\(session)/board", Body(boardId: board)))
    }

    public func openClue(_ session: String, category: Int, index: Int, seconds: Int = 30) async throws -> LiveState {
        struct Body: Encodable {
            let category: Int
            let index: Int
            let seconds: Int
        }
        return try await client.send(try .post("engage/sessions/\(session)/board/clue", Body(category: category, index: index, seconds: seconds)))
    }

    public func revealClue(_ session: String) async throws -> LiveState {
        try await client.send(Endpoint("POST", "engage/sessions/\(session)/board/reveal"))
    }

    public func finishBoard(_ session: String) async throws -> LiveState {
        try await client.send(Endpoint("POST", "engage/sessions/\(session)/board/finish"))
    }

    public func classrooms() async throws -> [Classroom] {
        try await client.send(.get("engage/classrooms"))
    }

    public func lessons() async throws -> [LiveLesson] {
        try await client.send(.get("engage/lessons"))
    }

    /// Start a session in a classroom that follows a lesson.
    public func start(classroom: String, lesson: String, title: String? = nil) async throws -> LiveState {
        struct Body: Encodable {
            let lessonId: String
            let title: String?
        }
        return try await client.send(try .post("engage/classrooms/\(classroom)/sessions", Body(lessonId: lesson, title: title)))
    }

    /// Move the class. `followMode` nil keeps the current one.
    public func move(_ session: String, scene: String, beat: Int, followMode: FollowMode? = nil) async throws -> LiveState {
        struct Body: Encodable {
            let sceneId: String
            let beatIndex: Int
            let followMode: FollowMode?
        }
        return try await client.send(try .post("engage/sessions/\(session)/pointer", Body(sceneId: scene, beatIndex: beat, followMode: followMode)))
    }

    public func end(_ session: String) async throws -> LiveState {
        try await client.send(Endpoint("POST", "engage/sessions/\(session)/end"))
    }

    // MARK: Events

    /// Server-sent events for a session, reconnecting with a fresh ticket whenever the
    /// stream ends or fails, until the task is cancelled. `onConnection` reports whether
    /// the stream is up, so callers can poll while it isn't.
    public func events(
        _ session: String,
        onConnection: @escaping @Sendable (Bool) async -> Void = { _ in }
    ) -> AsyncStream<LiveEvent> {
        AsyncStream { continuation in
            let task = Task {
                var delay: UInt64 = 1
                while !Task.isCancelled {
                    do {
                        let ticket = try await eventsTicket(session)
                        guard let url = await client.absoluteURL(ticket.path) else { break }
                        var request = URLRequest(url: url)
                        request.setValue("text/event-stream", forHTTPHeaderField: "Accept")
                        request.timeoutInterval = 60
                        let (bytes, response) = try await URLSession.shared.bytes(for: request)
                        guard (response as? HTTPURLResponse)?.statusCode == 200 else {
                            throw APIError(status: (response as? HTTPURLResponse)?.statusCode ?? 0, message: "No event stream.")
                        }
                        await onConnection(true)
                        delay = 1
                        var event = "message"
                        // Each event has one `data:` line, so act on it as it arrives.
                        for try await line in bytes.lines {
                            if line.hasPrefix("event:") {
                                event = line.dropFirst(6).trimmingCharacters(in: .whitespaces)
                            } else if line.hasPrefix("data:") {
                                let body = Data(line.dropFirst(5).trimmingCharacters(in: .whitespaces).utf8)
                                if event == "state", let decoded = try? JSONDecoder().decode(LiveEvent.self, from: body) {
                                    continuation.yield(decoded)
                                }
                                if event == "reconnect" { break }
                                event = "message"
                            }
                        }
                    } catch is CancellationError {
                        break
                    } catch let error as APIError where [401, 403, 404, 409].contains(error.status) {
                        // Signed out, removed, or the session ended: stop streaming.
                        break
                    } catch {
                        // Network trouble: wait and reconnect.
                    }
                    await onConnection(false)
                    if Task.isCancelled { break }
                    try? await Task.sleep(nanoseconds: delay * 1_000_000_000)
                    delay = min(delay * 2, 30)
                }
                await onConnection(false)
                continuation.finish()
            }
            continuation.onTermination = { _ in task.cancel() }
        }
    }
}

private func query(_ value: String) -> String {
    value.addingPercentEncoding(withAllowedCharacters: .alphanumerics.union(CharacterSet(charactersIn: "-_.~"))) ?? value
}
