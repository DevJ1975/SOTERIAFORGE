import SwiftUI
import ForgeAPI
import ForgeBrand
import ForgeLearn

/// Updates: announcements from the learner's organization and from Soteria Forge, newest
/// first. People with notifications on got each one as a push too; this is where everyone
/// (and anyone who swiped the notification away) can read them.
struct UpdatesView: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme
    @Environment(\.openURL) private var openURL

    var body: some View {
        NavigationStack {
            ScrollView {
                LazyVStack(alignment: .leading, spacing: BrandMetric.space3) {
                    if let items = app.updates {
                        if items.isEmpty {
                            empty
                        } else {
                            ForEach(items) { item in card(item) }
                        }
                    } else {
                        ProgressView().frame(maxWidth: .infinity, minHeight: 120)
                    }
                }
                .padding(BrandMetric.space4)
                .frame(maxWidth: 760)
                .frame(maxWidth: .infinity)
            }
            .background(theme.cream.ignoresSafeArea())
            .navigationTitle("Updates")
            .refreshable { await app.refreshUpdates() }
        }
        .task {
            await app.refreshUpdates()
            app.markUpdatesSeen()
        }
        .onChange(of: app.updates) { _, _ in app.markUpdatesSeen() }
    }

    private var empty: some View {
        VStack(spacing: BrandMetric.space2) {
            Image(systemName: "megaphone")
                .font(.system(size: 36))
                .foregroundStyle(theme.ink2)
                .accessibilityHidden(true)
            Text("No updates yet")
                .font(BrandFont.bodyMedium)
                .foregroundStyle(theme.ink)
            Text("News from your organization and from Soteria Forge shows up here.")
                .font(BrandFont.small)
                .foregroundStyle(theme.ink2)
                .multilineTextAlignment(.center)
        }
        .frame(maxWidth: .infinity)
        .padding(.vertical, BrandMetric.space6)
    }

    private func card(_ item: Announcement) -> some View {
        VStack(alignment: .leading, spacing: BrandMetric.space2) {
            HStack(spacing: BrandMetric.space2) {
                Image(systemName: item.source == .forge ? "sparkles" : "building.2")
                    .foregroundStyle(theme.ember)
                    .accessibilityHidden(true)
                Text(item.sourceName)
                    .font(BrandFont.small)
                    .foregroundStyle(theme.ink2)
                Spacer()
                if let date = item.date {
                    Text(date, format: .relative(presentation: .named))
                        .font(BrandFont.small)
                        .foregroundStyle(theme.ink2)
                }
            }
            Text(item.title)
                .font(BrandFont.bodyMedium)
                .foregroundStyle(theme.ink)
                .accessibilityAddTraits(.isHeader)
            Text(item.body)
                .font(BrandFont.body)
                .foregroundStyle(theme.ink)
                .fixedSize(horizontal: false, vertical: true)
            if let link = item.link {
                Button("Learn more") { openURL(link) }
                    .font(BrandFont.bodyMedium)
                    .accessibilityHint("Opens \(link.host ?? "the page") in Safari")
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .forgeCard()
        .accessibilityElement(children: .combine)
    }
}
