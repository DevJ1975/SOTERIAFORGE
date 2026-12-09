import Foundation
import ForgeCore

// Phase 6: the Mac studio. A lesson as the studio edits it, and the edit ops it sends.
// The shapes match rust/forge-deck/src/immersive exactly: the Rust side rejects unknown
// fields, so every type here writes only the fields its kind allows (see `cleaned()`).

/// A whole Forge Immersive lesson (format 2), decoded for editing.
public struct StudioLesson: Codable, Sendable, Equatable {
    public var format: Int
    public var scenes: [StudioScene]

    public init(json: String) throws {
        self = try JSONDecoder().decode(StudioLesson.self, from: Data(json.utf8))
    }

    public func scene(_ id: String?) -> StudioScene? {
        scenes.first { $0.id == id }
    }

    /// Every id in the lesson (scenes, elements, beats, steps, options), for making new ones.
    public var ids: Set<String> {
        var out = Set<String>()
        for scene in scenes {
            out.insert(scene.id)
            for element in scene.elements ?? [] { out.insert(element.id) }
            for beat in scene.beats {
                out.insert(beat.id)
                for step in beat.interaction?.steps ?? [] { out.insert(step.id) }
                for option in beat.interaction?.options ?? [] { out.insert(option.id) }
            }
        }
        return out
    }

    /// A new id from `base` that the lesson doesn't use yet (`leak`, `leak-2`, ...).
    public func newId(_ base: String) -> String {
        Self.unique(base, taken: ids)
    }

    static func unique(_ base: String, taken: Set<String>) -> String {
        let slug = slugify(base)
        if !taken.contains(slug) { return slug }
        var n = 2
        while taken.contains("\(slug)-\(n)") { n += 1 }
        return "\(slug)-\(n)"
    }

    /// Lowercase letters, digits and dashes, at most 40 characters; never empty.
    public static func slugify(_ text: String) -> String {
        var out = ""
        var dash = false
        for ch in text.lowercased() {
            if ch.isLetter && ch.isASCII || ch.isNumber && ch.isASCII {
                out.append(ch)
                dash = false
            } else if !dash && !out.isEmpty {
                out.append("-")
                dash = true
            }
        }
        while out.hasSuffix("-") { out.removeLast() }
        return out.isEmpty ? "item" : String(out.prefix(40))
    }

    /// A new lesson: one title scene with one beat (as the server's starter).
    public static func starter(title: String) -> String {
        """
        {"format":2,"scenes":[{"id":"intro","title":\(jsonString(title)),\
        "stage":{"kind":"flat","background":{"kind":"color","color":"#14181F"}},\
        "panel":{"layout":"title","dock":"full","blocks":[]},"beats":[{"id":"intro-b1"}]}]}
        """
    }

    static func jsonString(_ text: String) -> String {
        let data = (try? JSONEncoder().encode(text)) ?? Data("\"\"".utf8)
        return String(decoding: data, as: UTF8.self)
    }
}

public struct StudioScene: Codable, Sendable, Equatable, Identifiable {
    public var id: String
    public var title: String?
    public var stage: Stage
    public var panel: Panel?
    public var elements: [Element]?
    public var beats: [StudioBeat]
    public var next: [NextRule]?
    public var notes: String?
    public var hidden: Bool?
    public var transition: Transition?

    public init(id: String, title: String, stage: Stage, beats: [StudioBeat]) {
        self.id = id
        self.title = title
        self.stage = stage
        self.beats = beats
    }

    public func element(_ id: String?) -> Element? {
        elements?.first { $0.id == id }
    }

    /// Elements with a hotspot's label or a label's or callout's text, for pickers.
    public func name(of element: String) -> String {
        guard let e = self.element(element) else { return element }
        return e.label ?? e.text ?? e.id
    }
}

/// One step inside a scene.
public struct StudioBeat: Codable, Sendable, Equatable, Identifiable {
    public var id: String
    public var camera: String?
    public var move: CameraMove?
    public var show: [String]?
    public var hide: [String]?
    public var emphasis: Emphasis?
    public var narration: Narration?
    public var interaction: Interaction?
    public var reveal: String?
    public var autoAdvanceS: Int?

    public init(id: String) {
        self.id = id
    }

    /// The beat as the Rust core accepts it: empty lists and default values left out.
    public func cleaned() -> StudioBeat {
        var out = self
        if out.show?.isEmpty == true { out.show = nil }
        if out.hide?.isEmpty == true { out.hide = nil }
        if out.camera?.isEmpty == true { out.camera = nil }
        if out.move == .glide { out.move = nil }
        if out.emphasis == StudioDefaults.noEmphasis { out.emphasis = nil }
        if let script = out.narration?.script, script.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            out.narration = nil
        }
        if out.narration?.voice?.isEmpty == true { out.narration?.voice = nil }
        if out.reveal?.isEmpty == true { out.reveal = nil }
        out.interaction = out.interaction?.cleaned()
        return out
    }
}

enum StudioDefaults {
    static let noEmphasis = Emphasis.none
}

/// Branching: after `when`, go to scene `goto`.
public struct NextRule: Codable, Sendable, Equatable {
    public struct When: Codable, Sendable, Equatable {
        public var beat: String
        /// `passed`, `missed`, or a vote option id.
        public var result: String

        public init(beat: String, result: String) {
            self.beat = beat
            self.result = result
        }
    }

    public var when: When
    public var goto: String

    public init(when: When, goto: String) {
        self.when = when
        self.goto = goto
    }
}

extension Element {
    /// A new element of `type` on `anchor`.
    public static func new(_ type: Kind, id: String, anchor: String) -> Element {
        switch type {
        case .hotspot: Element(type: type, id: id, anchor: anchor, label: "New hotspot", detail: nil, text: nil, tone: nil)
        case .label: Element(type: type, id: id, anchor: anchor, label: nil, detail: nil, text: "New label", tone: nil)
        case .callout: Element(type: type, id: id, anchor: anchor, label: nil, detail: nil, text: "New callout", tone: .hazard)
        }
    }

    /// Only the fields the element's type has (the Rust core rejects the others).
    public func cleaned() -> Element {
        var out = self
        switch type {
        case .hotspot:
            out.text = nil
            out.tone = nil
            out.label = out.label ?? ""
            if out.detail?.isEmpty == true { out.detail = nil }
        case .label:
            out.label = nil
            out.detail = nil
            out.tone = nil
            out.text = out.text ?? ""
        case .callout:
            out.label = nil
            out.detail = nil
            out.tone = out.tone ?? .hazard
            out.text = out.text ?? ""
        }
        return out
    }
}

extension Interaction {
    /// A new interaction of `type` with a starting prompt. Step ids are new in `lesson`
    /// (the core wants them unique across the lesson). An inspection starts with
    /// `hotspots` (it needs at least one).
    public static func new(_ type: Kind, in lesson: StudioLesson, hotspots: [String] = []) -> Interaction {
        switch type {
        case .hunt:
            return Interaction(type: type, prompt: "Tap every hazard you can see.", targets: [], xp: 10)
        case .sequence:
            var taken = lesson.ids
            let steps = ["First step", "Second step", "Third step"].map { text in
                let id = StudioLesson.unique("step", taken: taken)
                taken.insert(id)
                return Step(id: id, text: text)
            }
            return Interaction(type: type, prompt: "Put the steps in order.", steps: steps, xp: 10)
        case .inspect:
            return Interaction(type: type, prompt: "Open each point to inspect it.", hotspots: hotspots, xp: 10)
        case .vote:
            return Interaction(
                type: type,
                prompt: "What would you do?",
                options: [Choice(id: "a", text: "Option A"), Choice(id: "b", text: "Option B")]
            )
        }
    }

    /// Only the fields the interaction's type has (the Rust core rejects the others).
    public func cleaned() -> Interaction {
        var out = self
        switch type {
        case .hunt:
            out.steps = nil
            out.hotspots = nil
            out.options = nil
            out.targets = out.targets ?? []
            if out.decoys?.isEmpty == true { out.decoys = nil }
        case .sequence:
            out.targets = nil
            out.decoys = nil
            out.hotspots = nil
            out.options = nil
            out.steps = out.steps ?? []
        case .inspect:
            out.targets = nil
            out.decoys = nil
            out.steps = nil
            out.options = nil
            out.timeLimitS = nil
            out.hotspots = out.hotspots ?? []
        case .vote:
            out.targets = nil
            out.decoys = nil
            out.steps = nil
            out.hotspots = nil
            out.xp = nil
            out.options = out.options ?? []
        }
        if out.timeLimitS == 0 { out.timeLimitS = nil }
        return out
    }
}

/// One edit, as `POST builder/lessons/<id>/ops` and the Rust core take it.
public enum StudioOp: Encodable, Sendable, Equatable {
    case addScene(StudioScene, after: String?)
    case updateScene(SceneChange)
    case removeScene(String)
    case moveScene(String, after: String?)
    case addElement(scene: String, Element)
    case updateElement(Element)
    case removeElement(String)
    case addBeat(scene: String, StudioBeat, after: String?)
    case updateBeat(StudioBeat)
    case removeBeat(String)
    case moveBeat(String, after: String?)

    /// The fields of a scene to change; the others stay as they are.
    public struct SceneChange: Sendable, Equatable {
        public var id: String
        public var title: String?
        public var stage: Stage?
        /// `.some(nil)` removes the panel.
        public var panel: Panel??
        public var notes: String?
        public var hidden: Bool?
        public var transition: Transition?
        public var next: [NextRule]?

        public init(id: String) {
            self.id = id
        }
    }

    private enum Key: String, CodingKey {
        case op, scene, after, id, title, stage, panel, notes, hidden, transition, next, element, beat
    }

    public func encode(to encoder: Encoder) throws {
        var c = encoder.container(keyedBy: Key.self)
        switch self {
        case .addScene(let scene, let after):
            try c.encode("add_scene", forKey: .op)
            try c.encode(scene.cleaned(), forKey: .scene)
            try c.encodeIfPresent(after, forKey: .after)
        case .updateScene(let change):
            try c.encode("update_scene", forKey: .op)
            try c.encode(change.id, forKey: .id)
            try c.encodeIfPresent(change.title, forKey: .title)
            try c.encodeIfPresent(change.stage.map(cleanedStage), forKey: .stage)
            if let panel = change.panel {
                if let panel {
                    try c.encode(panel, forKey: .panel)
                } else {
                    try c.encodeNil(forKey: .panel)
                }
            }
            try c.encodeIfPresent(change.notes, forKey: .notes)
            try c.encodeIfPresent(change.hidden, forKey: .hidden)
            try c.encodeIfPresent(change.transition, forKey: .transition)
            try c.encodeIfPresent(change.next, forKey: .next)
        case .removeScene(let id):
            try c.encode("remove_scene", forKey: .op)
            try c.encode(id, forKey: .id)
        case .moveScene(let id, let after):
            try c.encode("move_scene", forKey: .op)
            try c.encode(id, forKey: .id)
            try c.encodeIfPresent(after, forKey: .after)
        case .addElement(let scene, let element):
            try c.encode("add_element", forKey: .op)
            try c.encode(scene, forKey: .scene)
            try c.encode(element.cleaned(), forKey: .element)
        case .updateElement(let element):
            try c.encode("update_element", forKey: .op)
            try c.encode(element.cleaned(), forKey: .element)
        case .removeElement(let id):
            try c.encode("remove_element", forKey: .op)
            try c.encode(id, forKey: .id)
        case .addBeat(let scene, let beat, let after):
            try c.encode("add_beat", forKey: .op)
            try c.encode(scene, forKey: .scene)
            try c.encode(beat.cleaned(), forKey: .beat)
            try c.encodeIfPresent(after, forKey: .after)
        case .updateBeat(let beat):
            try c.encode("update_beat", forKey: .op)
            try c.encode(beat.cleaned(), forKey: .beat)
        case .removeBeat(let id):
            try c.encode("remove_beat", forKey: .op)
            try c.encode(id, forKey: .id)
        case .moveBeat(let id, let after):
            try c.encode("move_beat", forKey: .op)
            try c.encode(id, forKey: .id)
            try c.encodeIfPresent(after, forKey: .after)
        }
    }

    /// The ops as the JSON array the server and the Rust core take.
    public static func json(_ ops: [StudioOp]) throws -> String {
        String(decoding: try JSONEncoder().encode(ops), as: UTF8.self)
    }
}

/// A stage with only the fields its kind has.
func cleanedStage(_ stage: Stage) -> Stage {
    var out = stage
    if stage.kind == .flat {
        out.kitRef = nil
        out.ambience = nil
        out.mood = nil
    } else {
        out.background = nil
        if out.ambience?.isEmpty == true { out.ambience = nil }
    }
    return out
}

extension StudioScene {
    func cleaned() -> StudioScene {
        var out = self
        out.stage = cleanedStage(stage)
        out.elements = elements?.map { $0.cleaned() }
        if out.elements?.isEmpty == true { out.elements = nil }
        out.beats = beats.map { $0.cleaned() }
        if out.next?.isEmpty == true { out.next = nil }
        if out.notes?.isEmpty == true { out.notes = nil }
        if out.hidden == false { out.hidden = nil }
        if out.transition == Transition.none { out.transition = nil }
        return out
    }
}

// MARK: Hazard Board

/// A Hazard Board in its editable form (`GET/PUT /api/engage/boards/<id>`).
public struct HazardBoardDoc: Codable, Sendable, Equatable, Identifiable {
    public struct Clue: Codable, Sendable, Equatable {
        public var points: Int
        public var prompt: String
        public var options: [String]
        public var correctIndex: Int
        public var explain: String?

        public init(points: Int, prompt: String = "", options: [String] = ["", ""], correctIndex: Int = 0, explain: String? = nil) {
            self.points = points
            self.prompt = prompt
            self.options = options
            self.correctIndex = correctIndex
            self.explain = explain
        }
    }

    public struct Category: Codable, Sendable, Equatable {
        public var title: String
        public var clues: [Clue]

        public init(title: String, clues: [Clue]) {
            self.title = title
            self.clues = clues
        }
    }

    public var id: String?
    public var title: String
    public var categories: [Category]
    public var updatedAt: String?

    public init(title: String, categories: [Category]) {
        self.title = title
        self.categories = categories
    }

    /// A new board: three categories of five clues, 100 to 500 points.
    public static func blank() -> HazardBoardDoc {
        HazardBoardDoc(
            title: "New Hazard Board",
            categories: (1...3).map { n in
                Category(title: "Category \(n)", clues: (1...5).map { Clue(points: $0 * 100) })
            }
        )
    }

    /// What stops the board saving (the server checks the same), or nil when it's ready.
    public var problem: String? {
        if title.trimmingCharacters(in: .whitespaces).isEmpty { return "Give the board a title." }
        if categories.isEmpty || categories.count > 6 { return "A board has 1 to 6 categories." }
        for category in categories {
            let name = category.title.isEmpty ? "A category" : category.title
            if category.title.trimmingCharacters(in: .whitespaces).isEmpty { return "Every category needs a title." }
            if category.clues.isEmpty || category.clues.count > 5 { return "\(name) needs 1 to 5 clues." }
            for clue in category.clues {
                if clue.prompt.trimmingCharacters(in: .whitespaces).isEmpty {
                    return "\(name): every clue needs a question."
                }
                let options = clue.options.filter { !$0.trimmingCharacters(in: .whitespaces).isEmpty }
                if options.count < 2 || options.count != clue.options.count {
                    return "\(name): every clue needs 2 to 6 filled-in answers."
                }
                if !(50...2000).contains(clue.points) { return "\(name): points go from 50 to 2000." }
            }
        }
        return nil
    }
}

/// A course as the studio lists them (`GET /api/courses`), for adding a lesson.
public struct StudioCourse: Decodable, Sendable, Equatable, Identifiable {
    public var id: String
    public var title: String
    public var status: String?
}
