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

    func testDraftsDecodeForThePreview() throws {
        let body = #"{"lessonId":"L","revision":3,"publishedVersion":null,"deck":{"format":2,"scenes":[{"id":"a","title":"A","beats":[{"id":"a-b1"}]}]},"issues":[{"severity":"blocker","code":"kit_reference","message":"Scene a: kit kit:x isn't available.","slideId":null,"blockId":null}],"stats":{}}"#
        let draft = try Draft(data: Data(body.utf8))
        XCTAssertEqual(draft.revision, 3)
        XCTAssertNil(draft.publishedVersion)
        XCTAssertTrue(draft.isImmersive)
        XCTAssertEqual(draft.issues, ["Scene a: kit kit:x isn't available."])
        XCTAssertEqual(try LessonOutline(json: draft.lessonJSON).scenes.map(\.id), ["a"])
        let slides = try Draft(data: Data(#"{"lessonId":"L","revision":1,"deck":{"format":1,"slides":[]},"issues":[]}"#.utf8))
        XCTAssertFalse(slides.isImmersive)
        let list = #"[{"lessonId":"L","title":"Pre-op","courseTitle":"Forklift","revision":2,"publishedVersion":1,"updatedAt":"2026-12-09T10:00:00Z"}]"#
        let drafts = try JSONDecoder().decode([DraftLesson].self, from: Data(list.utf8))
        XCTAssertEqual(drafts.first?.publishedVersion, 1)
    }

    func testTheForkliftKitIsBundled() throws {
        let kit = try XCTUnwrap(KitLibrary.kit(for: "kit:forklift-bay"))
        XCTAssertEqual(kit.aspect, 1778)
        XCTAssertNotNil(kit.anchor("forks"))
        XCTAssertEqual(kit.camera("forks").zoom, 2200)
        XCTAssertEqual(kit.camera("nowhere"), .wide)
        XCTAssertNil(KitLibrary.kit(for: "kit:moon-base"))
    }

    func testServerTimesParseWithMicroseconds() throws {
        let date = try XCTUnwrap(ServerTime.parse("2026-12-09T17:00:01.123456+00:00"))
        XCTAssertEqual(date.timeIntervalSince1970, 1_796_835_601.123, accuracy: 0.001)
        XCTAssertNotNil(ServerTime.parse("2026-12-09T17:00:01+00:00"))
        XCTAssertNil(ServerTime.parse("yesterday"))
    }

    func testAnswersAndBoardsDecode() throws {
        let answer = #"{"beatId":"preop-b4","answeredAt":"2026-12-09T17:00:01.5+00:00","revealed":false,"result":{"kind":"hunt","passed":false,"xp":13,"found":["leak","pallet"],"wrongTaps":0,"missedCount":1}}"#
        let decoded = try JSONDecoder().decode(BeatAnswerResult.self, from: Data(answer.utf8))
        XCTAssertEqual(decoded.result.missedCount, 1)
        XCTAssertNil(decoded.result.missed)

        let board = #"{"id":"g","boardId":"b","title":"Forklift","status":"playing","categories":[{"title":"Pre-op","clues":[{"points":100,"used":true}]}],"clue":{"category":0,"index":0,"categoryTitle":"Pre-op","points":100,"prompt":"?","options":[{"id":"a","text":"A"},{"id":"b","text":"B"}],"opensAt":"2026-12-09T17:00:00+00:00","closesAt":"2026-12-09T17:00:30+00:00","status":"revealed","answered":2,"correctOptionId":"b","explain":"","counts":[{"optionId":"b","count":2}],"myAnswer":{"optionId":"b","correct":true,"points":100}},"teams":[{"id":"t","name":"Alpha","score":100,"players":2}],"myPoints":100,"myTeamId":"t"}"#
        let state = try JSONDecoder().decode(BoardState.self, from: Data(board.utf8))
        XCTAssertTrue(state.isPlaying)
        XCTAssertEqual(state.clue?.count("b"), 2)
        XCTAssertEqual(state.clue?.count("a"), 0)
        XCTAssertTrue(state.clue?.isRevealed ?? false)
    }

    func testAnswerBodiesSendOneField() throws {
        let body = try JSONEncoder().encode(BeatAnswerBody.vote("decide-b1", option: "stop"))
        let object = try XCTUnwrap(JSONSerialization.jsonObject(with: body) as? [String: Any])
        XCTAssertEqual(Set(object.keys), ["beatId", "optionId"])
    }

    func testCrewGamesDecode() throws {
        let bingo = """
        {"id":"g1","kind":"hazard_bingo","title":"Dock bingo","status":"playing","round":1,"rounds":9,
         "revealed":false,"roundState":null,"teams":null,"tug":null,
         "bingo":{"size":3,"called":[{"id":"h1","text":"Leak"},{"id":"h2","text":"Spill"}],
          "card":[{"id":"h1","text":"Leak","marked":true}],"myLines":0,"winnerCount":0,"myPlace":null,"winnerNames":null}}
        """
        let game = try JSONDecoder().decode(CrewGameState.self, from: Data(bingo.utf8))
        XCTAssertEqual(game.kind, .hazardBingo)
        XCTAssertEqual(game.bingo?.called.count, 2)
        XCTAssertFalse(game.isLastRound)
        let tug = """
        {"id":"g2","kind":"tug_of_war","title":"Quick","status":"playing","round":0,"rounds":2,"revealed":true,
         "roundState":{"index":0,"prompt":"Q","options":[{"id":"a","text":"A"},{"id":"b","text":"B"}],"correct":"a",
          "opensAt":"2026-12-09T18:00:00.123456+00:00","closesAt":"2026-12-09T18:00:20.123456+00:00","status":"revealed",
          "answered":3,"counts":[{"optionId":"a","count":1}],"myAnswer":{"optionId":"a","correct":true,"points":95}},
         "bingo":null,"teams":null,"myPoints":95,
         "tug":{"teams":[{"id":"c1","name":"Alpha","right":1,"players":2},{"id":"c2","name":"Bravo","right":0,"players":1}],
          "position":50,"pullToWin":1}}
        """
        let pull = try JSONDecoder().decode(CrewGameState.self, from: Data(tug.utf8))
        XCTAssertEqual(pull.tug?.position, 50)
        XCTAssertEqual(pull.roundState?.count("a"), 1)
        XCTAssertTrue(pull.roundState?.isRevealed ?? false)
    }

    func testZoomOpensTheAppAsHostOrAttendee() throws {
        let host = ZoomJoin(meetingNumber: "812 3456 7890", passcode: "x1", joinUrl: "https://zoom.us/j/81234567890", userName: "Pat", role: 1, zak: "zak-token")
        let hostURL = try XCTUnwrap(host.appURL(scheme: "zoommtg")).absoluteString
        XCTAssertTrue(hostURL.hasPrefix("zoommtg://zoom.us/start?"))
        XCTAssertTrue(hostURL.contains("confno=81234567890") && hostURL.contains("zak=zak-token"))
        let learner = ZoomJoin(meetingNumber: "81234567890", passcode: "x1", joinUrl: "https://zoom.us/j/81234567890", userName: "Sam", role: 0, zak: nil)
        let learnerURL = try XCTUnwrap(learner.appURL(scheme: "zoomus")).absoluteString
        XCTAssertTrue(learnerURL.hasPrefix("zoomus://zoom.us/join?"))
        XCTAssertTrue(learnerURL.contains("pwd=x1") && !learnerURL.contains("zak"))
        XCTAssertEqual(learner.webURL?.host, "zoom.us")
    }

    func testPanoramasWrapAroundAndTapsComeBackInKitUnits() throws {
        let camera = SceneKitInfo.Camera(name: "door", x: 100, y: 500, zoom: 1000)
        let p = PanoramaProjection(camera: camera, size: CGSize(width: 400, height: 225))
        XCTAssertEqual(p.point(x: 100, y: 500), CGPoint(x: 200, y: 112.5))
        // 950 is just behind-left of 100 the short way round, not far to the right.
        XCTAssertEqual(p.point(x: 950, y: 500).x, -40, accuracy: 0.001)
        XCTAssertEqual(p.tap(CGPoint(x: 200, y: 112.5)), Tap(x: 100, y: 500))
        XCTAssertEqual(p.tap(CGPoint(x: 0, y: 112.5)), Tap(x: 975, y: 500))
        // Dragging turns the view; the yaw stays within one turn.
        let turned = PanoramaProjection(camera: camera, dragYaw: -200, size: p.size)
        XCTAssertEqual(turned.yaw, 900)
    }
}
