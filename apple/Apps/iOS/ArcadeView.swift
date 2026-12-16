import SwiftUI
import ForgeAPI
import ForgeBrand
import ForgeLearn

/// Forge Arcade: today's daily challenge, the cabinets (ranked training games) with
/// this season's best run, the season standings, and the learner's choice to appear on
/// the public boards. The iPad version of apps/learner/src/app/pages/arcade.
///
/// A game is a lesson, so "Play" opens the same player a course uses. Nothing here
/// rewards rushing: scores come from the server's replay of the run (mistakes and clean
/// runs), never from a clock.
struct ArcadeView: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme

    @State private var games: ArcadeGames?
    @State private var daily: ArcadeDaily?
    @State private var standings: ArcadeStandings?
    @State private var profile: ArcadeProfile?
    @State private var category = "all"
    @State private var error: String?
    /// The game being played (a Unity / cmi5 lesson, or any other lesson type).
    @State private var playing: Play?
    @State private var opening = false
    @State private var adult = false
    @State private var handleError: String?
    @State private var confirmLeave = false

    struct Play: Identifiable {
        let lesson: CourseOutline.LessonSummary
        let kind: PackageKind?
        let challenge: String?
        var id: String { lesson.id + (challenge ?? "") }
    }

    private static let categories: [(id: String, label: String)] = [
        ("all", "All"), ("construction", "Construction"), ("general-industry", "General industry"),
        ("equipment", "Equipment"), ("cross-industry", "Cross-industry"),
    ]

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: BrandMetric.space4) {
                    Text("Ranked runs on real procedures. Clean runs score a bonus. No clock: nothing here rewards rushing.")
                        .font(BrandFont.body)
                        .foregroundStyle(theme.ink2)
                    if let error {
                        Text(error).font(BrandFont.body).foregroundStyle(theme.danger).forgeCard()
                    }
                    dailyCard
                    cabinets
                    standingsCard
                    boardsChoice
                }
                .padding(BrandMetric.space4)
                .frame(maxWidth: 1000)
                .frame(maxWidth: .infinity)
            }
            .background(theme.cream.ignoresSafeArea())
            .navigationTitle("Arcade")
            .navigationDestination(for: String.self) { courseId in CourseDetailView(courseId: courseId) }
            .refreshable { await load() }
        }
        .fullScreenCover(item: $playing, onDismiss: { Task { await load() } }) { play in
            if let kind = play.kind {
                PackagePlayerView(lesson: play.lesson, kind: kind, challenge: play.challenge)
            } else {
                LessonScreen(lesson: play.lesson, next: nil) { _ in }
            }
        }
        .task { await load() }
    }

    // MARK: - Daily challenge

    @ViewBuilder private var dailyCard: some View {
        if let daily, let game = daily.game {
            VStack(alignment: .leading, spacing: BrandMetric.space2) {
                Text("DAILY CHALLENGE · \(daily.day)").font(BrandFont.caption).foregroundStyle(.white.opacity(0.8))
                Text(game.title).font(BrandFont.pageTitle).foregroundStyle(.white)
                Text("Same run for everyone today. One ranked attempt; after that it's practice.")
                    .font(BrandFont.small)
                    .foregroundStyle(.white.opacity(0.85))
                if let lessonId = daily.lessonId {
                    Button {
                        Task { await play(lessonId: lessonId, title: game.title, challenge: "daily") }
                    } label: {
                        Label(daily.rankedAttemptUsed == true ? "Practice" : "Press start", systemImage: "play.fill")
                    }
                    .buttonStyle(.forgePrimary)
                    .disabled(opening)
                } else {
                    Text("Not in your courses yet.").font(BrandFont.small).foregroundStyle(.white.opacity(0.85))
                }
            }
            .padding(BrandMetric.space5)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(theme.charcoal, in: RoundedRectangle(cornerRadius: BrandMetric.radiusLg))
        }
    }

    // MARK: - Cabinets

    private var cabinets: some View {
        VStack(alignment: .leading, spacing: BrandMetric.space3) {
            Text("Cabinets").font(BrandFont.sectionTitle).foregroundStyle(theme.ink).accessibilityAddTraits(.isHeader)
            ScrollView(.horizontal, showsIndicators: false) {
                HStack {
                    ForEach(Self.categories, id: \.id) { item in
                        Button(item.label) { category = item.id }
                            .buttonStyle(.bordered)
                            .tint(category == item.id ? theme.ember : theme.muted)
                            .accessibilityAddTraits(category == item.id ? .isSelected : [])
                    }
                }
            }
            if let games {
                let shown = games.games.filter { category == "all" || $0.category == category }
                if shown.isEmpty {
                    Text("No simulators here yet.").font(BrandFont.body).foregroundStyle(theme.ink2)
                }
                LazyVGrid(columns: [GridItem(.adaptive(minimum: 260), spacing: BrandMetric.space3, alignment: .top)], spacing: BrandMetric.space3) {
                    ForEach(shown) { game in cabinet(game) }
                }
            } else if error == nil {
                ProgressView()
            }
        }
    }

    private func cabinet(_ game: ArcadeGames.Game) -> some View {
        VStack(alignment: .leading, spacing: BrandMetric.space2) {
            Text(label(game.category).uppercased()).font(BrandFont.caption).foregroundStyle(theme.muted)
            Text(game.title).font(BrandFont.sectionTitle).foregroundStyle(theme.ink)
            HStack(spacing: BrandMetric.space2) {
                if let best = game.best {
                    Text(String(format: "%06ld", Int(best.score.rounded()))).font(.system(.title3, design: .monospaced).weight(.bold)).foregroundStyle(theme.ember)
                        .accessibilityLabel("Best score \(Int(best.score.rounded()))")
                    if best.clean { Tag(text: "Clean run", color: theme.success) }
                } else {
                    Text("------").font(.system(.title3, design: .monospaced)).foregroundStyle(theme.muted).accessibilityHidden(true)
                    Text("Not played this season").font(BrandFont.caption).foregroundStyle(theme.muted)
                }
            }
            if game.daily { Tag(text: "Today's challenge", color: theme.ember) }
            if let lessonId = game.lessonId, game.enrolled {
                Button {
                    Task { await play(lessonId: lessonId, title: game.title, challenge: nil) }
                } label: {
                    Label("Play", systemImage: "play.fill")
                }
                .buttonStyle(.forgePrimary)
                .disabled(opening)
            } else if let courseId = game.courseId {
                NavigationLink("Open the course", value: courseId)
                    .font(BrandFont.bodyMedium)
            }
        }
        .padding(BrandMetric.space3)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(theme.surface, in: RoundedRectangle(cornerRadius: BrandMetric.radiusMd))
        .overlay(RoundedRectangle(cornerRadius: BrandMetric.radiusMd).stroke(game.daily ? theme.ember : theme.line, lineWidth: game.daily ? 2 : 1))
    }

    private func label(_ category: String) -> String {
        Self.categories.first { $0.id == category }?.label ?? category
    }

    // MARK: - Standings

    @ViewBuilder private var standingsCard: some View {
        if let standings {
            VStack(alignment: .leading, spacing: BrandMetric.space2) {
                Text("Season standings").font(BrandFont.sectionTitle).foregroundStyle(theme.ink).accessibilityAddTraits(.isHeader)
                if standings.top.isEmpty {
                    Text("Nobody is on the boards yet this season.").font(BrandFont.body).foregroundStyle(theme.ink2)
                }
                ForEach(standings.top) { row in
                    HStack {
                        Text("\(row.rank)").font(BrandFont.bodyMedium).foregroundStyle(theme.ember).frame(width: 28)
                        VStack(alignment: .leading, spacing: 0) {
                            Text(row.handle).font(BrandFont.bodyMedium).foregroundStyle(theme.ink)
                            Text(row.crew).font(BrandFont.caption).foregroundStyle(theme.muted)
                        }
                        Spacer()
                        Text("\(Int(row.points.rounded()).formatted()) pts").font(BrandFont.small).foregroundStyle(theme.ink).monospacedDigit()
                    }
                    .accessibilityElement(children: .combine)
                }
                if let place = standings.me?.summary {
                    Text("You: \(place)").font(BrandFont.small).foregroundStyle(theme.ink2)
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .forgeCard()
        }
    }

    // MARK: - On the public boards, or not

    @ViewBuilder private var boardsChoice: some View {
        if let profile {
            VStack(alignment: .leading, spacing: BrandMetric.space3) {
                Text("Your name on the boards").font(BrandFont.sectionTitle).foregroundStyle(theme.ink).accessibilityAddTraits(.isHeader)
                if !profile.tenantAllowsBoards {
                    Text("Your organization hasn't turned on public boards. Your scores still count for your \(profile.tenantInLeague == true ? "crew's league standing" : "own record"), and you see your own rank here.")
                        .font(BrandFont.body)
                        .foregroundStyle(theme.ink2)
                } else if let handle = profile.handle {
                    Text("On the boards as **\(handle)**.").font(BrandFont.body).foregroundStyle(theme.ink)
                    Button("Leave the boards", role: .destructive) { confirmLeave = true }
                        .confirmationDialog("Leave the public boards?", isPresented: $confirmLeave, titleVisibility: .visible) {
                            Button("Leave the boards") { Task { await leave(erase: false) } }
                            Button("Leave and delete my arcade results", role: .destructive) { Task { await leave(erase: true) } }
                        }
                } else if profile.name.isEmpty {
                    Text("Your profile has no first and last name yet. Ask your admin to add it, then you can join the boards.")
                        .font(BrandFont.body)
                        .foregroundStyle(theme.ink2)
                } else {
                    Text("Optional. The boards are shared with players at other companies. You'd appear as **\(profile.name)** (first initial and last name), next to your organization's label.")
                        .font(BrandFont.body)
                        .foregroundStyle(theme.ink2)
                    Toggle("I am 18 or over", isOn: $adult).tint(theme.ember)
                    Button("Show me as \(profile.name)") { Task { await join() } }
                        .buttonStyle(.forgePrimary)
                        .disabled(!adult)
                }
                if let handleError {
                    Text(handleError).font(BrandFont.small).foregroundStyle(theme.danger)
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .forgeCard()
        }
    }

    // MARK: - Actions

    /// Open a game's lesson in the right player: Unity / cmi5 / SCORM full screen,
    /// anything else (a lightning-round quiz) on the lesson screen.
    private func play(lessonId: String, title: String, challenge: String?) async {
        opening = true
        defer { opening = false }
        do {
            let detail = try await app.learn.lesson(lessonId)
            let lesson = CourseOutline.LessonSummary(id: lessonId, title: title, contentType: detail.contentType)
            playing = Play(lesson: lesson, kind: PackageKind(contentType: detail.contentType), challenge: challenge)
        } catch {
            self.error = isOffline(error) ? "The arcade needs a connection." : "That game couldn't be opened. Try again."
        }
    }

    private func join() async {
        handleError = nil
        do {
            profile = try await app.learn.joinArcade(confirmAdult: adult)
            standings = try? await app.learn.arcadeStandings()
        } catch {
            handleError = (error as? APIError)?.message ?? "Couldn't add you to the boards. Try again."
        }
    }

    private func leave(erase: Bool) async {
        handleError = nil
        do {
            try await app.learn.leaveArcade(erase: erase)
            profile = try await app.learn.arcadeProfile()
            standings = try? await app.learn.arcadeStandings()
            if erase { games = try? await app.learn.arcadeGames() }
        } catch {
            handleError = "Couldn't take you off the boards. Try again."
        }
    }

    private func load() async {
        async let gameList = app.learn.arcadeGames()
        async let today = try? app.learn.arcadeDaily()
        async let board = try? app.learn.arcadeStandings()
        async let me = try? app.learn.arcadeProfile()
        do {
            games = try await gameList
            error = nil
        } catch {
            self.error = isOffline(error) ? "The arcade needs a connection." : "The arcade couldn't be loaded. Pull to try again."
        }
        daily = await today
        standings = await board
        profile = await me
    }
}
