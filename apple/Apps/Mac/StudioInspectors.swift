import SwiftUI
import ForgeBrand
import ForgeCore
import ForgeStudio

/// The studio's right-hand column: the selected scene, beat or element.
struct StudioInspector: View {
    enum Tab: String, CaseIterable {
        case scene = "Scene"
        case beat = "Beat"
        case element = "Element"
    }

    @Environment(\.forgeTheme) private var theme
    let document: StudioDocument
    let catalog: KitCatalog
    @State private var tab: Tab = .beat

    var body: some View {
        VStack(spacing: 0) {
            Picker("Inspect", selection: $tab) {
                ForEach(Tab.allCases, id: \.self) { Text($0.rawValue).tag($0) }
            }
            .pickerStyle(.segmented)
            .labelsHidden()
            .padding(BrandMetric.space3)
            Divider()
            ScrollView {
                VStack(alignment: .leading, spacing: BrandMetric.space4) {
                    switch tab {
                    case .scene:
                        if let scene = document.scene {
                            SceneInspector(document: document, catalog: catalog, scene: scene)
                        }
                    case .beat:
                        if let scene = document.scene, let beat = document.beat {
                            BeatInspector(document: document, kit: catalog.kit(for: scene.stage.kitRef), scene: scene, beat: beat)
                        }
                    case .element:
                        if let scene = document.scene {
                            ElementInspector(document: document, kit: catalog.kit(for: scene.stage.kitRef), scene: scene)
                        }
                    }
                }
                .padding(BrandMetric.space4)
                .frame(maxWidth: .infinity, alignment: .leading)
            }
        }
        .background(theme.surface)
        .onChange(of: document.elementId) { _, id in
            if id != nil { tab = .element }
        }
    }
}

/// A heading over a group of fields.
struct InspectorSection<Content: View>: View {
    @Environment(\.forgeTheme) private var theme
    let title: String
    @ViewBuilder let content: () -> Content

    var body: some View {
        VStack(alignment: .leading, spacing: BrandMetric.space2) {
            Text(title.uppercased()).font(BrandFont.caption).foregroundStyle(theme.muted)
            content()
        }
    }
}

/// A text field that saves when you press Return or leave it, not on every key.
struct CommitText: View {
    let title: String
    let value: String
    var multiline = false
    let commit: @MainActor (String) -> Void

    @State private var text = ""
    @FocusState private var focused: Bool

    var body: some View {
        Group {
            if multiline {
                TextField(title, text: $text, axis: .vertical).lineLimit(3...8)
            } else {
                TextField(title, text: $text)
            }
        }
        .textFieldStyle(.roundedBorder)
        .focused($focused)
        .onAppear { text = value }
        .onChange(of: value) { _, latest in
            if !focused { text = latest }
        }
        .onChange(of: focused) { _, now in
            if !now { save() }
        }
        .onSubmit { save() }
    }

    private func save() {
        if text != value { commit(text) }
    }
}

// MARK: Scene

struct SceneInspector: View {
    let document: StudioDocument
    let catalog: KitCatalog
    let scene: StudioScene

    var body: some View {
        InspectorSection(title: "Scene") {
            CommitText(title: "Title", value: scene.title ?? "") { text in
                document.change(scene: scene.id) { $0.title = text }
            }
            Picker("Stage", selection: Binding(get: { scene.stage.kitRef ?? "flat" }, set: { setStage($0) })) {
                Text("Title or text (no kit)").tag("flat")
                ForEach(catalog.kits, id: \.slug) { kit in
                    Text(kit.title).tag("kit:\(kit.slug)")
                }
            }
            if scene.stage.kind != .flat {
                Picker("Lighting", selection: Binding(get: { scene.stage.mood ?? .normal }, set: { mood in
                    var stage = scene.stage
                    stage.mood = mood
                    document.change(scene: scene.id) { $0.stage = stage }
                })) {
                    Text("Normal").tag(Mood.normal)
                    Text("Dim").tag(Mood.dim)
                    Text("Bright").tag(Mood.bright)
                    Text("Night").tag(Mood.night)
                }
            }
            Picker("Transition in", selection: Binding(get: { scene.transition ?? Transition.none }, set: { value in
                document.change(scene: scene.id) { $0.transition = value }
            })) {
                Text("None").tag(Transition.none)
                Text("Fade").tag(Transition.fade)
                Text("Slide").tag(Transition.slide)
                Text("Zoom").tag(Transition.zoom)
                Text("Wipe").tag(Transition.wipe)
            }
            Toggle("Hidden from learners", isOn: Binding(get: { scene.hidden ?? false }, set: { hidden in
                document.change(scene: scene.id) { $0.hidden = hidden }
            }))
        }
        InspectorSection(title: "Presenter notes") {
            CommitText(title: "Only you see these", value: scene.notes ?? "", multiline: true) { text in
                document.change(scene: scene.id) { $0.notes = text }
            }
        }
        BranchEditor(document: document, scene: scene)
    }

    private func setStage(_ ref: String) {
        let stage: Stage
        if ref == "flat" {
            stage = Stage(kind: .flat)
        } else {
            let kind = Stage.Kind(rawValue: catalog.kit(for: ref)?.kind ?? "layered") ?? .layered
            stage = Stage(kind: kind, kitRef: ref, ambience: scene.stage.ambience, mood: scene.stage.mood ?? .normal)
        }
        document.change(scene: scene.id) { $0.stage = stage }
    }
}

/// "After beat X is passed/missed/voted Y, go to scene Z."
struct BranchEditor: View {
    @Environment(\.forgeTheme) private var theme
    let document: StudioDocument
    let scene: StudioScene

    var body: some View {
        let rules = scene.next ?? []
        let deciding = scene.beats.filter { $0.interaction != nil }
        InspectorSection(title: "Branching") {
            if deciding.isEmpty {
                Text("Add an activity to a beat to branch on its result.").font(BrandFont.small).foregroundStyle(theme.muted)
            }
            ForEach(Array(rules.enumerated()), id: \.offset) { index, rule in
                HStack {
                    Text("If \(label(rule.when)), go to \(document.lesson.scene(rule.goto)?.title ?? rule.goto)")
                        .font(BrandFont.small)
                    Spacer()
                    Button("Remove", systemImage: "minus.circle") {
                        var next = rules
                        next.remove(at: index)
                        document.change(scene: scene.id) { $0.next = next }
                    }
                    .labelStyle(.iconOnly)
                    .buttonStyle(.borderless)
                }
            }
            if let beat = deciding.last, let other = document.lesson.scenes.first(where: { $0.id != scene.id }) {
                Menu("Add a branch") {
                    ForEach(results(beat)) { choice in
                        let result = choice.id
                        Menu(choice.text) {
                            ForEach(document.lesson.scenes.filter { $0.id != scene.id }) { target in
                                Button(target.title ?? target.id) {
                                    let rule = NextRule(when: .init(beat: beat.id, result: result), goto: target.id)
                                    document.change(scene: scene.id) { $0.next = rules + [rule] }
                                }
                            }
                        }
                    }
                }
                .help("Default: go to \(other.title ?? other.id) and the scenes after in order")
            }
        }
    }

    /// The results a rule can branch on, as choices (id = the rule's `result`).
    private func results(_ beat: StudioBeat) -> [Choice] {
        if beat.interaction?.type == .vote {
            return (beat.interaction?.options ?? []).map { Choice(id: $0.id, text: "If they vote \"\($0.text)\"") }
        }
        return [Choice(id: "passed", text: "If they pass"), Choice(id: "missed", text: "If they miss")]
    }

    private func label(_ when: NextRule.When) -> String {
        let beat = scene.beats.first { $0.id == when.beat }
        if let option = beat?.interaction?.options?.first(where: { $0.id == when.result }) {
            return "they vote \"\(option.text)\""
        }
        return when.result == "passed" ? "they pass" : "they miss"
    }
}

// MARK: Beat

struct BeatInspector: View {
    @Environment(\.forgeTheme) private var theme
    let document: StudioDocument
    let kit: SceneKitInfo?
    let scene: StudioScene
    let beat: StudioBeat

    var body: some View {
        InspectorSection(title: "Camera") {
            Picker("Framing", selection: Binding(get: { beat.camera ?? "" }, set: { name in
                document.changeBeat { $0.camera = name.isEmpty ? nil : name }
            })) {
                Text("Keep the last framing").tag("")
                Text("Whole scene (wide)").tag("wide")
                ForEach((kit?.cameras ?? []).filter { $0.name != "wide" }, id: \.name) { camera in
                    Text(camera.name).tag(camera.name)
                }
            }
            .disabled(kit == nil)
            Picker("Move", selection: Binding(get: { beat.move ?? .glide }, set: { move in
                document.changeBeat { $0.move = move }
            })) {
                Text("Glide").tag(CameraMove.glide)
                Text("Cut").tag(CameraMove.cut)
                Text("Drift").tag(CameraMove.drift)
            }
            .pickerStyle(.segmented)
        }
        InspectorSection(title: "On screen") {
            if (scene.elements ?? []).isEmpty {
                Text("No elements yet. Add one in the Element tab.").font(BrandFont.small).foregroundStyle(theme.muted)
            }
            ForEach(scene.elements ?? []) { element in
                Picker(scene.name(of: element.id), selection: Binding(get: { visibility(element.id) }, set: { value in
                    setVisibility(element.id, value)
                })) {
                    Text("As before").tag(0)
                    Text("Show").tag(1)
                    Text("Hide").tag(2)
                }
            }
            Picker("Draw attention with", selection: Binding(get: { beat.emphasis ?? Emphasis.none }, set: { value in
                document.changeBeat { $0.emphasis = value }
            })) {
                Text("Nothing").tag(Emphasis.none)
                Text("Pulse").tag(Emphasis.pulse)
                Text("Glow").tag(Emphasis.glow)
                Text("Spotlight").tag(Emphasis.spotlight)
            }
        }
        InspectorSection(title: "Narration") {
            CommitText(title: "What the narrator says", value: beat.narration?.script ?? "", multiline: true) { text in
                document.changeBeat { beat in
                    beat.narration = text.isEmpty ? nil : Narration(script: text, voice: beat.narration?.voice)
                }
            }
            Stepper(
                beat.autoAdvanceS.map { "Move on after \($0) s (on your own)" } ?? "Learner taps Next",
                value: Binding(get: { beat.autoAdvanceS ?? 0 }, set: { seconds in
                    document.changeBeat { $0.autoAdvanceS = seconds == 0 ? nil : seconds }
                }),
                in: 0...300,
                step: 5
            )
        }
        InteractionEditor(document: document, scene: scene, beat: beat)
    }

    private func visibility(_ id: String) -> Int {
        if beat.show?.contains(id) == true { return 1 }
        if beat.hide?.contains(id) == true { return 2 }
        return 0
    }

    private func setVisibility(_ id: String, _ value: Int) {
        document.changeBeat { beat in
            beat.show = (beat.show ?? []).filter { $0 != id } + (value == 1 ? [id] : [])
            beat.hide = (beat.hide ?? []).filter { $0 != id } + (value == 2 ? [id] : [])
        }
    }
}

/// The beat's activity: none, hazard hunt, put in order, inspect, or vote.
struct InteractionEditor: View {
    @Environment(\.forgeTheme) private var theme
    let document: StudioDocument
    let scene: StudioScene
    let beat: StudioBeat

    var body: some View {
        let interaction = beat.interaction
        InspectorSection(title: "Activity") {
            Picker("Activity", selection: Binding(get: { interaction?.type }, set: { setKind($0) })) {
                Text("None").tag(Interaction.Kind?.none)
                Text("Hazard hunt").tag(Optional(Interaction.Kind.hunt))
                Text("Put in order").tag(Optional(Interaction.Kind.sequence))
                Text("Inspect").tag(Optional(Interaction.Kind.inspect))
                Text("Vote").tag(Optional(Interaction.Kind.vote))
            }
            if let interaction {
                CommitText(title: "Prompt", value: interaction.prompt) { text in
                    change { $0.prompt = text }
                }
                if interaction.type != .vote {
                    Stepper("XP: \(interaction.xp ?? 10)", value: Binding(get: { interaction.xp ?? 10 }, set: { xp in
                        change { $0.xp = xp }
                    }), in: 0...100, step: 5)
                }
                if interaction.type != .inspect {
                    Stepper(
                        interaction.timeLimitS.map { "Time limit: \($0) s" } ?? "No time limit",
                        value: Binding(get: { interaction.timeLimitS ?? 0 }, set: { seconds in
                            change { $0.timeLimitS = seconds == 0 ? nil : seconds }
                        }),
                        in: 0...600,
                        step: 5
                    )
                }
                details(interaction)
            }
            revealPicker
        }
    }

    @ViewBuilder private func details(_ interaction: Interaction) -> some View {
        let elements = scene.elements ?? []
        switch interaction.type {
        case .hunt:
            Text("Hazards to find (the answer key; never sent to learners' devices)")
                .font(BrandFont.small)
                .foregroundStyle(theme.ink2)
            ForEach(elements) { element in
                Toggle(scene.name(of: element.id), isOn: Binding(
                    get: { interaction.targets?.contains(element.id) == true },
                    set: { on in
                        change { ix in
                            ix.targets = (ix.targets ?? []).filter { $0 != element.id } + (on ? [element.id] : [])
                            ix.decoys = ix.decoys?.filter { $0 != element.id }
                        }
                    }
                ))
            }
        case .sequence:
            Text("Write the steps in the right order; learners get them shuffled.")
                .font(BrandFont.small)
                .foregroundStyle(theme.ink2)
            ForEach(Array((interaction.steps ?? []).enumerated()), id: \.element.id) { index, step in
                HStack {
                    Text("\(index + 1).").foregroundStyle(theme.muted)
                    CommitText(title: "Step", value: step.text) { text in
                        change { $0.steps?[index].text = text }
                    }
                    Button("Remove", systemImage: "minus.circle") {
                        change { $0.steps?.remove(at: index) }
                    }
                    .labelStyle(.iconOnly)
                    .buttonStyle(.borderless)
                    .disabled((interaction.steps?.count ?? 0) <= 2)
                }
            }
            Button("Add step", systemImage: "plus") {
                let id = document.lesson.newId("step")
                change { $0.steps = ($0.steps ?? []) + [Step(id: id, text: "New step")] }
            }
        case .inspect:
            let hotspots = elements.filter { $0.type == .hotspot }
            if hotspots.isEmpty {
                Text("Add a hotspot element first.").font(BrandFont.small).foregroundStyle(theme.warning)
            }
            ForEach(hotspots) { element in
                Toggle(scene.name(of: element.id), isOn: Binding(
                    get: { interaction.hotspots?.contains(element.id) == true },
                    set: { on in
                        change { ix in
                            ix.hotspots = (ix.hotspots ?? []).filter { $0 != element.id } + (on ? [element.id] : [])
                        }
                    }
                ))
            }
        case .vote:
            ForEach(Array((interaction.options ?? []).enumerated()), id: \.element.id) { index, option in
                HStack {
                    CommitText(title: "Option", value: option.text) { text in
                        change { $0.options?[index].text = text }
                    }
                    Button("Remove", systemImage: "minus.circle") {
                        change { $0.options?.remove(at: index) }
                    }
                    .labelStyle(.iconOnly)
                    .buttonStyle(.borderless)
                    .disabled((interaction.options?.count ?? 0) <= 2)
                }
            }
            Button("Add option", systemImage: "plus") {
                let taken = Set((interaction.options ?? []).map(\.id))
                let id = "abcdefgh".map(String.init).first { !taken.contains($0) } ?? "z"
                change { $0.options = ($0.options ?? []) + [Choice(id: id, text: "New option")] }
            }
            .disabled((interaction.options?.count ?? 0) >= 6)
        }
    }

    /// Reveal an earlier activity's answer on this beat.
    @ViewBuilder private var revealPicker: some View {
        let earlier = scene.beats.prefix { $0.id != beat.id }.filter { $0.interaction != nil }
        if !earlier.isEmpty {
            Picker("Reveal the answer to", selection: Binding(get: { beat.reveal ?? "" }, set: { id in
                document.changeBeat { $0.reveal = id.isEmpty ? nil : id }
            })) {
                Text("Nothing").tag("")
                ForEach(Array(earlier)) { other in
                    Text(other.interaction?.prompt ?? other.id).tag(other.id)
                }
            }
        }
    }

    private func change(_ update: (inout Interaction) -> Void) {
        document.changeBeat { beat in
            guard var interaction = beat.interaction else { return }
            update(&interaction)
            beat.interaction = interaction
        }
    }

    private func setKind(_ kind: Interaction.Kind?) {
        guard kind != beat.interaction?.type else { return }
        if kind == .inspect {
            let hotspots = (scene.elements ?? []).filter { $0.type == .hotspot }.map(\.id)
            guard !hotspots.isEmpty else {
                document.message = "An inspection needs a hotspot on the scene. Add one in the Element tab first."
                return
            }
            document.changeBeat { $0.interaction = .new(.inspect, in: document.lesson, hotspots: hotspots) }
            return
        }
        document.changeBeat { $0.interaction = kind.map { .new($0, in: document.lesson) } }
    }
}

// MARK: Element

struct ElementInspector: View {
    @Environment(\.forgeTheme) private var theme
    let document: StudioDocument
    let kit: SceneKitInfo?
    let scene: StudioScene

    var body: some View {
        InspectorSection(title: "Elements in this scene") {
            ForEach(scene.elements ?? []) { element in
                Button {
                    document.elementId = element.id
                } label: {
                    HStack {
                        Image(systemName: icon(element.type))
                        Text(scene.name(of: element.id)).lineLimit(1)
                        Spacer()
                        Text(element.anchor).font(BrandFont.caption).foregroundStyle(theme.muted)
                    }
                    .padding(6)
                    .background(
                        element.id == document.elementId ? theme.emberSoft : Color.clear,
                        in: RoundedRectangle(cornerRadius: BrandMetric.radiusSm)
                    )
                }
                .buttonStyle(.plain)
            }
            if let kit {
                Menu("Add element", systemImage: "plus") {
                    ForEach(kit.anchors, id: \.name) { anchor in
                        Menu(anchor.description.map { "\(anchor.name): \($0)" } ?? anchor.name) {
                            Button("Hotspot (tap to open)") { document.addElement(.hotspot, anchor: anchor.name) }
                            Button("Label") { document.addElement(.label, anchor: anchor.name) }
                            Button("Hazard, tip or rule callout") { document.addElement(.callout, anchor: anchor.name) }
                        }
                    }
                }
            } else {
                Text("Elements pin to a scene kit's anchors. Pick a kit for this scene in the Scene tab.")
                    .font(BrandFont.small)
                    .foregroundStyle(theme.muted)
            }
        }
        if let element = document.element {
            ElementFields(document: document, kit: kit, element: element)
                .id(element.id)
        }
    }

    private func icon(_ kind: Element.Kind) -> String {
        switch kind {
        case .hotspot: "smallcircle.filled.circle"
        case .label: "tag"
        case .callout: "exclamationmark.bubble"
        }
    }
}

struct ElementFields: View {
    let document: StudioDocument
    let kit: SceneKitInfo?
    let element: Element

    var body: some View {
        InspectorSection(title: "Selected element") {
            Picker("Type", selection: Binding(get: { element.type }, set: { type in
                var next = element
                next.type = type
                if type != .hotspot, next.text == nil { next.text = element.label ?? "" }
                if type == .hotspot, next.label == nil { next.label = element.text ?? "" }
                document.update(next)
            })) {
                Text("Hotspot").tag(Element.Kind.hotspot)
                Text("Label").tag(Element.Kind.label)
                Text("Callout").tag(Element.Kind.callout)
            }
            Picker("Anchor", selection: Binding(get: { element.anchor }, set: { anchor in
                var next = element
                next.anchor = anchor
                document.update(next)
            })) {
                ForEach(kit?.anchors ?? [], id: \.name) { Text($0.name).tag($0.name) }
                if kit?.anchor(element.anchor) == nil {
                    Text("\(element.anchor) (not in this kit)").tag(element.anchor)
                }
            }
            switch element.type {
            case .hotspot:
                CommitText(title: "Label", value: element.label ?? "") { text in
                    var next = element
                    next.label = text
                    document.update(next)
                }
                CommitText(title: "What it says when opened", value: element.detail ?? "", multiline: true) { text in
                    var next = element
                    next.detail = text
                    document.update(next)
                }
            case .label, .callout:
                CommitText(title: "Text", value: element.text ?? "", multiline: element.type == .callout) { text in
                    var next = element
                    next.text = text
                    document.update(next)
                }
                if element.type == .callout {
                    Picker("Kind", selection: Binding(get: { element.tone ?? .hazard }, set: { tone in
                        var next = element
                        next.tone = tone
                        document.update(next)
                    })) {
                        Text("Hazard").tag(Tone.hazard)
                        Text("Tip").tag(Tone.tip)
                        Text("Rule").tag(Tone.rule)
                    }
                    .pickerStyle(.segmented)
                }
            }
            Button("Delete element", systemImage: "trash", role: .destructive) {
                document.removeElement(element.id)
            }
        }
    }
}
