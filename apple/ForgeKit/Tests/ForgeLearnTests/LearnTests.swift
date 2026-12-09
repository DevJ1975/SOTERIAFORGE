import XCTest
import ForgeAPI
import ForgeCore
import ForgeLive
@testable import ForgeLearn

final class LearnTests: XCTestCase {
    func testTrainingShapesDecode() throws {
        let list = #"[{"id":"E","courseId":"C","memberId":"M","assigned":true,"dueAt":null,"progressPct":40,"completedAt":null,"lastActivityAt":null,"createdAt":"2026-12-09T10:00:00Z","course":{"id":"C","title":"Forklift"},"nextLesson":{"id":"L","title":"Pre-op","moduleTitle":"Basics","moduleLabel":"","estimatedMinutes":6}}]"#
        let enrollments = try JSONDecoder().decode([MyEnrollment].self, from: Data(list.utf8))
        XCTAssertEqual(enrollments.first?.nextLesson?.title, "Pre-op")
        let course = #"{"id":"C","title":"Forklift","availableOffline":true,"modules":[{"id":"M","title":"Basics","lessons":[{"id":"L","title":"Pre-op","contentType":"slides","completed":false},{"id":"V","title":"Video","contentType":"video","completed":true}]}],"enrollment":null}"#
        let outline = try JSONDecoder().decode(CourseOutline.self, from: Data(course.utf8))
        XCTAssertEqual(outline.lessons.filter(\.playsInApp).map(\.id), ["L"])
    }

    func testAttemptsCarryTheReveal() throws {
        let body = #"{"beatId":"b4","kind":"hunt","firstPassed":false,"passed":false,"attempts":1,"xpAwarded":0,"result":{"kind":"hunt","passed":false,"xp":0,"found":["leak"],"missed":["pallet"]},"sceneId":"preop","reveal":[{"type":"callout","id":"pallet","anchor":"pallet-stack","tone":"hazard","text":"Leaning stack"}],"award":null}"#
        let attempt = try JSONDecoder().decode(BeatAttemptResult.self, from: Data(body.utf8))
        XCTAssertEqual(attempt.reveal.map(\.id), ["pallet"])
        XCTAssertEqual(attempt.result.missed, ["pallet"])
    }

    func testTheLibraryKeepsLessonsAndAnOutbox() async throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        let library = OfflineLibrary(tenant: "lakewood", root: root)
        let lesson = PublishedLesson(lessonId: "L", version: 2, lessonJSON: #"{"format":2,"scenes":[]}"#)
        try await library.save(lesson)
        let saved = await library.lesson("L")
        XCTAssertEqual(saved, lesson)
        let ids = await library.savedLessonIds()
        XCTAssertEqual(ids, ["L"])

        try await library.enqueue(answer: .vote("b1", option: "no"), lessonId: "L")
        try await library.enqueue(completion: "L")
        try await library.enqueue(completion: "L")  // once is enough
        let pending = await library.pending()
        XCTAssertEqual(pending.map(\.kind), [.answer, .complete])
        XCTAssertEqual(pending.first?.answer?.body, .vote("b1", option: "no"))

        await library.clear()
        let cleared = await library.pending()
        XCTAssertTrue(cleared.isEmpty)
    }

    func testOfflineErrorsAreRecognized() {
        XCTAssertTrue(isOffline(URLError(.notConnectedToInternet)))
        XCTAssertFalse(isOffline(APIError(status: 400, message: "no")))
    }
}
