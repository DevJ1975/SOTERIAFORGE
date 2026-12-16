import XCTest
import ForgeCore
@testable import ForgeStudio

/// The studio's ops must be exactly what the Rust core accepts (it rejects unknown
/// fields), so these run every kind through `Lessons.apply` on the shared fixture.
final class StudioTests: XCTestCase {
    private func fixture(_ name: String) throws -> String {
        let here = URL(fileURLWithPath: #filePath)
        let url = here.deletingLastPathComponent().deletingLastPathComponent()
            .appendingPathComponent("ForgeCoreTests/Fixtures/\(name).json")
        return try String(contentsOf: url, encoding: .utf8)
    }

    private func apply(_ ops: [StudioOp], to json: String) throws -> StudioLesson {
        let result = try Lessons.apply(ops: try StudioOp.json(ops), to: json)
        return try StudioLesson(json: result.lessonJSON)
    }

    func testTheFixtureDecodesForEditing() throws {
        let lesson = try StudioLesson(json: try Lessons.normalize(fixture("forklift-preop.lesson")))
        XCTAssertEqual(lesson.scenes.map(\.id), ["intro", "preop", "order", "near-miss", "decide", "wrap"])
        let hunt = try XCTUnwrap(lesson.scene("preop")?.beats.first { $0.interaction?.type == .hunt })
        XCTAssertFalse(hunt.interaction?.targets?.isEmpty ?? true)
    }

    func testEveryOpKindIsAcceptedByTheCore() throws {
        let start = try Lessons.normalize(fixture("forklift-preop.lesson"))
        var scene = StudioScene(
            id: "bay-2",
            title: "Second look",
            stage: Stage(kind: .layered, kitRef: "kit:forklift-bay", mood: .bright),
            beats: [StudioBeat(id: "bay-2-b1")]
        )
        scene.notes = ""
        var beat = StudioBeat(id: "bay-2-b2")
        beat.camera = "forks"
        beat.move = .cut
        beat.show = ["bay-2-tip"]
        beat.emphasis = .pulse
        beat.narration = Narration(script: "Look at the forks.")
        beat.interaction = .new(.vote, in: try StudioLesson(json: start))
        var change = StudioOp.SceneChange(id: "bay-2")
        change.title = "A second look"
        change.transition = .fade
        change.hidden = false
        var vote = beat
        vote.interaction?.xp = 50  // votes have no XP: cleaned() drops it
        let ops: [StudioOp] = [
            .addScene(scene, after: "preop"),
            .addElement(scene: "bay-2", .new(.callout, id: "bay-2-tip", anchor: "forks")),
            .addBeat(scene: "bay-2", beat, after: "bay-2-b1"),
            .updateBeat(vote),
            .updateScene(change),
            .moveBeat("bay-2-b2", after: nil),
            .moveScene("bay-2", after: nil),
        ]
        let lesson = try apply(ops, to: start)
        let added = try XCTUnwrap(lesson.scene("bay-2"))
        XCTAssertEqual(lesson.scenes.first?.id, "bay-2")
        XCTAssertEqual(added.title, "A second look")
        XCTAssertEqual(added.beats.map(\.id), ["bay-2-b2", "bay-2-b1"])
        XCTAssertEqual(added.beats.first?.interaction?.type, .vote)
        XCTAssertEqual(added.element("bay-2-tip")?.tone, .hazard)

        var hotspot = Element.new(.hotspot, id: "bay-2-tip", anchor: "mast")
        hotspot.detail = "Check the chains."
        let again = try apply(
            [.updateElement(hotspot), .removeBeat("bay-2-b1"), .removeElement("bay-2-tip"), .removeScene("bay-2")],
            to: try Lessons.apply(ops: try StudioOp.json(ops), to: start).lessonJSON
        )
        XCTAssertNil(again.scene("bay-2"))
    }

    func testEveryInteractionKindIsAccepted() throws {
        let start = try Lessons.normalize(fixture("forklift-preop.lesson"))
        let lesson = try StudioLesson(json: start)
        let first = try XCTUnwrap(lesson.scene("preop")?.beats.first)
        for kind in [Interaction.Kind.hunt, .sequence, .inspect, .vote] {
            var beat = first
            var interaction = Interaction.new(kind, in: lesson, hotspots: ["hs-forks"])
            interaction.timeLimitS = 30
            interaction.xp = 20
            beat.interaction = interaction
            let after = try apply([.updateBeat(beat)], to: start)
            XCTAssertEqual(after.scene("preop")?.beats.first?.interaction?.type, kind)
        }
    }

    func testRemovingThePanelSendsNull() throws {
        var change = StudioOp.SceneChange(id: "intro")
        change.panel = .some(nil)
        let json = try StudioOp.json([.updateScene(change)])
        XCTAssertTrue(json.contains("\"panel\":null"), json)
    }

    func testNewIdsAreUniqueSlugs() throws {
        let lesson = try StudioLesson(json: try Lessons.normalize(fixture("forklift-preop.lesson")))
        XCTAssertEqual(lesson.newId("Pre-op Check!"), "pre-op-check")
        XCTAssertEqual(lesson.newId("preop"), "preop-2")
        XCTAssertEqual(StudioLesson.slugify("  "), "item")
    }

    func testTheStarterIsAValidLesson() throws {
        let json = try Lessons.normalize(StudioLesson.starter(title: "Ladder \"safety\""))
        let lesson = try StudioLesson(json: json)
        XCTAssertEqual(lesson.scenes.first?.title, "Ladder \"safety\"")
    }

    func testBoardChecksMatchTheServer() {
        var board = HazardBoardDoc.blank()
        XCTAssertNotNil(board.problem)  // blank clues
        for c in board.categories.indices {
            for k in board.categories[c].clues.indices {
                board.categories[c].clues[k].prompt = "Q"
                board.categories[c].clues[k].options = ["Yes", "No"]
            }
        }
        XCTAssertNil(board.problem)
        board.categories[0].clues[0].options = ["Yes", ""]
        XCTAssertNotNil(board.problem)
    }
}
