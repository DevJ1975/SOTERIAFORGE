import SwiftUI
import ForgeBrand

/// The branded sign-in layout: cream canvas, the logo, and a card holding the form.
struct SignInScreen<Content: View>: View {
    @Environment(\.forgeTheme) private var theme
    let title: String
    let subtitle: String
    @ViewBuilder let content: () -> Content

    var body: some View {
        ScrollView {
            VStack(spacing: BrandMetric.space6) {
                BrandLockup(height: 44)
                    .padding(.top, BrandMetric.space10)
                VStack(alignment: .leading, spacing: BrandMetric.space4) {
                    Text(title).font(BrandFont.pageTitle).foregroundStyle(theme.ink)
                    Text(subtitle).font(BrandFont.body).foregroundStyle(theme.ink2)
                    content()
                }
                .forgeCard()
                .frame(maxWidth: 440)
                LegalLinks()
            }
            .padding(BrandMetric.space6)
            .frame(maxWidth: .infinity)
        }
        .background(theme.cream.ignoresSafeArea())
    }
}

extension View {
    /// A Forge text field: surface fill, line border, 12 pt radius, 44 pt tall.
    func forgeField() -> some View {
        modifier(ForgeField())
    }
}

struct ForgeField: ViewModifier {
    @Environment(\.forgeTheme) private var theme

    func body(content: Content) -> some View {
        content
            .padding(.horizontal, BrandMetric.space3)
            .frame(minHeight: BrandMetric.controlHeight)
            .background(theme.surface, in: RoundedRectangle(cornerRadius: BrandMetric.radiusMd))
            .overlay(RoundedRectangle(cornerRadius: BrandMetric.radiusMd).stroke(theme.line, lineWidth: 1))
    }
}

// MARK: - Public pages

/// Pages on the public Forge website (the storefront), for links inside the app.
enum ForgePages {
    /// `path` on www. of the website that goes with this API: www.soteriaforge.online
    /// for production, the company's own domain for a private deployment.
    static func url(_ path: String, webOrigin: URL?) -> URL {
        var root = webOrigin?.host ?? "soteriaforge.online"
        if root.hasPrefix("www.") { root.removeFirst(4) }
        // Both parts are ours (a host from a parsed URL, a path from this file), so
        // this can't produce an invalid URL; the fallback is only there to avoid a `!`.
        return URL(string: "https://www.\(root)/\(path)") ?? URL(fileURLWithPath: "/")
    }
}

/// Privacy policy and terms. Apple wants the privacy policy reachable inside the app,
/// not only on the App Store page, so it sits under the sign-in card and in Account.
struct LegalLinks: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme

    var body: some View {
        HStack(spacing: BrandMetric.space4) {
            Link("Privacy policy", destination: ForgePages.url("privacy", webOrigin: app.webOrigin))
            Link("Terms of use", destination: ForgePages.url("terms", webOrigin: app.webOrigin))
        }
        .font(BrandFont.small)
        .foregroundStyle(theme.ink2)
    }
}
