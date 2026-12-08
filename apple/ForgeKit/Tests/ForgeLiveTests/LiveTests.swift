import XCTest
import ForgeCore
@testable import ForgeLive
import ForgeStage

final class LiveTests: XCTestCase {
    func testJoinLinksRoundTripAndBareCodes() throws {
        let url = try XCTUnwrap(JoinLink.url(code: "K7M2QX", tenant: "lakewood"))
        XCTAssertEqual(url.absoluteString, "forgeimmersive://join?code=K7M2QX&tenant=lakewood")
        let parsed = try XCTUnwrap(JoinLink.parse(url.absoluteString))
        XCTAssertEqual(parsed.code, "K7M2QX")
        XCTAssertEqual(parsed.tenant, "lakewood")
        XCTAssertEqual(JoinLink.parse(" k7m-2qx ")?.code, "K7M2QX")
        XCTAssertNil(JoinLink.parse("hello"))
        XCTAssertNil(JoinLink.parse("forgeimmersive://join"))
    }

    func testStateAndEventsDecode() throws {
        let pointer = #"{"lessonId":"L","deckVersionId":"V","deckVersion":3,"sceneId":"preop","beatIndex":2,"beatStartedAt":"2026-12-08T22:00:00+00:00","followMode":"eyes_up","seq":7}"#
        let state = #"{"id":"S","classroomId":"C","title":"Bay 3","status":"live","provider":"livekit","version":4,"serverTime":"2026-12-08T22:00:01+00:00","me":{"isHost":true,"handRaised":false,"removed":false},"joinCode":"K7M2QX","pointer":\#(pointer),"hands":[]}"#
        let decoded = try JSONDecoder().decode(LiveState.self, from: Data(state.utf8))
        XCTAssertTrue(decoded.isLive && decoded.me.isHost)
        XCTAssertEqual(decoded.pointer?.followMode, .eyesUp)
        XCTAssertEqual(decoded.pointer?.seq, 7)
        let event = try JSONDecoder().decode(LiveEvent.self, from: Data(#"{"sessionId":"S","version":5,"pointer":null}"#.utf8))
        XCTAssertNil(event.pointer)
    }

    func testSessionLessonKeepsTheLessonAsJSONText() throws {
        let body = #"{"lessonId":"L","deckVersionId":"V","deckVersion":1,"full":false,"lesson":{"format":2,"scenes":[{"id":"a","title":"A","beats":[{"id":"a-b1"},{"id":"a-b2"}]},{"id":"b","title":"B","hidden":true,"beats":[]},{"id":"c","title":"C"}]}}"#
        let lesson = try SessionLesson(data: Data(body.utf8))
        XCTAssertFalse(lesson.full)
        let outline = try LessonOutline(json: lesson.lessonJSON)
        XCTAssertEqual(outline.playable.map(\.id), ["a", "c"])
        XCTAssertEqual(outline.after(scene: "a", beat: 0)?.beat, 1)
        XCTAssertEqual(outline.after(scene: "a", beat: 1)?.scene, "c")
        XCTAssertNil(outline.after(scene: "c", beat: 0))
        XCTAssertEqual(outline.before(scene: "c", beat: 0)?.beat, 1)
        XCTAssertNil(outline.before(scene: "a", beat: 0))
    }

    func testTheForkliftKitIsBundled() throws {
        let kit = try XCTUnwrap(KitLibrary.kit(for: "kit:forklift-bay"))
        XCTAssertEqual(kit.aspect, 1778)
        XCTAssertNotNil(kit.anchor("forks"))
        XCTAssertEqual(kit.camera("forks").zoom, 2200)
        XCTAssertEqual(kit.camera("nowhere"), .wide)
        XCTAssertNil(KitLibrary.kit(for: "kit:moon-base"))
    }
}
