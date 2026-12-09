import Foundation

// The parts of a lesson and a scene kit the apps navigate by. The Rust core stays the
// authority on what is valid and what shows at each beat (`Lessons.plan`); these are
// just the lists the presenter and devices step through.

/// A lesson's scenes and beats, in order.
public struct LessonOutline: Decodable, Sendable, Equatable {
    public struct BeatRef: Decodable, Sendable, Equatable, Identifiable {
        public var id: String
    }

    public struct SceneRef: Decodable, Sendable, Equatable, Identifiable {
        public var id: String
        public var title: String
        /// Presenter notes. Empty in a learner copy.
        public var notes: String?
        public var hidden: Bool?
        public var beats: [BeatRef]

        enum CodingKeys: String, CodingKey { case id, title, notes, hidden, beats }

        public init(from decoder: Decoder) throws {
            let c = try decoder.container(keyedBy: CodingKeys.self)
            id = try c.decode(String.self, forKey: .id)
            title = try c.decodeIfPresent(String.self, forKey: .title) ?? ""
            notes = try c.decodeIfPresent(String.self, forKey: .notes)
            hidden = try c.decodeIfPresent(Bool.self, forKey: .hidden)
            beats = try c.decodeIfPresent([BeatRef].self, forKey: .beats) ?? []
        }

        /// A scene with no beats still shows its opening state, beat 0.
        public var beatCount: Int { max(beats.count, 1) }
    }

    public var format: Int
    public var scenes: [SceneRef]

    public init(json: String) throws {
        self = try JSONDecoder().decode(LessonOutline.self, from: Data(json.utf8))
    }

    /// Scenes the class steps through (hidden ones are skipped).
    public var playable: [SceneRef] { scenes.filter { $0.hidden != true } }

    public func scene(_ id: String) -> SceneRef? { scenes.first { $0.id == id } }

    /// The beat after this one, crossing into the next scene. Nil at the end.
    public func after(scene: String, beat: Int) -> (scene: String, beat: Int)? {
        let list = playable
        guard let at = list.firstIndex(where: { $0.id == scene }) else { return list.first.map { ($0.id, 0) } }
        if beat + 1 < list[at].beatCount { return (scene, beat + 1) }
        return at + 1 < list.count ? (list[at + 1].id, 0) : nil
    }

    /// The beat before this one, crossing back into the previous scene's last beat.
    public func before(scene: String, beat: Int) -> (scene: String, beat: Int)? {
        let list = playable
        guard let at = list.firstIndex(where: { $0.id == scene }) else { return nil }
        if beat > 0 { return (scene, beat - 1) }
        return at > 0 ? (list[at - 1].id, list[at - 1].beatCount - 1) : nil
    }
}

/// A rectangle in thousandths of the scene canvas (0...1000 on both axes).
public struct Region: Codable, Sendable, Equatable {
    public var x: Int
    public var y: Int
    public var w: Int
    public var h: Int

    public var midX: Double { Double(x) + Double(w) / 2 }
    public var midY: Double { Double(y) + Double(h) / 2 }
}

/// A scene kit as the renderer needs it: where anchors are and how cameras frame.
public struct SceneKitInfo: Decodable, Sendable, Equatable {
    public struct Anchor: Decodable, Sendable, Equatable {
        public var name: String
        public var region: Region
        public var description: String?
    }

    public struct Camera: Decodable, Sendable, Equatable {
        public var name: String
        /// The point the camera centres on, in thousandths.
        public var x: Int
        public var y: Int
        /// Magnification in thousandths: 1000 is the whole scene, 2000 is twice as close.
        public var zoom: Int

        public init(name: String, x: Int, y: Int, zoom: Int) {
            self.name = name
            self.x = x
            self.y = y
            self.zoom = zoom
        }

        /// The whole scene.
        public static let wide = Camera(name: "wide", x: 500, y: 500, zoom: 1000)
    }

    public var slug: String
    public var title: String
    /// Width / height in thousandths (1778 is 16:9).
    public var aspect: Int
    public var description: String?
    public var anchors: [Anchor]
    public var cameras: [Camera]

    /// `layered`, `panorama` or `video` (the stage kind a scene on this kit uses).
    public var kind: String?

    enum CodingKeys: String, CodingKey { case slug, title, kind, aspect, description, anchors, cameras }

    public init(from decoder: Decoder) throws {
        let c = try decoder.container(keyedBy: CodingKeys.self)
        slug = try c.decode(String.self, forKey: .slug)
        title = try c.decodeIfPresent(String.self, forKey: .title) ?? slug
        kind = try c.decodeIfPresent(String.self, forKey: .kind)
        aspect = try c.decodeIfPresent(Int.self, forKey: .aspect) ?? 1778
        description = try c.decodeIfPresent(String.self, forKey: .description)
        anchors = try c.decodeIfPresent([Anchor].self, forKey: .anchors) ?? []
        cameras = try c.decodeIfPresent([Camera].self, forKey: .cameras) ?? []
    }

    public init(json: String) throws {
        self = try JSONDecoder().decode(SceneKitInfo.self, from: Data(json.utf8))
    }

    public func anchor(_ name: String) -> Anchor? { anchors.first { $0.name == name } }

    /// `wide` always exists: the whole scene.
    public func camera(_ name: String?) -> Camera {
        cameras.first { $0.name == name } ?? .wide
    }

    public var aspectRatio: Double { Double(max(aspect, 100)) / 1000 }
}
