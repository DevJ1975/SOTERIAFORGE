import Foundation

// Swift types for the JSON the Rust core returns (rust/forge-deck/src/immersive).
// Field names match the JSON exactly (camelCase), so plain `JSONDecoder()` decodes them.
// Panel blocks stay as `JSONValue`: the renderer (phase 2) reads the kinds it draws.

/// Any JSON value, for parts the apps pass through without needing every field.
public enum JSONValue: Codable, Sendable, Equatable {
    case null
    case bool(Bool)
    case number(Double)
    case string(String)
    case array([JSONValue])
    case object([String: JSONValue])

    public init(from decoder: Decoder) throws {
        let c = try decoder.singleValueContainer()
        if c.decodeNil() {
            self = .null
        } else if let b = try? c.decode(Bool.self) {
            self = .bool(b)
        } else if let n = try? c.decode(Double.self) {
            self = .number(n)
        } else if let s = try? c.decode(String.self) {
            self = .string(s)
        } else if let a = try? c.decode([JSONValue].self) {
            self = .array(a)
        } else {
            self = .object(try c.decode([String: JSONValue].self))
        }
    }

    public func encode(to encoder: Encoder) throws {
        var c = encoder.singleValueContainer()
        switch self {
        case .null: try c.encodeNil()
        case .bool(let b): try c.encode(b)
        case .number(let n): try c.encode(n)
        case .string(let s): try c.encode(s)
        case .array(let a): try c.encode(a)
        case .object(let o): try c.encode(o)
        }
    }

    public subscript(key: String) -> JSONValue? {
        if case .object(let o) = self { return o[key] }
        return nil
    }

    public var string: String? {
        if case .string(let s) = self { return s }
        return nil
    }
}

public enum Mood: String, Codable, Sendable {
    case normal, dim, bright, night
}

/// What a scene is drawn on.
public struct Stage: Codable, Sendable, Equatable {
    public enum Kind: String, Codable, Sendable {
        case flat, layered, panorama, video
    }

    public var kind: Kind
    public var kitRef: String?
    public var ambience: String?
    public var mood: Mood?
    /// Flat stages only: a colour or picture background, as the deck format writes it.
    public var background: JSONValue?

    public init(kind: Kind, kitRef: String? = nil, ambience: String? = nil, mood: Mood? = nil, background: JSONValue? = nil) {
        self.kind = kind
        self.kitRef = kitRef
        self.ambience = ambience
        self.mood = mood
        self.background = background
    }
}

public enum Tone: String, Codable, Sendable {
    case hazard, tip, rule
}

/// A thing pinned to a kit anchor.
public struct Element: Codable, Sendable, Equatable, Identifiable {
    public enum Kind: String, Codable, Sendable {
        case hotspot, label, callout
    }

    public var type: Kind
    public var id: String
    public var anchor: String
    public var label: String?
    public var detail: String?
    public var text: String?
    public var tone: Tone?

    public init(type: Kind, id: String, anchor: String, label: String? = nil, detail: String? = nil, text: String? = nil, tone: Tone? = nil) {
        self.type = type
        self.id = id
        self.anchor = anchor
        self.label = label
        self.detail = detail
        self.text = text
        self.tone = tone
    }
}

public struct Narration: Codable, Sendable, Equatable {
    public var script: String
    public var voice: String?

    public init(script: String, voice: String? = nil) {
        self.script = script
        self.voice = voice
    }
}

public struct Choice: Codable, Sendable, Equatable, Identifiable {
    public var id: String
    public var text: String

    public init(id: String, text: String) {
        self.id = id
        self.text = text
    }
}

public struct Step: Codable, Sendable, Equatable, Identifiable {
    public var id: String
    public var text: String

    public init(id: String, text: String) {
        self.id = id
        self.text = text
    }
}

/// Something the learner does in a beat.
public struct Interaction: Codable, Sendable, Equatable {
    public enum Kind: String, Codable, Sendable {
        case hunt, sequence, inspect, vote
    }

    public var type: Kind
    public var prompt: String
    /// Hunts: empty on learners' devices (the key stays on the server).
    public var targets: [String]?
    public var decoys: [String]?
    public var steps: [Step]?
    public var hotspots: [String]?
    public var options: [Choice]?
    public var timeLimitS: Int?
    public var xp: Int?

    public init(
        type: Kind,
        prompt: String,
        targets: [String]? = nil,
        decoys: [String]? = nil,
        steps: [Step]? = nil,
        hotspots: [String]? = nil,
        options: [Choice]? = nil,
        timeLimitS: Int? = nil,
        xp: Int? = nil
    ) {
        self.type = type
        self.prompt = prompt
        self.targets = targets
        self.decoys = decoys
        self.steps = steps
        self.hotspots = hotspots
        self.options = options
        self.timeLimitS = timeLimitS
        self.xp = xp
    }
}

public enum CameraMove: String, Codable, Sendable {
    case glide, cut, drift
}

public enum Emphasis: String, Codable, Sendable {
    case none, pulse, glow, spotlight
}

public enum Transition: String, Codable, Sendable {
    case none, fade, slide, zoom, wipe
}

public enum Dock: String, Codable, Sendable {
    case full, leading, trailing, bottom
}

public struct Panel: Codable, Sendable, Equatable {
    public var layout: String
    public var dock: Dock
    public var blocks: [JSONValue]

    public init(layout: String, dock: Dock, blocks: [JSONValue]) {
        self.layout = layout
        self.dock = dock
        self.blocks = blocks
    }
}

/// What is on screen at one beat: renderers draw this and nothing else.
public struct BeatPlan: Codable, Sendable, Equatable {
    public var sceneId: String
    public var sceneTitle: String
    public var beatId: String
    public var beatIndex: Int
    public var beatCount: Int
    public var stage: Stage
    public var camera: String?
    public var move: CameraMove
    public var transition: Transition?
    public var visible: [Element]
    public var emphasized: [String]
    public var emphasis: Emphasis
    public var narration: Narration?
    public var interaction: Interaction?
    public var reveal: String?
    public var panel: Panel?
    public var panelDock: Dock?
    public var autoAdvanceS: Int?
    public var listFallback: [String]
}

/// The result of an edit-op list: the new lesson (as JSON) and the scenes it changed.
public struct OpsResult: Sendable, Equatable {
    public var lessonJSON: String
    public var changedSceneIds: [String]
}

/// A tap on the scene canvas, in thousandths (0...1000).
public struct Tap: Codable, Sendable, Equatable {
    public var x: Int
    public var y: Int

    public init(x: Int, y: Int) {
        self.x = x
        self.y = y
    }
}

public struct HuntGrade: Codable, Sendable, Equatable {
    public var passed: Bool
    public var found: [String]
    public var missed: [String]
    public var wrongTaps: Int
    public var xp: Int
}
