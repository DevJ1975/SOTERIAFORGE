import SwiftUI
import ForgeBrand
import ForgeCore

/// Who is looking at the stage. The big screen gets large type and never answers; the
/// presenter's previews are small; a device is one learner's screen.
public enum StageAudience: Sendable {
    case bigScreen
    case presenterPreview
    case device
}

/// Draws one beat plan: the scene, framed by the beat's camera, with the elements the
/// plan makes visible, the panel, narration captions and the interaction prompt.
///
/// Phase 2 draws kits as outlines of their anchors on a mood-lit backdrop; kit art
/// (layered pictures, panoramas) replaces the backdrop when the kit library ships.
public struct StageView: View {
    public var plan: BeatPlan
    public var kit: SceneKitInfo?
    public var audience: StageAudience
    public var showsCaptions: Bool
    /// Hunts: called with each tap, in thousandths of the scene (the camera undone).
    public var onTap: (@MainActor (Tap) -> Void)?
    /// Taps to mark on the scene (a hunt in progress).
    public var marks: [Tap]

    /// Panoramas on a device: how far the learner has turned by dragging.
    @State private var dragYaw: Double = 0
    @State private var dragBase: Double?
    /// Reduce Motion: camera moves become cuts, elements fade instead of springing.
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    public init(
        plan: BeatPlan,
        kit: SceneKitInfo? = nil,
        audience: StageAudience,
        showsCaptions: Bool = true,
        marks: [Tap] = [],
        onTap: (@MainActor (Tap) -> Void)? = nil
    ) {
        self.plan = plan
        self.kit = kit ?? KitLibrary.kit(for: plan.stage.kitRef)
        self.audience = audience
        self.showsCaptions = showsCaptions
        self.marks = marks
        self.onTap = onTap
    }

    private struct Framing {
        var scale: Double
        var dx: Double
        var dy: Double
    }

    private func framing(_ size: CGSize) -> Framing {
        let camera = kit?.camera(plan.camera) ?? SceneKitInfo.Camera.wide
        let scale = max(Double(camera.zoom), 1000) / 1000
        return Framing(
            scale: scale,
            dx: (0.5 - Double(camera.x) / 1000) * size.width * scale,
            dy: (0.5 - Double(camera.y) / 1000) * size.height * scale
        )
    }

    /// A point on screen back to scene thousandths: undo the offset, then the zoom
    /// (which is about the centre).
    private func sceneTap(_ point: CGPoint, _ size: CGSize) -> Tap? {
        guard size.width > 0, size.height > 0 else { return nil }
        let f = framing(size)
        let x = size.width / 2 + (point.x - f.dx - size.width / 2) / f.scale
        let y = size.height / 2 + (point.y - f.dy - size.height / 2) / f.scale
        let tx = Int((x / size.width * 1000).rounded())
        let ty = Int((y / size.height * 1000).rounded())
        guard (0...1000).contains(tx), (0...1000).contains(ty) else { return nil }
        return Tap(x: tx, y: ty)
    }

    private var aspect: Double { kit?.aspectRatio ?? 16.0 / 9.0 }

    private var isPanorama: Bool { plan.stage.kind == .panorama }

    private func projection(_ size: CGSize) -> PanoramaProjection {
        PanoramaProjection(camera: kit?.camera(plan.camera) ?? .wide, dragYaw: dragYaw, size: size)
    }

    /// Drag to look around a panorama; the next beat's camera turns it back.
    private func lookAround(_ size: CGSize) -> some Gesture {
        DragGesture(minimumDistance: 12)
            .onChanged { value in
                let base = dragBase ?? dragYaw
                dragBase = base
                let perUnit = max(projection(size).pointsPerUnit, 0.01)
                dragYaw = base - value.translation.width / perUnit
            }
            .onEnded { _ in dragBase = nil }
    }

    public var body: some View {
        GeometryReader { geometry in
            let size = fitted(geometry.size)
            ZStack {
                if isPanorama {
                    PanoramaScene(plan: plan, kit: kit, projection: projection(size), audience: audience, marks: marks)
                } else {
                    scene(size)
                        .frame(width: size.width, height: size.height)
                        .clipped()
                }
                moodOverlay
                overlays(size)
            }
            .frame(width: size.width, height: size.height)
            .contentShape(Rectangle())
            .onTapGesture(coordinateSpace: .local) { point in
                let tap = isPanorama ? projection(size).tap(point) : sceneTap(point, size)
                if let onTap, let tap { onTap(tap) }
            }
            .gesture(lookAround(size), including: isPanorama && audience == .device ? .all : .subviews)
            .clipShape(RoundedRectangle(cornerRadius: audience == .bigScreen ? 0 : 12))
            .position(x: geometry.size.width / 2, y: geometry.size.height / 2)
        }
        .background(StagePalette.brand(.darkBg))
        .animation(.easeInOut(duration: 0.6), value: plan.sceneId)
        .onChange(of: plan.beatId) { _, _ in
            dragYaw = 0
            dragBase = nil
        }
    }

    private func fitted(_ available: CGSize) -> CGSize {
        guard available.width > 0, available.height > 0 else { return .zero }
        let width = min(available.width, available.height * aspect)
        return CGSize(width: width, height: width / aspect)
    }

    // MARK: The scene, through the camera

    @ViewBuilder
    private func scene(_ size: CGSize) -> some View {
        let f = framing(size)
        ZStack(alignment: .topLeading) {
            backdrop
            if let kit {
                ForEach(kit.anchors, id: \.name) { anchor in
                    anchorSketch(anchor, size)
                }
            }
            ForEach(plan.visible) { element in
                if let region = region(for: element) {
                    ElementView(
                        element: element,
                        emphasized: plan.emphasized.contains(element.id),
                        emphasis: plan.emphasis,
                        large: audience == .bigScreen
                    )
                    .position(x: region.midX / 1000 * size.width, y: region.midY / 1000 * size.height)
                    .transition(.scale.combined(with: .opacity))
                }
            }
            ForEach(Array(marks.enumerated()), id: \.offset) { _, tap in
                Circle()
                    .stroke(StagePalette.brand(.amber), lineWidth: 3)
                    .background(Circle().fill(StagePalette.brand(.amber).opacity(0.25)))
                    .frame(width: 28 / f.scale, height: 28 / f.scale)
                    .position(x: Double(tap.x) / 1000 * size.width, y: Double(tap.y) / 1000 * size.height)
            }
        }
        .frame(width: size.width, height: size.height)
        .scaleEffect(f.scale)
        .offset(x: f.dx, y: f.dy)
        .animation(cameraAnimation, value: plan.camera)
        .animation(reduceMotion ? .easeInOut(duration: 0.2) : .spring(duration: 0.4), value: plan.visible.map(\.id))
        .id(plan.sceneId)
        .transition(.opacity)
    }

    private var cameraAnimation: Animation? {
        if reduceMotion { return nil }
        switch plan.move {
        case .cut: return nil
        case .drift: return .easeInOut(duration: 4)
        case .glide: return .easeInOut(duration: 1.2)
        }
    }

    private func region(for element: Element) -> Region? {
        kit?.anchor(element.anchor)?.region
    }

    private var backdrop: some View {
        LinearGradient(
            colors: StagePalette.backdrop(plan.stage.mood ?? .normal),
            startPoint: .top,
            endPoint: .bottom
        )
    }

    private func anchorSketch(_ anchor: SceneKitInfo.Anchor, _ size: CGSize) -> some View {
        let r = anchor.region
        return RoundedRectangle(cornerRadius: 6)
            .strokeBorder(style: StrokeStyle(lineWidth: 1, dash: [4, 4]))
            .foregroundStyle(.white.opacity(0.18))
            .overlay(alignment: .bottomLeading) {
                if audience != .presenterPreview, let text = anchor.description {
                    Text(text)
                        .font(.system(size: audience == .bigScreen ? 12 : 9))
                        .foregroundStyle(.white.opacity(0.28))
                        .padding(4)
                        .lineLimit(2)
                }
            }
            .frame(width: Double(r.w) / 1000 * size.width, height: Double(r.h) / 1000 * size.height)
            .position(x: r.midX / 1000 * size.width, y: r.midY / 1000 * size.height)
    }

    @ViewBuilder
    private var moodOverlay: some View {
        switch plan.stage.mood ?? .normal {
        case .dim: Color.black.opacity(0.25).allowsHitTesting(false)
        case .night: Color(red: 0.02, green: 0.05, blue: 0.2).opacity(0.4).allowsHitTesting(false)
        case .bright: Color.white.opacity(0.06).allowsHitTesting(false)
        case .normal: EmptyView()
        }
    }

    // MARK: What sits over the scene

    @ViewBuilder
    private func overlays(_ size: CGSize) -> some View {
        let large = audience == .bigScreen
        ZStack {
            if let panel = plan.panel, !panel.blocks.isEmpty {
                PanelView(panel: panel, dock: plan.panelDock ?? panel.dock, large: large)
                    .padding(large ? 32 : 12)
            }
            VStack {
                if let interaction = plan.interaction {
                    InteractionBanner(interaction: interaction, audience: audience)
                        .padding(.top, large ? 28 : 10)
                }
                Spacer()
                if showsCaptions, let narration = plan.narration, !narration.script.isEmpty {
                    Text(narration.script)
                        .font(large ? .system(size: 30, weight: .medium) : .callout)
                        .multilineTextAlignment(.center)
                        .foregroundStyle(.white)
                        .padding(.horizontal, large ? 28 : 12)
                        .padding(.vertical, large ? 14 : 8)
                        .background(.black.opacity(0.6), in: RoundedRectangle(cornerRadius: 10))
                        .padding(.bottom, large ? 36 : 10)
                        .padding(.horizontal, large ? 80 : 12)
                        .transition(.opacity)
                        .id(plan.beatId)
                }
            }
        }
        .frame(width: size.width, height: size.height)
        .animation(.easeInOut(duration: 0.3), value: plan.beatId)
    }
}

enum StagePalette {
    /// A Forge token's default color (stage art stays Forge-branded for every tenant).
    static func brand(_ token: BrandToken) -> Color { Color(hex: token.hex) ?? .white }

    static func backdrop(_ mood: Mood) -> [Color] {
        switch mood {
        case .normal: [brand(.charcoal3), brand(.charcoal)]
        case .dim: [brand(.charcoal2), brand(.darkInset)]
        case .bright: [Color(red: 0.45, green: 0.50, blue: 0.55), Color(red: 0.25, green: 0.27, blue: 0.30)]
        case .night: [Color(red: 0.04, green: 0.06, blue: 0.14), Color(red: 0.01, green: 0.01, blue: 0.04)]
        }
    }

    static func tone(_ tone: Tone?) -> Color {
        switch tone {
        case .hazard: brand(.ember)
        case .tip: Color(red: 0.25, green: 0.65, blue: 0.95)
        case .rule: brand(.amber)
        case nil: Color(white: 0.85)
        }
    }
}

/// One element pinned to its anchor.
struct ElementView: View {
    var element: Element
    var emphasized: Bool
    var emphasis: Emphasis
    var large: Bool

    @State private var pulsing = false
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        content
            .shadow(color: glowColor, radius: emphasized && emphasis != .none ? (large ? 18 : 10) : 0)
            .scaleEffect(emphasized && emphasis == .pulse && pulsing ? 1.08 : 1)
            .onAppear {
                // Reduce Motion keeps the glow but not the pulse.
                guard emphasized, emphasis == .pulse, !reduceMotion else { return }
                withAnimation(.easeInOut(duration: 0.8).repeatForever(autoreverses: true)) { pulsing = true }
            }
    }

    private var glowColor: Color {
        element.type == .callout ? StagePalette.tone(element.tone) : .white
    }

    @ViewBuilder private var content: some View {
        switch element.type {
        case .hotspot:
            VStack(spacing: 4) {
                Circle()
                    .fill(.white.opacity(0.9))
                    .frame(width: large ? 26 : 16, height: large ? 26 : 16)
                    .overlay(Circle().stroke(.white.opacity(0.5), lineWidth: 6).scaleEffect(1.6))
                if let label = element.label {
                    Text(label)
                        .font(large ? .title3.bold() : .caption.bold())
                        .foregroundStyle(.white)
                        .padding(.horizontal, 8)
                        .padding(.vertical, 3)
                        .background(.black.opacity(0.55), in: Capsule())
                }
            }
        case .label:
            Text(element.text ?? element.label ?? "")
                .font(large ? .title3.weight(.semibold) : .caption.weight(.semibold))
                .foregroundStyle(.black)
                .padding(.horizontal, 10)
                .padding(.vertical, 4)
                .background(.white.opacity(0.9), in: Capsule())
        case .callout:
            Text(element.text ?? element.label ?? "")
                .font(large ? .title3 : .caption)
                .foregroundStyle(.white)
                .frame(maxWidth: large ? 340 : 180, alignment: .leading)
                .padding(large ? 14 : 8)
                .background(
                    RoundedRectangle(cornerRadius: 8)
                        .fill(.black.opacity(0.7))
                        .overlay(RoundedRectangle(cornerRadius: 8).stroke(StagePalette.tone(element.tone), lineWidth: 2))
                )
        }
    }
}

/// The scene's text panel, docked to one side.
struct PanelView: View {
    var panel: Panel
    var dock: Dock
    var large: Bool

    var body: some View {
        let card = VStack(alignment: .leading, spacing: large ? 14 : 8) {
            ForEach(Array(panel.blocks.enumerated()), id: \.offset) { _, block in
                BlockView(block: block, large: large)
            }
        }
        .padding(large ? 24 : 12)
        .frame(maxWidth: dock == .full ? .infinity : (large ? 520 : 260), alignment: .leading)
        .background(.ultraThinMaterial, in: RoundedRectangle(cornerRadius: 14))
        .environment(\.colorScheme, .dark)

        switch dock {
        case .leading: HStack { card; Spacer() }
        case .trailing: HStack { Spacer(); card }
        case .bottom: VStack { Spacer(); card }
        case .full: card
        }
    }
}

/// One deck block (rust/forge-deck `Block`). Kinds the stage doesn't draw yet show
/// their text, if any.
struct BlockView: View {
    var block: JSONValue
    var large: Bool

    var body: some View {
        let type = block["type"]?.string ?? ""
        switch type {
        case "heading", "title":
            Text(block["text"]?.string ?? "").font(large ? .largeTitle.bold() : .headline)
        case "callout":
            HStack(alignment: .top, spacing: 8) {
                RoundedRectangle(cornerRadius: 2)
                    .fill(StagePalette.tone(Tone(rawValue: block["tone"]?.string ?? "")))
                    .frame(width: 4)
                Text(block["text"]?.string ?? "").font(large ? .title2 : .callout)
            }
            .fixedSize(horizontal: false, vertical: true)
        case "bullets", "list":
            VStack(alignment: .leading, spacing: 6) {
                ForEach(Array(items.enumerated()), id: \.offset) { _, item in
                    Label(item, systemImage: "circle.fill").labelStyle(BulletStyle(large: large))
                }
            }
        default:
            if let text = block["text"]?.string {
                Text(text).font(large ? .title2 : .body)
            }
        }
    }

    private var items: [String] {
        guard case .array(let values)? = block["items"] else { return [] }
        return values.compactMap { $0.string ?? $0["text"]?.string }
    }
}

struct BulletStyle: LabelStyle {
    var large: Bool

    func makeBody(configuration: Configuration) -> some View {
        HStack(alignment: .firstTextBaseline, spacing: 10) {
            configuration.icon.font(.system(size: large ? 8 : 5))
            configuration.title.font(large ? .title2 : .body)
        }
    }
}

/// The prompt of the beat's interaction. The big screen asks the room to answer on
/// their devices; it never shows answers before the reveal.
struct InteractionBanner: View {
    var interaction: Interaction
    var audience: StageAudience

    var body: some View {
        let large = audience == .bigScreen
        VStack(spacing: 4) {
            Text(interaction.prompt)
                .font(large ? .system(size: 34, weight: .bold) : .headline)
            if audience == .bigScreen {
                Text("Answer on your device")
                    .font(.title3)
                    .foregroundStyle(.white.opacity(0.75))
            }
        }
        .multilineTextAlignment(.center)
        .foregroundStyle(.white)
        .padding(.horizontal, large ? 30 : 14)
        .padding(.vertical, large ? 16 : 8)
        .background(StagePalette.brand(.ember).opacity(0.94), in: RoundedRectangle(cornerRadius: 12))
    }
}
