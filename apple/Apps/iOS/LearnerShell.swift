import SwiftUI
import ForgeAPI
import ForgeBrand
import ForgeLearn

/// The places a learner can go. Order here is the order in the sidebar and tab bar.
/// On an iPhone the tab bar shows the first four and puts the rest under More, so the
/// everyday places (and Join, for a scanned class code) come first. Messages is one of
/// the four so its unread badge is always in sight.
enum LearnerSection: String, CaseIterable, Identifiable, Hashable {
    case home, training, join, messages, progress, arcade, account, help

    var id: String { rawValue }

    var title: String {
        switch self {
        case .home: "Home"
        case .training: "My training"
        case .join: "Join a class"
        case .messages: "Messages"
        case .progress: "My progress"
        case .arcade: "Arcade"
        case .account: "Account"
        case .help: "Help & support"
        }
    }

    var icon: String {
        switch self {
        case .home: "house"
        case .training: "graduationcap"
        case .join: "dot.radiowaves.left.and.right"
        case .messages: "bell"
        case .progress: "chart.bar.fill"
        case .arcade: "gamecontroller"
        case .account: "person.crop.circle"
        case .help: "questionmark.circle"
        }
    }
}

/// Signed in: a sidebar when there is room (iPad, an unfolded iPhone Duo, a wide Split
/// View window), a tab bar when there isn't (iPhone, a folded Duo, Slide Over).
///
/// Both layouts show the same section views, and anything that must survive the switch
/// (a live class in progress, the selected section) lives outside them: resizing an iPad
/// Split View flips the size class and rebuilds whichever layout is on screen.
struct LearnerShell: View {
    @Environment(AppModel.self) private var app
    @Environment(\.horizontalSizeClass) private var sizeClass
    @Environment(\.forgeTheme) private var theme
    let me: Me

    /// The section on screen. Kept in SceneStorage so the app reopens where it was.
    @SceneStorage("learnerSection") private var section: LearnerSection = .home
    /// A join link waiting for the Join a class screen.
    @State private var pendingJoin: URL?
    /// The message a tapped notification pointed at, for the Messages screen.
    @State private var messageFocus: String?
    /// The first-login tour (or a replay from Help & support).
    @State private var touring = false

    var body: some View {
        Group {
            if sizeClass == .regular {
                sidebarLayout
            } else {
                tabLayout
            }
        }
        .tint(theme.ember)
        .onAppear {
            // UI tests choose where to start; see UITestServer.openingSection.
            if let name = UITestServer.openingSection, let start = LearnerSection(rawValue: name) {
                section = start
            }
        }
        .sheet(isPresented: $touring, onDismiss: markTourSeen) {
            AppTour(compact: sizeClass != .regular)
        }
        // First sign-in on this device: show the tour once the intro has finished, so
        // the two never stack.
        .onChange(of: IntroStatus.shared.playing, initial: true) { _, playing in
            // UI test runs start signed in on every launch and would meet the tour each time.
            if !playing, !UITestServer.isRunning, !UserDefaults.standard.bool(forKey: tourKey) { touring = true }
        }
        .onChange(of: app.openedLink, initial: true) { _, link in
            // A scanned class code goes to Join a class; a "training is due" notification
            // to My training.
            switch link {
            case .join(let url)?:
                pendingJoin = url
                section = .join
                app.openedLink = nil
            case .training?:
                section = .training
                app.openedLink = nil
            case .messages(let id)?:
                messageFocus = id
                section = .messages
                app.openedLink = nil
            case nil:
                break
            }
        }
        // Keyboard on an iPad: Command-1, 2, 3... jump between sections, like the
        // sidebar order (shown in the Command-key overlay).
        .background {
            ForEach(Array(LearnerSection.allCases.enumerated()), id: \.element) { index, item in
                // Invisible but still in the hierarchy (`.hidden()` would also switch off
                // the shortcut), and out of the way of VoiceOver and taps.
                Button(item.title) { section = item }
                    .keyboardShortcut(KeyEquivalent(Character(String(index + 1))), modifiers: .command)
                    .opacity(0)
                    .allowsHitTesting(false)
                    .accessibilityHidden(true)
            }
        }
    }

    private var sidebarLayout: some View {
        NavigationSplitView {
            List(selection: Binding<LearnerSection?>(get: { section }, set: { if let new = $0 { section = new } })) {
                Section {
                    ForEach(LearnerSection.allCases) { item in
                        Label(item.title, systemImage: item.icon)
                            .badge(badge(for: item))
                            .accessibilityIdentifier("sidebar.\(item.rawValue)")
                            .tag(item)
                    }
                } header: {
                    SidebarHeader(me: me)
                }
            }
            .navigationSplitViewColumnWidth(min: 220, ideal: 260, max: 320)
            .scrollContentBackground(.hidden)
            .background(theme.cream)
        } detail: {
            content(section)
        }
    }

    private var tabLayout: some View {
        TabView(selection: $section) {
            ForEach(LearnerSection.allCases) { item in
                content(item)
                    .tabItem { Label(item.title, systemImage: item.icon) }
                    .badge(badge(for: item))
                    .tag(item)
            }
        }
    }

    /// Unread messages on the Messages tab or sidebar row; nothing elsewhere.
    private func badge(for item: LearnerSection) -> Int {
        item == .messages ? app.unreadMessages : 0
    }

    private var tourKey: String { AppTour.seenKey(member: me.member.uid) }

    private func markTourSeen() {
        UserDefaults.standard.set(true, forKey: tourKey)
    }

    @ViewBuilder
    private func content(_ item: LearnerSection) -> some View {
        switch item {
        case .home: HomeView(me: me, go: { section = $0 })
        case .training: TrainingListView()
        case .join: JoinClassView(me: me, pendingLink: $pendingJoin)
        case .messages: MessagesView(focus: $messageFocus)
        case .progress: MyProgressView()
        case .arcade: ArcadeView()
        case .account: AccountView(me: me)
        case .help: SupportView(me: me, takeTour: { touring = true })
        }
    }
}

/// Top of the iPad sidebar: the organization's logo (or Forge's) and who is signed in.
private struct SidebarHeader: View {
    @Environment(\.forgeTheme) private var theme
    let me: Me

    var body: some View {
        VStack(alignment: .leading, spacing: BrandMetric.space2) {
            BrandLockup(height: 28)
            HStack(spacing: BrandMetric.space2) {
                AvatarImage(me: me, size: 36)
                VStack(alignment: .leading, spacing: 0) {
                    Text(me.member.displayName ?? me.member.username ?? "")
                        .font(BrandFont.bodyMedium)
                        .foregroundStyle(theme.ink)
                    if let tenant = me.tenant?.name {
                        Text(tenant).font(BrandFont.small).foregroundStyle(theme.muted)
                    }
                }
            }
        }
        .textCase(nil)
        .padding(.bottom, BrandMetric.space3)
    }
}
