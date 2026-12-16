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
