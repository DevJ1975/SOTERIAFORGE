import SwiftUI
import ForgeCore

/// Where things land on screen in a 360 panorama (phase 8). Kit coordinates: `x` is yaw
/// (0 to 1000 is one full turn) and `y` is pitch (0 straight up, 1000 straight down).
/// At zoom 1000 the screen shows a quarter turn (90 degrees); the camera's `x` is the
/// direction it faces, plus whatever the learner has dragged.
public struct PanoramaProjection: Sendable, Equatable {
    /// The direction faced, in thousandths of a turn.
    public var yaw: Double
    /// The pitch at the centre of the screen, in thousandths.
    public var pitch: Double
    /// 1 at zoom 1000; 2 is twice as close.
    public var scale: Double
    public var size: CGSize

    public static let quarterTurn = 250.0

    public init(camera: SceneKitInfo.Camera, dragYaw: Double = 0, size: CGSize) {
        yaw = Self.wrap(Double(camera.x) + dragYaw)
        pitch = Double(camera.y)
        scale = max(Double(camera.zoom), 1000) / 1000
        self.size = size
    }

    /// Screen points per thousandth of a turn.
    public var pointsPerUnit: Double { Double(size.width) * scale / Self.quarterTurn }

    /// A kit point on screen. `x` may fall off either edge (behind the viewer).
    public func point(x: Double, y: Double) -> CGPoint {
        var dx = x - yaw
        dx -= 1000 * (dx / 1000).rounded()  // the short way round: -500..<500
        let w = Double(size.width), h = Double(size.height)
        return CGPoint(x: w / 2 + dx * pointsPerUnit, y: h / 2 + (y - pitch) / 1000 * h * scale)
    }

    /// A tap on screen back to kit thousandths.
    public func tap(_ point: CGPoint) -> Tap? {
        guard size.width > 0, size.height > 0 else { return nil }
        let w = Double(size.width), h = Double(size.height)
        let x = Self.wrap(yaw + (Double(point.x) - w / 2) / pointsPerUnit)
        let y = pitch + (Double(point.y) - h / 2) / (h * scale) * 1000
        guard (0...1000).contains(y) else { return nil }
        return Tap(x: Int(x.rounded()) % 1000, y: Int(y.rounded()))
    }

    /// Whether something at this screen x is in view (with a margin for its label).
    public func visible(_ point: CGPoint, margin: Double = 120) -> Bool {
        Double(point.x) > -margin && Double(point.x) < Double(size.width) + margin
    }

    public static func wrap(_ x: Double) -> Double {
        let r = x.truncatingRemainder(dividingBy: 1000)
        return r < 0 ? r + 1000 : r
    }
}

/// The panorama itself: the backdrop with a horizon and compass ticks (until 360 art
/// ships for the kit), the kit's anchors and the plan's elements, wrapped around.
struct PanoramaScene: View {
    var plan: BeatPlan
    var kit: SceneKitInfo?
    var projection: PanoramaProjection
    var audience: StageAudience
    var marks: [Tap]

    var body: some View {
        let p = projection
        ZStack(alignment: .topLeading) {
            LinearGradient(
                colors: StagePalette.backdrop(plan.stage.mood ?? .normal),
                startPoint: .top,
                endPoint: .bottom
            )
            // The horizon and a tick every eighth of a turn, so turning is visible.
            Rectangle()
                .fill(.white.opacity(0.12))
                .frame(height: 1)
                .position(x: p.size.width / 2, y: p.point(x: p.yaw, y: 500).y)
            ForEach(0..<8, id: \.self) { i in
                let at = p.point(x: Double(i) * 125, y: 500)
                if p.visible(at, margin: 20) {
                    Text(Self.compass[i])
                        .font(.system(size: 10, weight: .semibold))
                        .foregroundStyle(.white.opacity(0.35))
                        .position(x: at.x, y: at.y + 12)
                }
            }
            if let kit {
                ForEach(kit.anchors, id: \.name) { anchor in
                    let r = anchor.region
                    let at = p.point(x: r.midX, y: r.midY)
                    if p.visible(at) {
                        RoundedRectangle(cornerRadius: 6)
                            .strokeBorder(style: StrokeStyle(lineWidth: 1, dash: [4, 4]))
                            .foregroundStyle(.white.opacity(0.18))
                            .frame(width: Double(r.w) * p.pointsPerUnit, height: Double(r.h) / 1000 * Double(p.size.height) * p.scale)
                            .position(at)
                    }
                }
            }
            ForEach(plan.visible) { element in
                if let r = kit?.anchor(element.anchor)?.region {
                    let at = p.point(x: r.midX, y: r.midY)
                    if p.visible(at) {
                        ElementView(
                            element: element,
                            emphasized: plan.emphasized.contains(element.id),
                            emphasis: plan.emphasis,
                            large: audience == .bigScreen
                        )
                        .position(at)
                    }
                }
            }
            ForEach(Array(marks.enumerated()), id: \.offset) { _, tap in
                let at = p.point(x: Double(tap.x), y: Double(tap.y))
                Circle()
                    .stroke(StagePalette.brand(.amber), lineWidth: 3)
                    .background(Circle().fill(StagePalette.brand(.amber).opacity(0.25)))
                    .frame(width: 28, height: 28)
                    .position(at)
            }
        }
        .frame(width: p.size.width, height: p.size.height)
        .clipped()
    }

    static let compass = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
}
