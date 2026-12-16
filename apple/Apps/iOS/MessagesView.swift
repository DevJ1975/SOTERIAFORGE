import SwiftUI
import ForgeAPI
import ForgeBrand
import ForgeLearn

/// Messages: announcements from the learner's company and from Soteria Forge, newest
/// first. A tapped notification opens this screen on the message it was about.
///
/// The notification is only the doorbell; this list is where the message lives, so a
/// person with notifications off (or who swiped one away) still sees it. Opening the
/// screen counts as reading everything on it, like a mail app's badge.
struct MessagesView: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme
    /// The message a notification pointed at, scrolled to and highlighted once.
    @Binding var focus: String?

    @State private var loaded = false
    @State private var highlighted: String?

    var body: some View {
        NavigationStack {
            ScrollViewReader { reader in
                List {
                    if app.messages.isEmpty {
                        Text(loaded
                             ? "No messages yet. Announcements from your company and from Soteria Forge show up here."
                             : "Loading messages…")
                            .foregroundStyle(theme.ink2)
                    }
                    ForEach(app.messages) { message in
                        MessageRow(message: message, highlighted: message.id == highlighted)
                            .id(message.id)
                    }
                }
                .navigationTitle("Messages")
                .refreshable { await refresh() }
                .task {
                    await refresh()
                    scrollToFocus(reader)
                }
                .onChange(of: focus) { _, _ in
                    Task {
                        await refresh()
                        scrollToFocus(reader)
                    }
                }
            }
        }
    }

    private func refresh() async {
        await app.loadMessages()
        loaded = true
        app.markMessagesRead()
    }

    private func scrollToFocus(_ reader: ScrollViewProxy) {
        guard let id = focus else { return }
        focus = nil
        guard app.messages.contains(where: { $0.id == id }) else { return }
        highlighted = id
        withAnimation { reader.scrollTo(id, anchor: .top) }
    }
}

private struct MessageRow: View {
    @Environment(\.forgeTheme) private var theme
    @Environment(\.openURL) private var openURL
    let message: Announcement
    let highlighted: Bool

    var body: some View {
        VStack(alignment: .leading, spacing: BrandMetric.space2) {
            HStack(alignment: .firstTextBaseline) {
                Text(message.title).font(BrandFont.bodyMedium).foregroundStyle(theme.ink)
                Spacer()
                if let date = message.createdDate {
                    Text(date.formatted(date: .abbreviated, time: .shortened))
                        .font(BrandFont.caption)
                        .foregroundStyle(theme.muted)
                }
            }
            if message.fromForge {
                Label("From Soteria Forge", systemImage: "checkmark.seal")
                    .font(BrandFont.caption)
                    .foregroundStyle(theme.ember)
            }
            Text(message.body)
                .font(BrandFont.body)
                .foregroundStyle(theme.ink2)
                .textSelection(.enabled)
            // Only https links reach the app (the server refuses anything else), and they
            // open in Safari: an announcement never drives the app itself.
            if let url = message.url, url.scheme == "https" {
                Button {
                    openURL(url)
                } label: {
                    Label(url.host ?? "Open link", systemImage: "arrow.up.right.square")
                }
                .font(BrandFont.bodyMedium)
            }
        }
        .padding(.vertical, BrandMetric.space2)
        .listRowBackground(highlighted ? theme.ember.opacity(0.08) : nil)
        .accessibilityElement(children: .combine)
    }
}

/// The App Store button and the words around an update, shared by the Home banner and
/// the "update required" screen.
struct UpdateLink: View {
    @Environment(AppModel.self) private var app
    @Environment(\.openURL) private var openURL

    var body: some View {
        if let text = app.updateInfo?.storeUrl, let url = URL(string: text) {
            Button("Update in the App Store") { openURL(url) }
                .buttonStyle(.forgePrimary)
        } else {
            // No store link set on the server (a TestFlight or company-managed install):
            // MDM or TestFlight delivers the update, so just say where to look.
            Text("Open the App Store or TestFlight, or ask your IT team for the update.")
        }
    }
}

/// Full screen, in front of everything, when the server says this build is too old to
/// keep working (FORGE_IOS_MINIMUM_VERSION). Lessons in progress are saved on the device,
/// so nothing is lost by stopping here.
struct UpdateRequiredView: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme

    var body: some View {
        VStack(spacing: BrandMetric.space4) {
            Image(systemName: "arrow.down.app")
                .font(.system(size: 56))
                .foregroundStyle(theme.ember)
            Text("Update Forge to keep going")
                .font(BrandFont.pageTitle)
                .foregroundStyle(theme.ink)
                .multilineTextAlignment(.center)
            Text(app.updateInfo?.note ?? "This version of the app is too old for Forge. Anything you've done is saved and will be there after the update.")
                .font(BrandFont.body)
                .foregroundStyle(theme.ink2)
                .multilineTextAlignment(.center)
            UpdateLink()
        }
        .padding(BrandMetric.space6)
        .frame(maxWidth: 520)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(theme.cream.ignoresSafeArea())
    }
}
