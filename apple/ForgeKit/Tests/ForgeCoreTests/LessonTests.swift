import XCTest
@testable import ForgeCore

/// The Swift side of the Rust core: the same fixtures as rust/forge-deck/tests/immersive.rs
/// (CI checks the copies match).
final class LessonTests: XCTestCase {
    private func fixture(_ name: String) throws -> String {
        let url = try XCTUnwrap(Bundle.module.url(forResource: name, withExtension: "json", subdirectory: "Fixtures"))
        return try String(contentsOf: url, encoding: .utf8)
    }

    func testFormatVersion() {
        XCTAssertEqual(Lessons.formatVersion, 2)
    }

    func testPlansDecode() throws {
        let lesson = try Lessons.normalize(fixture("forklift-preop.lesson"))
        let plan = try Lessons.plan(lesson, scene: "preop", beat: 1)
        XCTAssertEqual(plan.camera, "forks")
        XCTAssertEqual(plan.visible.map(\.id), ["hs-forks"])
        XCTAssertEqual(plan.emphasis, .pulse)
        XCTAssertEqual(plan.stage.kind, .layered)
        XCTAssertEqual(plan.stage.kitRef, "kit:forklift-bay")

        let hunt = try Lessons.plan(lesson, scene: "preop", beat: 3)
        XCTAssertEqual(hunt.interaction?.type, .hunt)
        XCTAssertEqual(hunt.interaction?.timeLimitS, 45)
    }

    func testLearnerCopyHasNoKeys() throws {
        let learner = try Lessons.learnerCopy(fixture("forklift-preop.lesson"))
        XCTAssertFalse(learner.contains("Hydraulic fluid"))
        let hunt = try Lessons.plan(learner, scene: "preop", beat: 3)
        XCTAssertEqual(hunt.interaction?.targets ?? [], [])
    }

    func testOpsApplyAndErrorsCarryMessages() throws {
        let lesson = try fixture("forklift-preop.lesson")
        let result = try Lessons.apply(
            ops: #"[{"op":"update_scene","id":"intro","title":"Every shift"}]"#,
            to: lesson
        )
        XCTAssertEqual(result.changedSceneIds, ["intro"])
        XCTAssertThrowsError(try Lessons.apply(ops: #"[{"op":"remove_beat","id":"ghost"}]"#, to: lesson)) { error in
            XCTAssertTrue("\(error)".contains("Edit 1"), "\(error)")
        }
    }

    func testKitsAndHuntPreview() throws {
        let lesson = try fixture("forklift-preop.lesson")
        let kit = try Kits.normalize(fixture("forklift-bay.kit"))
        XCTAssertEqual(try Lessons.problems(lesson, kits: [kit]), [])
        let grade = try Lessons.previewHunt(
            lesson, kit: kit, beat: "preop-b4",
            taps: [Tap(x: 200, y: 875), Tap(x: 250, y: 495), Tap(x: 450, y: 730)]
        )
        XCTAssertTrue(grade.passed)
        XCTAssertEqual(grade.xp, 20)
    }
}
