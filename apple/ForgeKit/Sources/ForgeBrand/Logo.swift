import SwiftUI

/// The Forge shield, drawn from libs/ui/src/assets/forge/logo/forge-shield.svg
/// (viewBox 10 6 100 112), so it is sharp at any size on any screen.
public struct ForgeShield: View {
    public init() {}

    public var body: some View {
        Canvas { context, size in ShieldArt.draw(&context, size: size) }
        .aspectRatio(100 / 112, contentMode: .fit)
        .accessibilityLabel("Soteria Forge")
    }
}

/// The shield drawing, kept out of the view so the canvas closure needs no actor.
enum ShieldArt {
    static func draw(_ context: inout GraphicsContext, size: CGSize) {
        let scale = min(size.width / 100, size.height / 112)
        let drawn = CGSize(width: 100 * scale, height: 112 * scale)
        context.translateBy(x: (size.width - drawn.width) / 2, y: (size.height - drawn.height) / 2)
        context.scaleBy(x: scale, y: scale)
        context.translateBy(x: -10, y: -6)

        let shield = Self.shield
        context.drawLayer { layer in
            layer.clip(to: shield)
            layer.fill(
                Path(CGRect(x: 0, y: 0, width: 120, height: 120)),
                with: .linearGradient(
                    Gradient(colors: [Self.hex(0xF69A3C), Self.hex(0xD8451A)]),
                    startPoint: CGPoint(x: 0, y: 0),
                    endPoint: CGPoint(x: 36, y: 120)
                )
            )
            layer.fill(Self.polygon([(60, 12), (20, 25), (20, 58), (60, 112)]), with: .color(Self.hex(0xAE3A14)))
            layer.fill(Self.polygon([(60, 12), (100, 25), (100, 58), (60, 112)]), with: .color(Self.hex(0xDC481B)))
            layer.fill(
                Self.polygon([(60, 12), (100, 25), (70, 33), (60, 26)]),
                with: .color(Self.hex(0xFFC774).opacity(0.85))
            )
        }
        context.fill(
            Self.flame,
            with: .linearGradient(
                Gradient(colors: [Self.hex(0xFFE6B0), Self.hex(0xF8D38A)]),
                startPoint: CGPoint(x: 60, y: 40),
                endPoint: CGPoint(x: 60, y: 98)
            )
        )
        context.fill(Self.core, with: .color(Self.hex(0xE8551F)))
        context.stroke(shield, with: .color(Self.hex(0x1B1E23).opacity(0.6)), lineWidth: 3)
    }

    static func hex(_ value: UInt32) -> Color {
        Color(
            .sRGB,
            red: Double((value >> 16) & 0xFF) / 255,
            green: Double((value >> 8) & 0xFF) / 255,
            blue: Double(value & 0xFF) / 255
        )
    }

    static func polygon(_ points: [(CGFloat, CGFloat)]) -> Path {
        var path = Path()
        path.addLines(points.map { CGPoint(x: $0.0, y: $0.1) })
        path.closeSubpath()
        return path
    }

    static var shield: Path {
        var p = Path()
        p.move(to: CGPoint(x: 60, y: 12))
        p.addLine(to: CGPoint(x: 100, y: 25))
        p.addLine(to: CGPoint(x: 100, y: 58))
        p.addCurve(to: CGPoint(x: 60, y: 112), control1: CGPoint(x: 100, y: 85), control2: CGPoint(x: 83, y: 104))
        p.addCurve(to: CGPoint(x: 20, y: 58), control1: CGPoint(x: 37, y: 104), control2: CGPoint(x: 20, y: 85))
        p.addLine(to: CGPoint(x: 20, y: 25))
        p.closeSubpath()
        return p
    }

    static var flame: Path {
        var p = Path()
        p.move(to: CGPoint(x: 60, y: 40))
        p.addCurve(to: CGPoint(x: 77, y: 74), control1: CGPoint(x: 64, y: 55), control2: CGPoint(x: 77, y: 59))
        p.addCurve(to: CGPoint(x: 60, y: 98), control1: CGPoint(x: 77, y: 88), control2: CGPoint(x: 69, y: 98))
        p.addCurve(to: CGPoint(x: 43, y: 74), control1: CGPoint(x: 51, y: 98), control2: CGPoint(x: 43, y: 88))
        p.addCurve(to: CGPoint(x: 54, y: 51), control1: CGPoint(x: 43, y: 64), control2: CGPoint(x: 51, y: 59))
        p.addCurve(to: CGPoint(x: 58, y: 47), control1: CGPoint(x: 55, y: 55), control2: CGPoint(x: 58, y: 54))
        p.addCurve(to: CGPoint(x: 60, y: 40), control1: CGPoint(x: 58, y: 44), control2: CGPoint(x: 59, y: 42))
        p.closeSubpath()
        return p
    }

    static var core: Path {
        var p = Path()
        p.move(to: CGPoint(x: 60, y: 67))
        p.addCurve(to: CGPoint(x: 67, y: 83), control1: CGPoint(x: 61, y: 74), control2: CGPoint(x: 67, y: 77))
        p.addCurve(to: CGPoint(x: 60, y: 93), control1: CGPoint(x: 67, y: 89), control2: CGPoint(x: 64, y: 93))
        p.addCurve(to: CGPoint(x: 53, y: 83), control1: CGPoint(x: 56, y: 93), control2: CGPoint(x: 53, y: 89))
        p.addCurve(to: CGPoint(x: 60, y: 67), control1: CGPoint(x: 53, y: 77), control2: CGPoint(x: 59, y: 74))
        p.closeSubpath()
        return p
    }
}

/// The logo for the current theme: the tenant's logo when it has one, else the Forge
/// shield with the wordmark. `onDark` picks the wordmark color.
public struct BrandLockup: View {
    @Environment(\.forgeTheme) private var theme
    public var height: CGFloat
    public var onDark: Bool
    public var showsProduct: Bool

    public init(height: CGFloat = 32, onDark: Bool = false, showsProduct: Bool = true) {
        self.height = height
        self.onDark = onDark
        self.showsProduct = showsProduct
    }

    public var body: some View {
        if let url = theme.logoURL {
            AsyncImage(url: url) { image in
                image.resizable().scaledToFit()
            } placeholder: {
                forgeLockup
            }
            .frame(height: height)
            .accessibilityLabel(theme.tenantName ?? "Logo")
        } else {
            forgeLockup
        }
    }

    private var forgeLockup: some View {
        HStack(spacing: height * 0.3) {
            ForgeShield().frame(height: height)
            VStack(alignment: .leading, spacing: 0) {
                Text("Soteria Forge")
                    .font(.system(size: height * 0.5, weight: .heavy))
                    .foregroundStyle(onDark ? Color.white : theme.ink)
                if showsProduct {
                    Text("IMMERSIVE")
                        .font(.system(size: height * 0.26, weight: .bold))
                        .tracking(height * 0.06)
                        .foregroundStyle(theme.ember)
                }
            }
        }
        .accessibilityElement(children: .combine)
        .accessibilityLabel("Soteria Forge Immersive")
    }
}
