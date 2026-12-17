import SwiftUI
import AVKit
import WebKit
import ForgeAPI
import ForgeBrand
import ForgeLearn

/// One lesson, whatever its type: the iPad version of the web lesson page
/// (apps/learner/src/app/pages/lesson/lesson.component.ts).
///
/// The page is the same on every lesson: what the lesson is about, the lesson itself
/// (slides, a video, a card game...), its key points and transcript, then its quiz or a
/// "Mark as complete" button. Finishing it shows what was earned and offers the next
/// lesson, so a learner can work through a course without going back to the list.
///
/// SCORM, cmi5 and Unity lessons don't come here: they open straight into
/// PackagePlayerView, because they bring their own full-screen player.
struct LessonScreen: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme
    @Environment(\.dismiss) private var dismiss
    @Environment(\.scenePhase) private var scenePhase

    let lesson: CourseOutline.LessonSummary
    /// The lesson after this one in the course, offered once this one is done.
    let next: CourseOutline.LessonSummary?
    let onNext: (CourseOutline.LessonSummary) -> Void

    @State private var detail: LessonDetail?
    /// Slide lessons only: the published deck, with its narration and clips.
    @State private var published: PublishedLesson?
    @State private var error: String?
    /// Showing the copy saved on this device because there's no connection.
    @State private var offline = false
    @State private var completion: LessonCompletion?
    /// Finished offline: the completion waits in the outbox until we're back online.
    @State private var queued = false
    @State private var completeError: String?
    @State private var completing = false
    @State private var award: Award?
    /// Forge Immersive (format 2) lessons still use their own scene player.
    @State private var immersive = false
    @State private var slidesError: String?
    /// The Report a problem sheet is up.
    @State private var reporting = false

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: BrandMetric.space4) {
                    if offline {
                        Label("Offline copy. Your progress is sent when you're back online.", systemImage: "wifi.slash")
                            .font(BrandFont.small)
                            .foregroundStyle(theme.ink2)
                    }
                    if let detail {
                        page(detail)
                    } else if let error {
                        ContentUnavailableView("Can't open this lesson", systemImage: "exclamationmark.triangle", description: Text(error))
                    } else {
                        ProgressView().frame(maxWidth: .infinity, minHeight: 240)
                    }
                }
                .padding(BrandMetric.space4)
                // A comfortable reading width on a landscape iPad; full width on a phone.
                .frame(maxWidth: 920)
                .frame(maxWidth: .infinity)
            }
            .background(theme.cream.ignoresSafeArea())
            .navigationTitle(lesson.title)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Close") { dismiss() }
                }
                // Report a problem with this lesson: the web's flag button. The server
                // finds the course and its content version from the lesson id.
                ToolbarItem(placement: .primaryAction) {
                    Button { reporting = true } label: {
                        Label("Report a problem", systemImage: "flag")
                    }
                }
            }
        }
        .sheet(isPresented: $reporting) {
            ReportProblemSheet(lessonId: lesson.id, lessonTitle: lesson.title)
        }
        .sheet(isPresented: Binding(get: { award != nil }, set: { if !$0 { award = nil } })) {
            if let award {
                AwardSheet(award: award, courseDone: completion?.completed == true)
                    .presentationDetents([.medium])
            }
        }
        .fullScreenCover(isPresented: $immersive) {
            LessonPlayerView(lesson: lesson)
        }
        .task { await load() }
        // Seat time: some courses need a set number of minutes before they count, as on
        // the web. Only while the app is in front, in 30-second steps like the web timer
        // (a part step when the learner leaves is dropped, which only ever undercounts).
        .task(id: scenePhase) {
            guard scenePhase == .active else { return }
            while !Task.isCancelled {
                try? await Task.sleep(for: .seconds(30))
                if Task.isCancelled { break }
                try? await app.learn.seatTime(lesson.id, seconds: 30)
            }
        }
    }

    // MARK: - The page

    @ViewBuilder private func page(_ detail: LessonDetail) -> some View {
        header(detail)
        lessonBody(detail)
        if let points = detail.keyPoints, !points.isEmpty {
            KeyPointsCard(points: points)
        }
        if let transcript = detail.transcript, !transcript.isEmpty {
            DisclosureGroup("Transcript") {
                Text(transcript).font(BrandFont.body).foregroundStyle(theme.ink2).textSelection(.enabled)
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .padding(.top, BrandMetric.space2)
            }
            .tint(theme.ink)
            .forgeCard()
        }
        if let quiz = detail.quiz {
            QuizView(lessonId: detail.id, quiz: quiz, offline: offline) { finished(with: $0) }
        } else if showsMarkComplete(detail) {
            VStack(alignment: .leading, spacing: BrandMetric.space2) {
                if let completeError {
                    Text(completeError).font(BrandFont.small).foregroundStyle(theme.danger)
                }
                Button(completing ? "Saving…" : "Mark as complete") { Task { await complete() } }
                    .buttonStyle(.forgePrimary)
                    .disabled(completing)
            }
        }
        status(detail)
        if isDone(detail), let next {
            Button {
                onNext(next)
            } label: {
                Label("Next: \(next.title)", systemImage: "arrow.right")
                    .frame(maxWidth: .infinity)
            }
            .buttonStyle(.forgePrimary)
            .keyboardShortcut(.return, modifiers: .command)
        }
    }

    private func header(_ detail: LessonDetail) -> some View {
        VStack(alignment: .leading, spacing: BrandMetric.space1) {
            if let module = detail.moduleTitle, !module.isEmpty {
                Text([detail.moduleLabel, module].compactMap { $0 }.joined(separator: " · "))
                    .font(BrandFont.caption)
                    .foregroundStyle(theme.muted)
            }
            Text(detail.title).font(BrandFont.pageTitle).foregroundStyle(theme.ink)
            HStack(spacing: BrandMetric.space3) {
                if let minutes = detail.estimatedMinutes, minutes > 0 {
                    Label("\(minutes) min", systemImage: "clock")
                }
                if let xp = detail.xpReward, xp > 0 {
                    Label("\(xp) XP", systemImage: "star")
                }
            }
            .font(BrandFont.small)
            .foregroundStyle(theme.ink2)
        }
    }

    /// The lesson itself, by type. Mirrors the `@switch (view())` on the web page.
    @ViewBuilder private func lessonBody(_ detail: LessonDetail) -> some View {
        switch detail.contentType {
        case "slides":
            if let published, let deck = published.slideDeck {
                SlideDeckView(
                    lessonId: detail.id,
                    deck: deck,
                    published: published,
                    questions: detail.quiz?.questions ?? [],
                    offline: offline
                ) {
                    // Finishing the slides completes the lesson, as on the web. When it
                    // fails, the Mark as complete button appears so it can be retried.
                    if detail.quiz == nil && !isDone(detail) { Task { await complete() } }
                }
            } else if published != nil {
                Button {
                    immersive = true
                } label: {
                    Label("Start the lesson", systemImage: "play.fill").frame(maxWidth: .infinity)
                }
                .buttonStyle(.forgePrimary)
            } else if let slidesError {
                VStack(alignment: .leading, spacing: BrandMetric.space2) {
                    Text(slidesError).font(BrandFont.body).foregroundStyle(theme.ink2)
                    Button("Retry") { Task { await loadSlides() } }.buttonStyle(.forgeSecondary)
                }
            } else {
                ProgressView().frame(maxWidth: .infinity, minHeight: 200)
            }
        case "video":
            VideoLessonBody(detail: detail)
        case "game" where detail.gameId != nil:
            CardGameView(lessonId: detail.id, gameId: detail.gameId!, offline: offline) { finished(with: $0) }
        case "signoff":
            // A supervisor's floor check: done on the job, signed off in the admin app.
            Text(detail.completed
                ? "Your supervisor signed off this floor check."
                : "This one happens on the job. Ask your supervisor for your floor check: they watch you do each key point, then sign it off.")
                .font(BrandFont.body)
                .foregroundStyle(theme.ink2)
        case "quiz":
            Text("Answer the questions below to finish this lesson.")
                .font(BrandFont.body)
                .foregroundStyle(theme.ink2)
        default:
            LinkLessonBody(detail: detail)
        }
    }

    @ViewBuilder private func status(_ detail: LessonDetail) -> some View {
        if let completion {
            Label {
                Text("Lesson complete. Course progress: \(completion.progressPct)%."
                    + (completion.completed ? " You finished the course." : ""))
            } icon: {
                Image(systemName: "checkmark.seal.fill").foregroundStyle(theme.success)
            }
            .font(BrandFont.bodyMedium)
            .foregroundStyle(theme.ink)
        } else if queued {
            Label("Saved on this device. Your completion is sent when you're back online.", systemImage: "tray.and.arrow.up")
                .font(BrandFont.small)
                .foregroundStyle(theme.ink2)
        } else if detail.completed {
            Label("You completed this lesson earlier.", systemImage: "checkmark.circle")
                .font(BrandFont.small)
                .foregroundStyle(theme.ink2)
        }
    }

    // MARK: - Completion

    private func isDone(_ detail: LessonDetail) -> Bool {
        completion != nil || queued || detail.completed
    }

    /// Same rule as the web page: lessons with a quiz or a game finish through them;
    /// slides finish when the last slide is done (the button only comes back if that
    /// failed); everything else has a button.
    private func showsMarkComplete(_ detail: LessonDetail) -> Bool {
        guard !isDone(detail) else { return false }
        if detail.contentType == "game" && detail.gameId != nil { return false }
        if detail.contentType == "signoff" { return false }  // only a supervisor completes it
        if detail.contentType == "slides" { return completeError != nil }
        return true
    }

    private func complete() async {
        completing = true
        defer { completing = false }
        completeError = nil
        do {
            finished(with: try await app.learn.completeLesson(lesson.id))
        } catch let failure where isOffline(failure) {
            // No connection: keep it in the outbox; it goes out on the next sync.
            do {
                try await app.library.enqueue(completion: lesson.id)
                queued = true
            } catch {
                completeError = "Couldn't save your completion on this device. Please try again."
            }
        } catch {
            completeError = (error as? APIError)?.message ?? "Couldn't save your completion. Please try again."
        }
    }

    /// A quiz, game or button finished the lesson.
    private func finished(with result: LessonCompletion?) {
        guard let result else { return }
        completion = result
        award = result.award
    }

    // MARK: - Loading

    private func load() async {
        do {
            let fresh = try await app.learn.lesson(lesson.id)
            detail = fresh
            offline = false
            if fresh.contentType == "slides" { await loadSlides() }
        } catch let failure where isOffline(failure) {
            // Saved for offline (CourseDetailView's "Save for offline") or nothing.
            detail = await app.library.detail(lesson.id)
            published = await app.library.lesson(lesson.id)
            offline = true
            if detail == nil {
                error = "This lesson isn't saved on this device. Connect to the internet to open it."
            }
        } catch {
            self.error = (error as? APIError)?.message ?? "Couldn't load the lesson. Please try again."
        }
    }

    private func loadSlides() async {
        slidesError = nil
        do {
            published = try await app.learn.published(lesson.id)
        } catch let failure where isOffline(failure) {
            // The connection dropped between the two calls: use the saved deck if any.
            published = await app.library.lesson(lesson.id)
            offline = true
            if published == nil { slidesError = "These slides aren't saved on this device." }
        } catch let failure as APIError where failure.status == 404 {
            slidesError = "This lesson's slides aren't published yet."
        } catch {
            slidesError = "Couldn't load the slides. Please try again."
        }
    }
}

/// "What to remember": the lesson's key points, as a card.
struct KeyPointsCard: View {
    @Environment(\.forgeTheme) private var theme
    let points: [LessonDetail.KeyPoint]

    var body: some View {
        VStack(alignment: .leading, spacing: BrandMetric.space3) {
            Text("Key points").font(BrandFont.sectionTitle).foregroundStyle(theme.ink).accessibilityAddTraits(.isHeader)
            ForEach(Array(points.enumerated()), id: \.offset) { _, point in
                HStack(alignment: .firstTextBaseline, spacing: BrandMetric.space2) {
                    Image(systemName: "checkmark.circle.fill").foregroundStyle(theme.ember)
                    VStack(alignment: .leading, spacing: 2) {
                        Text(point.title).font(BrandFont.bodyMedium).foregroundStyle(theme.ink)
                        if let body = point.body, !body.isEmpty {
                            Text(body).font(BrandFont.small).foregroundStyle(theme.ink2)
                        }
                    }
                }
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .forgeCard()
    }
}

/// A video lesson: an uploaded file plays in the system player (picture in picture
/// and AirPlay included); a Vimeo or YouTube link plays in the provider's own player.
struct VideoLessonBody: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme
    let detail: LessonDetail

    @State private var player: AVPlayer?
    @State private var embed: URL?
    @State private var link: URL?
    @State private var error: String?
    @State private var loaded = false

    var body: some View {
        Group {
            if let player {
                VideoPlayer(player: player)
                    .aspectRatio(16 / 9, contentMode: .fit)
                    .clipShape(RoundedRectangle(cornerRadius: BrandMetric.radiusMd))
                    .onDisappear { player.pause() }
            } else if let embed {
                WebEmbed(url: embed, referrer: app.webOrigin)
                    .aspectRatio(16 / 9, contentMode: .fit)
                    .clipShape(RoundedRectangle(cornerRadius: BrandMetric.radiusMd))
            } else if let link {
                Link(destination: link) {
                    Label("Open the video", systemImage: "arrow.up.forward.app")
                }
                .buttonStyle(.forgeSecondary)
            } else if let error {
                VStack(alignment: .leading, spacing: BrandMetric.space2) {
                    Text(error).font(BrandFont.small).foregroundStyle(theme.danger)
                    Button("Retry") { Task { await resolve() } }.buttonStyle(.forgeSecondary)
                }
            } else if loaded {
                Text("No video is available for this lesson yet.").font(BrandFont.body).foregroundStyle(theme.ink2)
            } else {
                ProgressView("Loading video…").frame(maxWidth: .infinity, minHeight: 200)
            }
        }
        .task { await resolve() }
    }

    /// Same order as the web page's `videoSrc`: an external link wins, then a file
    /// stored on Forge (a saved copy, or a fresh signed link).
    private func resolve() async {
        error = nil
        defer { loaded = true }
        let external = detail.externalUrl.trimmingCharacters(in: .whitespaces)
        if external.lowercased().hasPrefix("http") {
            if let url = VideoLink.embedURL(external) {
                embed = url
            } else if VideoLink.isFile(external), let url = URL(string: external) {
                player = AVPlayer(url: url)
            } else {
                link = URL(string: external)
            }
            return
        }
        do {
            if let url = try await app.assets.url(for: detail.assetRef) {
                player = AVPlayer(url: url)
            }
        } catch {
            self.error = isOffline(error)
                ? "This video isn't saved on this device. Connect to the internet to watch it."
                : "Couldn't load the video. Please try again."
        }
    }
}

/// Lessons that live somewhere else (a document, a web page): open it, then come back
/// and mark it complete, as on the web.
struct LinkLessonBody: View {
    @Environment(\.forgeTheme) private var theme
    let detail: LessonDetail

    var body: some View {
        let href = [detail.externalUrl, detail.assetRef]
            .first { $0.lowercased().hasPrefix("https://") || $0.lowercased().hasPrefix("http://") }
            .flatMap(URL.init(string:))
        VStack(alignment: .leading, spacing: BrandMetric.space2) {
            if let href {
                Link(destination: href) {
                    Label("Open the lesson content", systemImage: "arrow.up.forward.app")
                }
                .buttonStyle(.forgeSecondary)
                Text("It opens in Safari. Come back here and mark the lesson complete when you finish.")
                    .font(BrandFont.small)
                    .foregroundStyle(theme.ink2)
            } else {
                Text("This lesson can't be opened in the app yet.")
                    .font(BrandFont.body)
                    .foregroundStyle(theme.ink2)
            }
        }
    }
}

/// A web page shown inline: the Vimeo / YouTube players.
struct WebEmbed: UIViewRepresentable {
    let url: URL
    /// YouTube's embedded player refuses to play without a Referer (its "error 153"),
    /// so we send the Forge website's address, the same one the web app embeds from.
    var referrer: URL?

    func makeUIView(context: Context) -> WKWebView {
        let configuration = WKWebViewConfiguration()
        configuration.allowsInlineMediaPlayback = true
        configuration.allowsPictureInPictureMediaPlayback = true
        // Nothing is kept between videos: no cookies or storage outlive the lesson.
        configuration.websiteDataStore = .nonPersistent()
        let view = WKWebView(frame: .zero, configuration: configuration)
        view.isOpaque = false
        view.backgroundColor = .black
        view.scrollView.isScrollEnabled = false
        return view
    }

    func updateUIView(_ view: WKWebView, context: Context) {
        guard view.url != url else { return }
        var request = URLRequest(url: url)
        if let referrer { request.setValue(referrer.absoluteString, forHTTPHeaderField: "Referer") }
        view.load(request)
    }
}

/// What a first completion earned: the native version of the web award overlay.
struct AwardSheet: View {
    @Environment(\.forgeTheme) private var theme
    @Environment(\.dismiss) private var dismiss
    let award: Award
    let courseDone: Bool

    var body: some View {
        VStack(spacing: BrandMetric.space3) {
            Image(systemName: courseDone ? "trophy.fill" : "star.circle.fill")
                .font(.system(size: 56))
                .foregroundStyle(theme.emberGradient)
                .accessibilityHidden(true)
            Text(courseDone ? "Course complete!" : "Nice work!")
                .font(BrandFont.pageTitle)
                .foregroundStyle(theme.ink)
            Text("+\(award.awarded) XP").font(BrandFont.sectionTitle).foregroundStyle(theme.ember)
            Text(award.leveledUp ? "You reached level \(award.level)!" : "Level \(award.level) · \(award.totalXp) XP in all")
                .font(BrandFont.body)
                .foregroundStyle(theme.ink2)
            if award.streakDays > 0 {
                Label(
                    award.streakExtended ? "\(award.streakDays)-day streak. Keep it going!" : "\(award.streakDays)-day streak",
                    systemImage: "flame.fill"
                )
                .font(BrandFont.small)
                .foregroundStyle(theme.ink2)
            }
            ForEach(award.badges) { badge in
                Label("New badge: \(badge.name)", systemImage: "rosette")
                    .font(BrandFont.bodyMedium)
                    .foregroundStyle(theme.ink)
            }
            Button("Carry on") { dismiss() }
                .buttonStyle(.forgePrimary)
                .padding(.top, BrandMetric.space2)
        }
        .padding(BrandMetric.space6)
    }
}
