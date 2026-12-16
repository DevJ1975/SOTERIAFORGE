import Foundation

// Typed Swift entry points over the Rust core. The generated bindings (Generated/
// forge_core.swift, from scripts/build-apple-xcframework.sh) speak JSON text; these
// decode it so the apps work with Swift values. Errors come through as `ForgeError`
// (generated), whose message is safe to show an author.

/// Lessons: the same rules the server and the web editor run.
public enum Lessons {
    /// The lesson format this build reads and writes.
    public static var formatVersion: UInt32 { lessonFormatVersion() }

    /// Canonical format 2 JSON (a format 1 deck is upgraded). Throws on an invalid lesson.
    public static func normalize(_ lessonJSON: String) throws -> String {
        try lessonNormalize(lesson: lessonJSON)
    }

    /// The lesson as a learner's device receives it: no answer keys.
    public static func learnerCopy(_ lessonJSON: String) throws -> String {
        try lessonLearner(lesson: lessonJSON)
    }

    /// What is on screen at one beat of one scene.
    public static func plan(_ lessonJSON: String, scene: String, beat: Int) throws -> BeatPlan {
        let json = try lessonPlan(lesson: lessonJSON, sceneId: scene, beatIndex: UInt32(beat))
        return try decode(BeatPlan.self, json)
    }

    /// Apply edit ops (a JSON array) all or nothing, as the server will.
    public static func apply(ops opsJSON: String, to lessonJSON: String) throws -> OpsResult {
        let json = try lessonApplyOps(lesson: lessonJSON, ops: opsJSON)
        struct Raw: Decodable {
            let lesson: JSONValue
            let changedSceneIds: [String]
        }
        let raw = try decode(Raw.self, json)
        let lesson = try String(decoding: JSONEncoder().encode(raw.lesson), as: UTF8.self)
        return OpsResult(lessonJSON: try normalize(lesson), changedSceneIds: raw.changedSceneIds)
    }

    /// Anchor and camera problems against the kits (JSON texts). Empty when all resolve.
    public static func problems(_ lessonJSON: String, kits: [String]) throws -> [String] {
        let json = try lessonCheckKits(lesson: lessonJSON, kits: "[" + kits.joined(separator: ",") + "]")
        return try decode([String].self, json)
    }

    /// Grade a hunt as the server does. For the Mac studio's preview only.
    public static func previewHunt(_ lessonJSON: String, kit: String, beat: String, taps: [Tap]) throws -> HuntGrade {
        let tapsJSON = try String(decoding: JSONEncoder().encode(taps), as: UTF8.self)
        let json = try lessonGradeHunt(lesson: lessonJSON, kit: kit, beatId: beat, taps: tapsJSON)
        return try decode(HuntGrade.self, json)
    }

    static func decode<T: Decodable>(_ type: T.Type, _ json: String) throws -> T {
        try JSONDecoder().decode(type, from: Data(json.utf8))
    }
}

/// Scene kits.
public enum Kits {
    public static func normalize(_ kitJSON: String) throws -> String {
        try kitNormalize(kit: kitJSON)
    }
}
