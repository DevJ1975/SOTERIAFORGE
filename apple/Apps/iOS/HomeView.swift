import SwiftUI
import ForgeAPI
import ForgeBrand
import ForgeLearn

/// Home: a greeting, the course to pick up where you left off, your streak and level,
/// and what's due. Mirrors the web Home (apps/learner/src/app/pages/dashboard.component.ts)
/// and, like it, shows only real data: an empty state beats a made-up schedule.
///
/// Layout: Continue beside the score card when the page is wide enough for both (most
/// iPads, a Mac-sized window), one under the other otherwise. It goes by the page's
/// own width, not the size class: an unfolded iPhone Duo and half of a 13-inch iPad in
/// Split View both report "regular" with only about 600 points to share, and the
/// Continue card was squeezed to a sliver next to the fixed-width score card.
struct HomeView: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme
    @Environment(\.horizontalSizeClass) private var sizeClass
    let me: Me
    /// Switch the shell to another section ("See all training").
    let go: (LearnerSection) -> Void

    @State private var enrollments: [MyEnrollment] = []
    @State private var score: ScoreCard?
    @State private var loaded = false
    @State private var offline = false
    /// The server answered with an error (not "no connection"): say so, not "no training".
    @State private var loadFailed = false
    /// Width of the page's content column, measured, for the one- or two-column choice.
    @State private var contentWidth: CGFloat = 0

    /// Continue needs ~340 pt to read well, the score card 320, plus the gap.
    private static let sideBySideWidth: CGFloat = 690

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: BrandMetric.space6) {
                    greeting
                    if offline {
                        Label("You're offline. Showing what's saved on this device.", systemImage: "wifi.slash")
                            .font(BrandFont.small)
                            .foregroundStyle(theme.ink2)
                    }
                    updateBanner
                    messagesCard
                    if contentWidth >= Self.sideBySideWidth {
                        HStack(alignment: .top, spacing: BrandMetric.space6) {
                            continueCard.frame(maxWidth: .infinity)
                            scoreCard.frame(width: 320)
                        }
                    } else {
                        continueCard
                        scoreCard
                    }
                    dueSoon
                }
                .onGeometryChange(for: CGFloat.self) { proxy in
                    proxy.size.width
                } action: { width in
                    contentWidth = width
                }
                .padding(BrandMetric.space6)
                .frame(maxWidth: 1100, alignment: .leading)
                .frame(maxWidth: .infinity)
            }
            .background(theme.cream.ignoresSafeArea())
            .navigationTitle("Home")
            .toolbar(sizeClass == .regular ? .hidden : .automatic, for: .navigationBar)
            .navigationDestination(for: String.self) { courseId in
                CourseDetailView(courseId: courseId)
            }
            .refreshable { await load() }
        }
        .task { await load() }
    }

    // MARK: Pieces

    /// A newer version is in the App Store. Not a nag: one card on Home, gone once updated.
    @ViewBuilder
    private var updateBanner: some View {
        if case .available(let version) = app.update {
            VStack(alignment: .leading, spacing: BrandMetric.space2) {
                Label("Version \(version) of Forge is ready", systemImage: "arrow.down.app")
                    .font(BrandFont.bodyMedium)
                    .foregroundStyle(theme.ink)
                if let note = app.updateInfo?.note {
                    Text(note).font(BrandFont.small).foregroundStyle(theme.ink2)
                }
                UpdateLink()
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .forgeCard()
        }
    }

    /// The newest unread announcement, so nobody has to go looking for it.
    @ViewBuilder
    private var messagesCard: some View {
        if app.unreadMessages > 0, let newest = app.messages.first {
            Button { go(.messages) } label: {
                VStack(alignment: .leading, spacing: BrandMetric.space2) {
                    Text(app.unreadMessages == 1 ? "NEW MESSAGE" : "\(app.unreadMessages) NEW MESSAGES")
                        .font(BrandFont.caption)
                        .tracking(1)
                        .foregroundStyle(theme.ember)
                    Text(newest.title).font(BrandFont.sectionTitle).foregroundStyle(theme.ink)
                    Text(newest.body)
                        .font(BrandFont.body)
                        .foregroundStyle(theme.ink2)
                        .lineLimit(2)
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .forgeCard()
            }
            .buttonStyle(.plain)
        }
    }

    private var greeting: some View {
        VStack(alignment: .leading, spacing: BrandMetric.space1) {
            Text(greetingLine).font(BrandFont.pageTitle).foregroundStyle(theme.ink)
            Text(Date.now.formatted(.dateTime.weekday(.wide).month(.wide).day()))
                .font(BrandFont.body)
                .foregroundStyle(theme.ink2)
        }
        .accessibilityElement(children: .combine)
        .accessibilityIdentifier("home.greeting")
    }

    /// "Good morning, Pat". The time of day comes from the device clock, like the web.
    private var greetingLine: String {
        let hour = Calendar.current.component(.hour, from: .now)
        let part = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening"
        guard let name = me.member.displayName?.split(separator: " ").first else { return part }
        return "\(part), \(name)"
    }

    @ViewBuilder
    private var continueCard: some View {
        if let pick = MyEnrollment.toContinue(enrollments), let next = pick.nextLesson {
            NavigationLink(value: pick.courseId) {
                VStack(alignment: .leading, spacing: BrandMetric.space3) {
                    Text("PICK UP WHERE YOU LEFT OFF")
                        .font(BrandFont.caption)
                        .tracking(1)
                        .foregroundStyle(theme.ember)
                    Text(pick.course.title).font(BrandFont.sectionTitle).foregroundStyle(theme.ink)
                    if let module = next.moduleTitle {
                        Text(module).font(BrandFont.small).foregroundStyle(theme.muted)
                    }
                    HStack {
                        ProgressBar(value: Double(pick.progressPct) / 100)
                        Text("\(pick.progressPct)%").font(BrandFont.caption).monospacedDigit().foregroundStyle(theme.muted)
                    }
                    Label("Resume \(next.title)", systemImage: "play.fill")
                        .font(BrandFont.bodyMedium)
                        .foregroundStyle(.white)
                        .padding(.horizontal, BrandMetric.space4)
                        .frame(minHeight: BrandMetric.controlHeight)
                        .background(theme.emberGradient, in: Capsule())
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .forgeCard()
            }
            .buttonStyle(.plain)
        } else {
            VStack(alignment: .leading, spacing: BrandMetric.space3) {
                Text(loaded ? emptyMessage : "Loading your training…")
                    .font(BrandFont.body)
                    .foregroundStyle(theme.ink2)
                if loaded {
                    Button("See my training") { go(.training) }
                        .buttonStyle(.forgeSecondary)
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .forgeCard()
        }
    }

    private var emptyMessage: String {
        if loadFailed && enrollments.isEmpty {
            return "Your training couldn't be loaded just now. Pull down to try again."
        }
        if offline && enrollments.isEmpty {
            return "No training is saved on this device yet. It will show up when you're back online."
        }
        return enrollments.isEmpty
            ? "No training assigned yet. When your company assigns a course, it shows up here."
            : "You're all caught up. Nice work."
    }

    /// Streak, the last 14 days, level and today's XP.
    @ViewBuilder
    private var scoreCard: some View {
        VStack(alignment: .leading, spacing: BrandMetric.space3) {
            HStack(alignment: .firstTextBaseline) {
                Image(systemName: "flame.fill").foregroundStyle(theme.flame)
                Text("\(score?.streakDays ?? 0)")
                    .font(BrandFont.score(34))
                    .foregroundStyle(theme.ink)
                Text("day streak")
                    .font(BrandFont.body)
                    .foregroundStyle(theme.ink2)
            }
            .accessibilityElement(children: .combine)
            StreakStrip(days: score?.strip ?? Array(repeating: false, count: 14))
            Divider()
            HStack {
                Text("Level \(score?.level ?? 1)").font(BrandFont.bodyMedium).foregroundStyle(theme.ink)
                Spacer()
                Text("\(score?.todayXp ?? 0) XP today").font(BrandFont.caption).foregroundStyle(theme.muted)
            }
            ProgressBar(value: score?.levelFraction ?? 0)
            if let score {
                Text("\(score.xpIntoLevel) of \(score.xpToNext) XP to level \(score.level + 1)")
                    .font(BrandFont.caption)
                    .foregroundStyle(theme.muted)
            }
            if let crew = score?.crew {
                Label(crew.rank.map { "\(crew.name) · #\($0) this week" } ?? crew.name, systemImage: "person.3.fill")
                    .font(BrandFont.small)
                    .foregroundStyle(theme.ink2)
            }
            Button("See my progress and badges") { go(.progress) }
                .font(BrandFont.small)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .forgeCard()
    }

    /// Assigned courses with a due date, soonest first. Overdue ones are marked.
    @ViewBuilder
    private var dueSoon: some View {
        let due = enrollments
            .filter { $0.completedAt == nil && $0.dueDate != nil }
            .sorted { ($0.dueDate ?? .distantFuture) < ($1.dueDate ?? .distantFuture) }
        if !due.isEmpty {
            VStack(alignment: .leading, spacing: BrandMetric.space3) {
                HStack {
                    Text("Due").font(BrandFont.sectionTitle).foregroundStyle(theme.ink).accessibilityAddTraits(.isHeader)
                    Spacer()
                    Button("See all") { go(.training) }.font(BrandFont.small)
                }
                ForEach(due.prefix(5)) { item in
                    NavigationLink(value: item.courseId) {
                        DueRow(item: item)
                    }
                    .buttonStyle(.plain)
                }
            }
        }
    }

    // MARK: Data

    private func load() async {
        await app.syncOutbox()
        // Enrollments and the score card are independent: fetch them side by side.
        async let list = app.learn.enrollments()
        async let card = app.learn.scoreCard()
        do {
            enrollments = try await list
            try? await app.library.save(enrollments: enrollments)
            offline = false
            loadFailed = false
        } catch let error where isOffline(error) {
            // Say "offline" even when nothing is saved yet. Before, an empty device
            // showed "No training assigned yet", which reads as if the company had
            // taken the learner's courses away.
            enrollments = await app.library.enrollments() ?? []
            offline = true
            loadFailed = false
        } catch {
            // The server answered with an error. Keep whatever was on screen.
            loadFailed = true
        }
        // The score card is extra: without it Home still works.
        score = try? await card
        loaded = true
    }
}

/// Fourteen dots, oldest first, today last: filled on days with any XP.
struct StreakStrip: View {
    @Environment(\.forgeTheme) private var theme
    let days: [Bool]

    var body: some View {
        HStack(spacing: 4) {
            ForEach(Array(days.enumerated()), id: \.offset) { index, active in
                Circle()
                    .fill(active ? theme.flame : theme.line)
                    .overlay {
                        if index == days.count - 1 {
                            Circle().stroke(theme.ink2, lineWidth: 1)
                        }
                    }
                    .frame(width: 14, height: 14)
            }
        }
        .accessibilityElement()
        .accessibilityLabel("Last 14 days")
        .accessibilityValue("\(days.filter { $0 }.count) active days")
    }
}

private struct DueRow: View {
    @Environment(\.forgeTheme) private var theme
    let item: MyEnrollment

    var body: some View {
        let overdue = (item.dueDate ?? .distantFuture) < .now
        HStack(spacing: BrandMetric.space3) {
            Image(systemName: overdue ? "exclamationmark.circle.fill" : "calendar")
                .foregroundStyle(overdue ? theme.danger : theme.ember)
            VStack(alignment: .leading, spacing: 2) {
                Text(item.course.title).font(BrandFont.bodyMedium).foregroundStyle(theme.ink)
                if let date = item.dueDate {
                    Text(overdue ? "Overdue since \(date.formatted(date: .abbreviated, time: .omitted))" : "Due \(date.formatted(date: .abbreviated, time: .omitted))")
                        .font(BrandFont.caption)
                        .foregroundStyle(overdue ? theme.danger : theme.muted)
                }
            }
            Spacer()
            Text("\(item.progressPct)%").font(BrandFont.caption).monospacedDigit().foregroundStyle(theme.muted)
            Image(systemName: "chevron.right").font(.caption).foregroundStyle(theme.muted)
        }
        .padding(BrandMetric.space3)
        .background(theme.surface, in: RoundedRectangle(cornerRadius: BrandMetric.radiusMd))
    }
}
