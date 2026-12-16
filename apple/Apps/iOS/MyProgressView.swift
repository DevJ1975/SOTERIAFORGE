import SwiftUI
import QuickLook
import ForgeAPI
import ForgeBrand
import ForgeLearn

/// My progress: level and XP, the streak, the crew leaderboard, certificates for
/// finished courses, and earned badges with their signed credentials. The iPad version
/// of apps/learner/src/app/pages/progress.component.ts.
///
/// Crews only on the leaderboard: individual learners are never ranked here
/// (SFG-SPC-FRG-011). A learner's own score is private to them and their instructor.
struct MyProgressView: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme
    @Environment(\.horizontalSizeClass) private var sizeClass

    @State private var card: ScoreCard?
    @State private var period: CrewBoardPeriod = .weekly
    @State private var board: CrewBoard?
    @State private var boardError: String?
    @State private var finished: [MyEnrollment] = []
    @State private var badges: [Badge]?
    @State private var error: String?
    /// A certificate PDF or credential file, shown in Quick Look (which can share it).
    @State private var preview: URL?
    @State private var share: ShareItem?
    @State private var busy: String?
    @State private var notice: String?

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: BrandMetric.space4) {
                    if let error {
                        Text(error).font(BrandFont.body).foregroundStyle(theme.danger).forgeCard()
                    }
                    if let card {
                        // Side by side on an iPad, stacked on a phone.
                        if sizeClass == .regular {
                            HStack(alignment: .top, spacing: BrandMetric.space4) { levelCard(card); streakCard(card) }
                        } else {
                            levelCard(card)
                            streakCard(card)
                        }
                    } else if error == nil {
                        ProgressView().frame(maxWidth: .infinity, minHeight: 120)
                    }
                    crewBoard
                    certificates
                    badgeList
                    if let notice {
                        Text(notice).font(BrandFont.small).foregroundStyle(theme.ink2)
                    }
                }
                .padding(BrandMetric.space4)
                .frame(maxWidth: 1000)
                .frame(maxWidth: .infinity)
            }
            .background(theme.cream.ignoresSafeArea())
            .navigationTitle("My progress")
            .refreshable { await load() }
            .quickLookPreview($preview)
            .sheet(item: $share) { item in ActivitySheet(items: item.items) }
        }
        .task { await load() }
    }

    // MARK: - Level and streak

    private func levelCard(_ card: ScoreCard) -> some View {
        VStack(alignment: .leading, spacing: BrandMetric.space2) {
            HStack(alignment: .firstTextBaseline) {
                Text("Level \(card.level)").font(BrandFont.sectionTitle).foregroundStyle(theme.ink).accessibilityAddTraits(.isHeader)
                Spacer()
                Text("\(card.xpIntoLevel) / \(card.xpToNext) XP").font(BrandFont.small).foregroundStyle(theme.ink2).monospacedDigit()
            }
            ProgressBar(value: card.levelFraction)
                .accessibilityLabel("XP toward the next level")
            Text("\(card.totalXp.formatted()) XP in total · \(card.todayXp.formatted()) XP today")
                .font(BrandFont.small)
                .foregroundStyle(theme.muted)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .forgeCard()
    }

    private func streakCard(_ card: ScoreCard) -> some View {
        VStack(alignment: .leading, spacing: BrandMetric.space2) {
            Text("Pulse streak").font(BrandFont.sectionTitle).foregroundStyle(theme.ink).accessibilityAddTraits(.isHeader)
            HStack(alignment: .firstTextBaseline, spacing: BrandMetric.space2) {
                Image(systemName: "flame.fill").foregroundStyle(theme.flame)
                Text("\(card.streakDays)").font(BrandFont.pageTitle).foregroundStyle(theme.ink).monospacedDigit()
                Text(card.streakDays == 1 ? "day" : "days").font(BrandFont.small).foregroundStyle(theme.ink2)
            }
            .accessibilityElement(children: .combine)
            StreakStrip(days: card.strip)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .forgeCard()
    }

    // MARK: - Crew leaderboard

    private var crewBoard: some View {
        VStack(alignment: .leading, spacing: BrandMetric.space3) {
            Text("Crew leaderboard").font(BrandFont.sectionTitle).foregroundStyle(theme.ink).accessibilityAddTraits(.isHeader)
            Picker("Period", selection: $period) {
                ForEach(CrewBoardPeriod.allCases) { Text($0.label).tag($0) }
            }
            .pickerStyle(.segmented)
            Text("Crews only. Your individual score is private to you and your instructor.")
                .font(BrandFont.small)
                .foregroundStyle(theme.ink2)
            if let boardError {
                Text(boardError).font(BrandFont.small).foregroundStyle(theme.danger)
            } else if let board {
                if board.crews.isEmpty {
                    Text("You're not on a crew yet. Your instructor assigns crews, and standings appear here once you're on one.")
                        .font(BrandFont.body)
                        .foregroundStyle(theme.ink2)
                } else {
                    ForEach(board.crews) { row in
                        HStack(spacing: BrandMetric.space3) {
                            Text("\(row.rank)").font(BrandFont.sectionTitle).foregroundStyle(theme.ember).frame(width: 32)
                                .accessibilityLabel("Rank \(row.rank)")
                            VStack(alignment: .leading, spacing: 2) {
                                HStack {
                                    Text(row.name).font(BrandFont.bodyMedium).foregroundStyle(theme.ink)
                                    if row.mine { Tag(text: "Your crew", color: theme.ember) }
                                }
                                Text("\(row.memberCount) members").font(BrandFont.caption).foregroundStyle(theme.muted)
                            }
                            Spacer()
                            Text("\(Int(row.score.rounded()).formatted()) XP").font(BrandFont.bodyMedium).foregroundStyle(theme.ink).monospacedDigit()
                        }
                        .padding(BrandMetric.space2)
                        .background(row.mine ? theme.emberSoft : Color.clear, in: RoundedRectangle(cornerRadius: BrandMetric.radiusSm))
                    }
                    Text(board.scoring).font(BrandFont.caption).foregroundStyle(theme.muted)
                }
            } else {
                ProgressView()
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .forgeCard()
        .task(id: period) { await loadBoard() }
    }

    // MARK: - Certificates

    @ViewBuilder private var certificates: some View {
        if !finished.isEmpty {
            VStack(alignment: .leading, spacing: BrandMetric.space3) {
                Text("Certificates").font(BrandFont.sectionTitle).foregroundStyle(theme.ink).accessibilityAddTraits(.isHeader)
                Text("Every course you finish comes with a Certificate of Completion. Open it to save, print or send it.")
                    .font(BrandFont.small)
                    .foregroundStyle(theme.ink2)
                ForEach(finished) { item in
                    HStack {
                        Image(systemName: "doc.richtext").foregroundStyle(theme.ember)
                        VStack(alignment: .leading, spacing: 2) {
                            Text(item.course.title).font(BrandFont.bodyMedium).foregroundStyle(theme.ink)
                            if let done = item.completedAt.flatMap(Self.date) {
                                Text("Completed \(done.formatted(date: .long, time: .omitted))").font(BrandFont.caption).foregroundStyle(theme.muted)
                            }
                        }
                        Spacer()
                        Button(busy == item.id ? "Opening…" : "Certificate") { Task { await openCertificate(item) } }
                            .buttonStyle(.forgeSecondary)
                            .disabled(busy != nil)
                            .accessibilityLabel("Certificate for \(item.course.title)")
                    }
                }
            }
            .frame(maxWidth: .infinity, alignment: .leading)
            .forgeCard()
        }
    }

    private func openCertificate(_ item: MyEnrollment) async {
        busy = item.id
        defer { busy = nil }
        notice = nil
        do {
            let pdf = try await app.learn.certificate(item.id)
            preview = try Self.temporaryFile(named: "Certificate - \(item.course.title).pdf", data: pdf)
        } catch {
            notice = isOffline(error) ? "Certificates need a connection." : "The certificate for \(item.course.title) couldn't be opened. Try again."
        }
    }

    // MARK: - Badges

    private var badgeList: some View {
        VStack(alignment: .leading, spacing: BrandMetric.space3) {
            Text("Earned badges and credentials").font(BrandFont.sectionTitle).foregroundStyle(theme.ink).accessibilityAddTraits(.isHeader)
            Text("Each one is a signed credential you can keep. Share its verification link with an employer, or save the file to add it to a badge wallet.")
                .font(BrandFont.small)
                .foregroundStyle(theme.ink2)
            if let badges {
                let earned = badges.filter(\.isEarned)
                if earned.isEmpty {
                    Text("You haven't earned a badge yet. Complete lessons to earn your first one.")
                        .font(BrandFont.body)
                        .foregroundStyle(theme.ink2)
                }
                LazyVGrid(columns: [GridItem(.adaptive(minimum: 260), spacing: BrandMetric.space3, alignment: .top)], spacing: BrandMetric.space3) {
                    ForEach(earned) { badge in badgeCard(badge) }
                }
                let next = badges.filter { !$0.isEarned && $0.progress != nil }
                if !next.isEmpty {
                    Text("Almost there").font(BrandFont.bodyMedium).foregroundStyle(theme.ink).padding(.top, BrandMetric.space2)
                    ForEach(next.prefix(4)) { badge in
                        VStack(alignment: .leading, spacing: 4) {
                            Text(badge.name).font(BrandFont.small).foregroundStyle(theme.ink)
                            if let progress = badge.progress, progress.target > 0 {
                                ProgressBar(value: Double(progress.current) / Double(progress.target))
                                Text("\(progress.current) of \(progress.target)").font(BrandFont.caption).foregroundStyle(theme.muted)
                            }
                        }
                    }
                }
            } else {
                ProgressView()
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .forgeCard()
    }

    private func badgeCard(_ badge: Badge) -> some View {
        VStack(alignment: .leading, spacing: BrandMetric.space2) {
            HStack(spacing: BrandMetric.space2) {
                Image(systemName: badge.isCredential ? "checkmark.seal.fill" : "rosette")
                    .font(.title2)
                    .foregroundStyle(theme.emberGradient)
                    .accessibilityHidden(true)
                VStack(alignment: .leading, spacing: 2) {
                    Text(badge.name).font(BrandFont.bodyMedium).foregroundStyle(theme.ink)
                    if let earned = badge.earnedAt.flatMap(Self.date) {
                        Text("Earned \(earned.formatted(date: .abbreviated, time: .omitted))").font(BrandFont.caption).foregroundStyle(theme.muted)
                    }
                }
                if badge.isCredential { Tag(text: "Credential", color: theme.ember) }
            }
            if !badge.description.isEmpty {
                Text(badge.description).font(BrandFont.small).foregroundStyle(theme.ink2)
            }
            HStack {
                Button("Share link") { Task { await shareCredential(badge, file: false) } }
                Button("Save file") { Task { await shareCredential(badge, file: true) } }
            }
            .buttonStyle(.forgeSecondary)
            .disabled(busy != nil)
        }
        .padding(BrandMetric.space3)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(theme.surface, in: RoundedRectangle(cornerRadius: BrandMetric.radiusMd))
        .overlay(RoundedRectangle(cornerRadius: BrandMetric.radiusMd).stroke(theme.line))
    }

    private func shareCredential(_ badge: Badge, file: Bool) async {
        busy = badge.id
        defer { busy = nil }
        notice = nil
        do {
            let signed = try await app.learn.credential(badge.id)
            if file {
                // The signed credential file (a JWS) is what badge wallets import.
                let url = try Self.temporaryFile(named: "\(badge.key)-credential.jwt", data: Data(signed.jwt.utf8))
                share = ShareItem(items: [url])
            } else if let link = URL(string: signed.verifyUrl) {
                share = ShareItem(items: [link])
            }
        } catch let failure as APIError where failure.status == 503 {
            notice = "Signed credentials aren't set up yet. Your badge is still recorded."
        } catch {
            notice = "The credential for \(badge.name) couldn't be loaded. Try again."
        }
    }

    // MARK: - Loading

    private func load() async {
        async let score = app.learn.scoreCard()
        async let list = app.learn.badges()
        async let mine = app.learn.enrollments()
        do {
            card = try await score
            error = nil
        } catch {
            self.error = "Your progress couldn't be loaded. Check your connection and try again."
        }
        badges = (try? await list) ?? badges ?? []
        if let mine = try? await mine {
            finished = mine.filter { $0.completedAt != nil }.sorted { ($0.completedAt ?? "") > ($1.completedAt ?? "") }
        }
    }

    private func loadBoard() async {
        let wanted = period
        board = nil
        boardError = nil
        do {
            let fresh = try await app.learn.crewBoard(wanted)
            if wanted == period { board = fresh }  // ignore a slow reply for an old tab
        } catch {
            if wanted == period { boardError = "The leaderboard couldn't be loaded." }
        }
    }

    static func date(_ iso: String) -> Date? {
        ISO8601DateFormatter.forge.date(from: iso) ?? ISO8601DateFormatter.forgeFractional.date(from: iso)
    }

    /// Write `data` to a fresh temporary file (the share sheet and Quick Look need one).
    static func temporaryFile(named name: String, data: Data) throws -> URL {
        let folder = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString, isDirectory: true)
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        // A course title can contain "/", which isn't allowed in a file name.
        let safe = name.replacingOccurrences(of: "/", with: "-").replacingOccurrences(of: ":", with: "-")
        let url = folder.appendingPathComponent(safe)
        try data.write(to: url, options: [.atomic, .completeFileProtection])
        return url
    }
}

/// Something to hand to the share sheet.
struct ShareItem: Identifiable {
    let id = UUID()
    let items: [Any]
}

/// The system share sheet (Copy, Mail, Messages, Save to Files, AirDrop...).
struct ActivitySheet: UIViewControllerRepresentable {
    let items: [Any]

    func makeUIViewController(context: Context) -> UIActivityViewController {
        UIActivityViewController(activityItems: items, applicationActivities: nil)
    }

    func updateUIViewController(_ controller: UIActivityViewController, context: Context) {}
}
