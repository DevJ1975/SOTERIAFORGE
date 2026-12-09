import SwiftUI

// Soteria Forge design tokens v1.0 (SFG-SPC-FRG-011) for the Swift apps. The web apps read
// the same values from libs/ui/src/styles/forge/tokens.css; keep the two in step
// (ForgeBrandTests compares them).
//
// Tenants can re-brand: their branding `colors` may override any `--sf-*` token, as on
// the web, and their logo replaces the Forge shield. `ForgeTheme` carries the result
// through the SwiftUI environment.

/// The Forge palette, by token name (without the `--sf-` prefix).
public enum BrandToken: String, CaseIterable, Sendable {
    // Brand
    case charcoal = "charcoal"
    case charcoal2 = "charcoal-2"
    case charcoal3 = "charcoal-3"
    case ember = "ember"
    case emberDark = "ember-dark"
    case emberSoft = "ember-soft"
    case emberOnSoft = "ember-on-soft"
    case flame = "flame"
    case gold = "gold"
    case flameCream = "flame-cream"
    case amber = "amber"
    // Neutrals
    case cream = "cream"
    case surface = "surface"
    case line = "line"
    case mutedBg = "muted-bg"
    case ink = "ink"
    case ink2 = "ink-2"
    case muted = "muted"
    case placeholder = "placeholder"
    // Status
    case success = "success"
    case successSoft = "success-soft"
    case successInk = "success-ink"
    case danger = "danger"
    case dangerSoft = "danger-soft"
    case warning = "warning"
    // Engage (dark)
    case darkBg = "dark-bg"
    case darkPane = "dark-pane"
    case darkLine = "dark-line"
    case darkInset = "dark-inset"
    case darkText = "dark-text"

    /// The Forge default, as `#RRGGBB`.
    public var hex: String {
        switch self {
        case .charcoal: "#1B1E23"
        case .charcoal2: "#242830"
        case .charcoal3: "#2E333C"
        case .ember: "#DC481B"
        case .emberDark: "#AE3A14"
        case .emberSoft: "#FFF1EB"
        case .emberOnSoft: "#B33A12"
        case .flame: "#F69A3C"
        case .gold: "#FFC774"
        case .flameCream: "#FFE6B0"
        case .amber: "#F5B82E"
        case .cream: "#F6F3EC"
        case .surface: "#FFFFFF"
        case .line: "#E6E1D8"
        case .mutedBg: "#F1EEE7"
        case .ink: "#1B1E23"
        case .ink2: "#4B5563"
        case .muted: "#6B7280"
        case .placeholder: "#9AA3AF"
        case .success: "#1E9E6A"
        case .successSoft: "#E6F6EF"
        case .successInk: "#0F5E3C"
        case .danger: "#C0392B"
        case .dangerSoft: "#FFF5F5"
        case .warning: "#F2A900"
        case .darkBg: "#16181C"
        case .darkPane: "#1F2228"
        case .darkLine: "#2B2F36"
        case .darkInset: "#15171B"
        case .darkText: "#C9CED6"
        }
    }

    /// The CSS custom property this token is on the web.
    public var cssName: String { "--sf-\(rawValue)" }
}

/// Spacing, radius and sizes from the tokens (points = CSS pixels).
public enum BrandMetric {
    public static let space1: CGFloat = 4
    public static let space2: CGFloat = 8
    public static let space3: CGFloat = 12
    public static let space4: CGFloat = 16
    public static let space5: CGFloat = 20
    public static let space6: CGFloat = 24
    public static let space8: CGFloat = 32
    public static let space10: CGFloat = 40
    public static let radiusSm: CGFloat = 8
    public static let radiusMd: CGFloat = 12
    public static let radiusLg: CGFloat = 14
    public static let radiusXl: CGFloat = 16
    /// Buttons and inputs: the minimum touch target.
    public static let controlHeight: CGFloat = 44
}

extension Color {
    /// `#RGB`, `#RRGGBB` or `#RRGGBBAA`. Nil for anything else (a CSS `var(...)`, a name).
    public init?(hex: String) {
        var text = hex.trimmingCharacters(in: .whitespaces)
        guard text.hasPrefix("#") else { return nil }
        text.removeFirst()
        if text.count == 3 { text = text.map { "\($0)\($0)" }.joined() }
        guard text.count == 6 || text.count == 8, let value = UInt64(text, radix: 16) else { return nil }
        let rgba = text.count == 6 ? value << 8 | 0xFF : value
        self.init(
            .sRGB,
            red: Double((rgba >> 24) & 0xFF) / 255,
            green: Double((rgba >> 16) & 0xFF) / 255,
            blue: Double((rgba >> 8) & 0xFF) / 255,
            opacity: Double(rgba & 0xFF) / 255
        )
    }
}

/// The palette in use: Forge's, with a tenant's overrides on top.
public struct ForgeTheme: Sendable, Equatable {
    public private(set) var hexes: [BrandToken: String]
    /// The tenant's logo, if it has one (else the Forge shield).
    public var logoURL: URL?
    public var tenantName: String?

    public init(overrides: [String: String] = [:], logoURL: URL? = nil, tenantName: String? = nil) {
        var hexes: [BrandToken: String] = [:]
        for token in BrandToken.allCases {
            let custom = overrides[token.cssName].flatMap { Color(hex: $0) == nil ? nil : $0 }
            hexes[token] = custom ?? token.hex
        }
        self.hexes = hexes
        self.logoURL = logoURL
        self.tenantName = tenantName
    }

    public static let forge = ForgeTheme()

    public func color(_ token: BrandToken) -> Color {
        Color(hex: hexes[token] ?? token.hex) ?? .clear
    }

    public var charcoal: Color { color(.charcoal) }
    public var charcoal2: Color { color(.charcoal2) }
    public var charcoal3: Color { color(.charcoal3) }
    public var ember: Color { color(.ember) }
    public var emberDark: Color { color(.emberDark) }
    public var emberSoft: Color { color(.emberSoft) }
    public var emberOnSoft: Color { color(.emberOnSoft) }
    public var flame: Color { color(.flame) }
    public var gold: Color { color(.gold) }
    public var flameCream: Color { color(.flameCream) }
    public var amber: Color { color(.amber) }
    public var cream: Color { color(.cream) }
    public var surface: Color { color(.surface) }
    public var line: Color { color(.line) }
    public var ink: Color { color(.ink) }
    public var ink2: Color { color(.ink2) }
    public var muted: Color { color(.muted) }
    public var success: Color { color(.success) }
    public var danger: Color { color(.danger) }
    public var warning: Color { color(.warning) }
    public var darkBg: Color { color(.darkBg) }
    public var darkPane: Color { color(.darkPane) }
    public var darkLine: Color { color(.darkLine) }
    public var darkText: Color { color(.darkText) }

    /// The ember gradient (progress, XP bars, primary highlights).
    public var emberGradient: LinearGradient {
        LinearGradient(colors: [ember, flame], startPoint: .leading, endPoint: .trailing)
    }
}

private struct ForgeThemeKey: EnvironmentKey {
    static let defaultValue = ForgeTheme.forge
}

extension EnvironmentValues {
    public var forgeTheme: ForgeTheme {
        get { self[ForgeThemeKey.self] }
        set { self[ForgeThemeKey.self] = newValue }
    }
}

extension View {
    /// Put a theme in the environment and make its ember the tint (accent) color.
    public func forgeTheme(_ theme: ForgeTheme) -> some View {
        environment(\.forgeTheme, theme).tint(theme.ember)
    }
}

// MARK: - Type

/// The Forge type scale. The web uses Inter; the apps use the system font (SF Pro), which
/// sits close to Inter. Text sizes follow the matching iOS text styles, so they grow with
/// the reader's Dynamic Type setting (phase 9); at the default setting they match the web
/// sizes. The big-screen display and the score digits stay fixed.
public enum BrandFont {
    /// 88 pt black: the big-screen display size (scaled down to fit).
    public static var display: Font { Font.system(size: 88, weight: .heavy) }
    /// 28 pt bold (`title`): page titles.
    public static var pageTitle: Font { Font.system(.title, weight: .bold) }
    /// 20 pt semibold (`title3`): section titles.
    public static var sectionTitle: Font { Font.system(.title3, weight: .semibold) }
    /// 15 pt (`subheadline`).
    public static var body: Font { Font.system(.subheadline) }
    public static var bodyMedium: Font { Font.system(.subheadline, weight: .medium) }
    /// 13 pt (`footnote`).
    public static var small: Font { Font.system(.footnote) }
    /// 12 pt medium (`caption`).
    public static var caption: Font { Font.system(.caption, weight: .medium) }
    /// Scores and timers: rounded digits that don't jump.
    public static func score(_ size: CGFloat) -> Font {
        .system(size: size, weight: .heavy, design: .rounded).monospacedDigit()
    }
}

// MARK: - Controls

/// The primary action: ember fill, white text, 12 pt radius, 44 pt tall.
public struct ForgePrimaryButtonStyle: ButtonStyle {
    @Environment(\.forgeTheme) private var theme
    @Environment(\.isEnabled) private var isEnabled

    public init() {}

    public func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(BrandFont.bodyMedium.weight(.semibold))
            .foregroundStyle(Color.white)
            .padding(.horizontal, BrandMetric.space5)
            .frame(minHeight: BrandMetric.controlHeight)
            .background(
                RoundedRectangle(cornerRadius: BrandMetric.radiusMd, style: .continuous)
                    .fill(configuration.isPressed ? theme.emberDark : theme.ember)
            )
            .opacity(isEnabled ? 1 : 0.45)
    }
}

/// The secondary action: surface fill with a line border, ink text.
public struct ForgeSecondaryButtonStyle: ButtonStyle {
    @Environment(\.forgeTheme) private var theme
    @Environment(\.isEnabled) private var isEnabled
    public var dark: Bool

    public init(dark: Bool = false) {
        self.dark = dark
    }

    public func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(BrandFont.bodyMedium)
            .foregroundStyle(dark ? theme.darkText : theme.ink)
            .padding(.horizontal, BrandMetric.space5)
            .frame(minHeight: BrandMetric.controlHeight)
            .background(
                RoundedRectangle(cornerRadius: BrandMetric.radiusMd, style: .continuous)
                    .fill(dark ? theme.darkPane : theme.surface)
            )
            .overlay(
                RoundedRectangle(cornerRadius: BrandMetric.radiusMd, style: .continuous)
                    .stroke(dark ? theme.darkLine : theme.line, lineWidth: 1)
            )
            .opacity(configuration.isPressed ? 0.8 : (isEnabled ? 1 : 0.45))
    }
}

extension ButtonStyle where Self == ForgePrimaryButtonStyle {
    public static var forgePrimary: ForgePrimaryButtonStyle { ForgePrimaryButtonStyle() }
}

extension ButtonStyle where Self == ForgeSecondaryButtonStyle {
    public static var forgeSecondary: ForgeSecondaryButtonStyle { ForgeSecondaryButtonStyle() }
    public static var forgeSecondaryDark: ForgeSecondaryButtonStyle { ForgeSecondaryButtonStyle(dark: true) }
}

/// A card: surface fill, line border, 16 pt radius.
public struct ForgeCard: ViewModifier {
    @Environment(\.forgeTheme) private var theme
    public var dark: Bool

    public func body(content: Content) -> some View {
        content
            .padding(BrandMetric.space4)
            .background(
                RoundedRectangle(cornerRadius: BrandMetric.radiusXl, style: .continuous)
                    .fill(dark ? theme.darkPane : theme.surface)
            )
            .overlay(
                RoundedRectangle(cornerRadius: BrandMetric.radiusXl, style: .continuous)
                    .stroke(dark ? theme.darkLine : theme.line, lineWidth: 1)
            )
    }
}

extension View {
    public func forgeCard(dark: Bool = false) -> some View {
        modifier(ForgeCard(dark: dark))
    }
}
