import SwiftUI
import ForgeAPI
import ForgeBrand
import ForgeCore
import ForgeLearn
import ForgeLive
import ForgeStage

/// My training: the courses this learner is enrolled in, with progress and what's next.
/// Works offline from what was saved on the device.
struct TrainingListView: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme
    @State private var enrollments: [MyEnrollment] = []
    /// Training programs (course folders) and the courses they can name.
    @State private var folders: [CourseFolder] = []
    @State private var catalog: [String: CatalogCourse] = [:]
    @State private var offline = false
    @State private var loading = false
    @State private var error: String?

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: BrandMetric.space4) {
                    if offline {
                        Label("You're offline. Showing what's saved on this device.", systemImage: "wifi.slash")
                            .font(BrandFont.small)
                            .foregroundStyle(theme.ink2)
                    }
                    if !folders.isEmpty {
                        Text("Training programs").font(BrandFont.sectionTitle).foregroundStyle(theme.ink).accessibilityAddTraits(.isHeader)
                        LazyVGrid(columns: [GridItem(.adaptive(minimum: 280), spacing: BrandMetric.space4, alignment: .top)], spacing: BrandMetric.space4) {
                            ForEach(folders) { folder in
                                NavigationLink(value: folder) {
                                    FolderCard(folder: folder, finished: finished(in: folder))
                                }
                                .buttonStyle(.plain)
                            }
                        }
                        Text("Your courses").font(BrandFont.sectionTitle).foregroundStyle(theme.ink).accessibilityAddTraits(.isHeader)
                            .padding(.top, BrandMetric.space2)
                    }
                    if enrollments.isEmpty && !loading {
                        Text(error ?? "No training assigned yet. When your company assigns a course, it shows up here.")
                            .font(BrandFont.body)
                            .foregroundStyle(theme.ink2)
                            .forgeCard()
                    }
                    // One column on a phone (and a folded iPhone Duo); two or more when
                    // unfolded or on an iPad.
                    LazyVGrid(columns: [GridItem(.adaptive(minimum: 300), spacing: BrandMetric.space4, alignment: .top)], spacing: BrandMetric.space4) {
                        ForEach(enrollments) { item in
                            NavigationLink(value: item.courseId) {
                                EnrollmentCard(item: item)
                            }
                            .buttonStyle(.plain)
                        }
                    }
                }
                .padding(BrandMetric.space4)
            }
            .background(theme.cream.ignoresSafeArea())
            .navigationTitle("My training")
            .navigationDestination(for: String.self) { courseId in
                CourseDetailView(courseId: courseId)
            }
            .navigationDestination(for: CourseFolder.self) { folder in
                CourseFolderView(folder: folder, enrollments: enrollments, catalog: catalog)
            }
            .refreshable { await load() }
            .overlay { if loading && enrollments.isEmpty { ProgressView() } }
        }
        .task { await load() }
    }

    private func finished(in folder: CourseFolder) -> Int {
        folder.courses.filter { entry in
            enrollments.contains { $0.courseId == entry.courseId && $0.completedAt != nil }
        }.count
    }

    private func load() async {
        loading = true
        defer { loading = false }
        await app.syncOutbox()
        // Programs are a nice extra on top of the course list: a server without them
        // (or no connection) just leaves the section out.
        async let folderList = try? app.learn.courseFolders()
        async let courseList = try? app.learn.catalog()
        if let list = await folderList { folders = list }
        if let list = await courseList {
            catalog = Dictionary(list.map { ($0.id, $0) }, uniquingKeysWith: { first, _ in first })
        }
        do {
            enrollments = try await app.learn.enrollments()
            try? await app.library.save(enrollments: enrollments)
            offline = false
            error = nil
        } catch {
            if isOffline(error), let saved = await app.library.enrollments() {
                enrollments = saved
                offline = true
            } else {
                self.error = error.localizedDescription
            }
        }
    }
}

struct EnrollmentCard: View {
    @Environment(\.forgeTheme) private var theme
    let item: MyEnrollment

    var body: some View {
        VStack(alignment: .leading, spacing: BrandMetric.space2) {
            Text(item.course.title).font(BrandFont.sectionTitle).foregroundStyle(theme.ink)
            if let next = item.nextLesson {
                Text("Next: \(next.title)").font(BrandFont.body).foregroundStyle(theme.ink2)
            } else if item.completedAt != nil {
                Label("Completed", systemImage: "checkmark.seal.fill").font(BrandFont.small).foregroundStyle(theme.success)
            }
            HStack {
                ProgressBar(value: Double(item.progressPct) / 100)
                Text("\(item.progressPct)%").font(BrandFont.caption).foregroundStyle(theme.muted).monospacedDigit()
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .forgeCard()
    }
}

/// The Forge progress bar: ember gradient on a muted track.
struct ProgressBar: View {
    @Environment(\.forgeTheme) private var theme
    let value: Double

    var body: some View {
        GeometryReader { geometry in
            ZStack(alignment: .leading) {
                Capsule().fill(theme.line)
                Capsule().fill(theme.emberGradient)
                    .frame(width: geometry.size.width * min(max(value, 0), 1))
            }
        }
        .frame(height: 8)
        .accessibilityElement()
        .accessibilityLabel("Progress")
        .accessibilityValue("\(Int(value * 100)) percent")
    }
}

/// A course: its lessons in order, and saving it for offline use when allowed.
struct CourseDetailView: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme
    let courseId: String

    @State private var course: CourseOutline?
    @State private var saved: Set<String> = []
    @State private var downloading = false
    @State private var error: String?
    @State private var playing: CourseOutline.LessonSummary?
    @State private var package: CourseOutline.LessonSummary?

    var body: some View {
        List {
            if let course {
                if let summary = course.summary, !summary.isEmpty {
                    Text(summary).font(BrandFont.body).foregroundStyle(theme.ink2)
                }
                ForEach(course.modules) { module in
                    Section(module.title) {
                        ForEach(module.lessons.filter { $0.alternativeFor == nil }) { lesson in
                            lessonRow(lesson)
                        }
                    }
                }
                if course.availableOffline == true {
                    Section {
                        Button {
                            Task { await download(course) }
                        } label: {
                            Label(allSaved(course) ? "Saved on this device" : "Save for offline", systemImage: allSaved(course) ? "checkmark.icloud" : "arrow.down.circle")
                        }
                        .disabled(downloading || allSaved(course))
                        if downloading { ProgressView() }
                    } footer: {
                        Text("Saved lessons play without a connection, with their pictures, narration and videos. Completions are sent when you're back online; quizzes and games need a connection.")
                    }
                }
            } else if let error {
                Text(error).foregroundStyle(theme.danger)
            } else {
                ProgressView()
            }
        }
        .scrollContentBackground(.hidden)
        .background(theme.cream.ignoresSafeArea())
        .navigationTitle(course?.title ?? "Course")
        .fullScreenCover(item: $playing, onDismiss: { Task { await load() } }) { lesson in
            LessonScreen(lesson: lesson, next: course.flatMap { next(after: lesson, in: $0) }) { next in
                open(next)
            }
        }
        .fullScreenCover(item: $package, onDismiss: { Task { await load() } }) { lesson in
            if let kind = PackageKind(contentType: lesson.contentType) {
                PackagePlayerView(lesson: lesson, kind: kind)
            }
        }
        .task { await load() }
    }

    private func lessonRow(_ lesson: CourseOutline.LessonSummary) -> some View {
        let kind = PackageKind(contentType: lesson.contentType)
        return Button {
            open(lesson)
        } label: {
            HStack(spacing: BrandMetric.space3) {
                Image(systemName: lesson.completed == true ? "checkmark.circle.fill" : (lesson.opensInApp ? icon(lesson) : "globe"))
                    .font(.title3)
                    .foregroundStyle(lesson.completed == true ? theme.success : theme.ember)
                    .frame(width: 28)
                VStack(alignment: .leading, spacing: 2) {
                    Text(lesson.title).font(BrandFont.bodyMedium).foregroundStyle(theme.ink)
                    Text(subtitle(lesson, kind))
                        .font(BrandFont.caption)
                        .foregroundStyle(theme.muted)
                }
                Spacer()
                if saved.contains(lesson.id) {
                    Image(systemName: "arrow.down.circle.fill").foregroundStyle(theme.muted).accessibilityLabel("Saved")
                }
            }
        }
    }

    /// SCORM, cmi5 and Unity bring their own full-screen player; everything else opens
    /// the lesson screen.
    private func open(_ lesson: CourseOutline.LessonSummary) {
        playing = nil
        package = nil
        if PackageKind(contentType: lesson.contentType) != nil {
            package = lesson
        } else {
            playing = lesson
        }
    }

    /// The lesson after `lesson` in teaching order (accessible stand-ins skipped).
    private func next(after lesson: CourseOutline.LessonSummary, in course: CourseOutline) -> CourseOutline.LessonSummary? {
        let order = course.modules.flatMap { $0.lessons.filter { $0.alternativeFor == nil } }
        guard let at = order.firstIndex(where: { $0.id == lesson.id }), at + 1 < order.count else { return nil }
        return order[at + 1]
    }

    private func icon(_ lesson: CourseOutline.LessonSummary) -> String {
        switch lesson.contentType {
        case "video": "play.rectangle"
        case "quiz": "checklist"
        case "game": "gamecontroller"
        case "unity": "cube"
        default: "play.circle"
        }
    }

    private func subtitle(_ lesson: CourseOutline.LessonSummary, _ kind: PackageKind?) -> String {
        switch kind {
        case .unity: return "Simulator · needs a connection"
        case .scorm, .cmi5: return "Interactive lesson · needs a connection"
        case nil: return lesson.opensInApp ? minutes(lesson) : "Opens in Safari"
        }
    }

    private func minutes(_ lesson: CourseOutline.LessonSummary) -> String {
        lesson.estimatedMinutes.map { "\($0) min" } ?? "Lesson"
    }

    private func allSaved(_ course: CourseOutline) -> Bool {
        let playable = course.lessons.filter(\.playsInApp).map(\.id)
        return !playable.isEmpty && playable.allSatisfy(saved.contains)
    }

    private func load() async {
        do {
            var fresh = try await app.learn.course(courseId)
            // Opening a published course from a training program starts it, as on the
            // web: lessons need an enrollment to record progress. Enrolling twice is
            // harmless (the server keeps the existing one).
            if fresh.enrollment == nil, fresh.status == "published" {
                try await app.learn.enroll(courseId)
                fresh = try await app.learn.course(courseId)
            }
            course = fresh
            if fresh.availableOffline == true { try? await app.library.save(fresh) }
            error = nil
        } catch {
            if isOffline(error), let local = await app.library.course(courseId) {
                course = local
            } else if course == nil {
                self.error = error.localizedDescription
            }
        }
        saved = await app.library.savedLessonIds()
    }

    private func download(_ course: CourseOutline) async {
        downloading = true
        defer { downloading = false }
        do {
            try await app.library.download(course: course, using: app.learn, assets: app.assets)
        } catch {
            self.error = error.localizedDescription
        }
        saved = await app.library.savedLessonIds()
    }
}

/// Playing a lesson on your own: the scene, the activity under it, and Back / Next.
struct LessonPlayerView: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme
    @Environment(\.dismiss) private var dismiss
    let lesson: CourseOutline.LessonSummary

    @State private var player: LessonPlayer?
    @State private var taps: [Tap] = []

    var body: some View {
        NavigationStack {
            Group {
                if let player {
                    content(player)
                } else {
                    ProgressView()
                }
            }
            .background(theme.cream.ignoresSafeArea())
            .navigationTitle(lesson.title)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .topBarLeading) {
                    Button("Close") { dismiss() }
                }
            }
        }
        .task {
            let next = LessonPlayer(lessonId: lesson.id, title: lesson.title, api: app.learn, library: app.library)
            player = next
            await next.load()
        }
    }

    @ViewBuilder private func content(_ player: LessonPlayer) -> some View {
        if player.finished {
            VStack(spacing: BrandMetric.space4) {
                Image(systemName: "checkmark.seal.fill").font(.system(size: 64)).foregroundStyle(theme.success)
                Text("Lesson complete").font(BrandFont.pageTitle).foregroundStyle(theme.ink)
                Text(player.playingOffline ? "We'll record it when you're back online." : "Nice work.")
                    .font(BrandFont.body)
                    .foregroundStyle(theme.ink2)
                Button("Done") { dismiss() }.buttonStyle(.forgePrimary)
            }
            .padding()
        } else {
            VStack(spacing: 0) {
                ProgressBar(value: player.progress).padding(.horizontal).padding(.top, 8)
                if player.playingOffline {
                    Label("Offline copy", systemImage: "wifi.slash").font(BrandFont.caption).foregroundStyle(theme.muted).padding(.top, 4)
                }
                if let plan = player.plan {
                    let hunting = plan.interaction?.type == .hunt && player.currentAttempt == nil && !player.queued.contains(plan.beatId)
                    // Stacked on a phone; side by side on an unfolded iPhone Duo or an iPad;
                    // either side of the fold when half open. Answers in progress survive.
                    AdaptiveStage(hasPanel: plan.interaction != nil || !(plan.narration?.script ?? "").isEmpty) {
                        StageView(
                            plan: plan,
                            audience: .device,
                            marks: hunting ? taps : [],
                            onTap: hunting ? { @MainActor @Sendable tap in if taps.count < 60 { taps.append(tap) } } : nil
                        )
                        .padding(8)
                    } panel: {
                        VStack(alignment: .leading, spacing: 8) {
                            if let narration = plan.narration?.script, !narration.isEmpty {
                                Text(narration).font(BrandFont.body).foregroundStyle(theme.ink2).padding(.horizontal)
                            }
                            if let interaction = plan.interaction {
                                SelfPacedPanel(player: player, plan: plan, interaction: interaction, taps: $taps)
                            }
                        }
                        .padding(.vertical, 8)
                    }
                } else if let error = player.error {
                    Text(error).foregroundStyle(theme.danger).padding()
                    Spacer(minLength: 8)
                } else {
                    Spacer(minLength: 8)
                }
                HStack {
                    Button { player.previous() } label: { Label("Back", systemImage: "chevron.left") }
                        .buttonStyle(.forgeSecondary)
                        .disabled(player.atStart)
                    Spacer()
                    Button(player.atEnd ? "Finish" : "Next") {
                        taps = []
                        Task { await player.next() }
                    }
                    .buttonStyle(.forgePrimary)
                    .disabled(!player.canContinue)
                }
                .padding()
            }
        }
    }
}

/// The activity under the scene when taking a lesson alone. Answers are graded by the
/// server (queued while offline); after the first answer the result shows what was
/// missed, and the learner can try again for practice.
struct SelfPacedPanel: View {
    @Environment(\.forgeTheme) private var theme
    let player: LessonPlayer
    let plan: BeatPlan
    let interaction: Interaction
    @Binding var taps: [Tap]

    @State private var order: [Step] = []
    @State private var opened: Set<String> = []
    @State private var retrying = false

    var body: some View {
        VStack(alignment: .leading, spacing: BrandMetric.space3) {
            Text(interaction.prompt).font(BrandFont.bodyMedium.weight(.semibold)).foregroundStyle(theme.ink)
            if let attempt = player.currentAttempt, !retrying {
                ResultCard(grade: attempt.result, interaction: interaction)
                if let missed = attempt.result.missed, !missed.isEmpty {
                    Text("Missed: highlighted on the scene now.").font(BrandFont.small).foregroundStyle(theme.ink2)
                }
                if let right = attempt.result.correctOrder, interaction.type == .sequence {
                    let steps = interaction.steps ?? []
                    Text("Right order: " + right.compactMap { id in steps.first { $0.id == id }?.text }.joined(separator: " → "))
                        .font(BrandFont.small)
                        .foregroundStyle(theme.ink2)
                }
                if attempt.result.passed == false {
                    Button("Try again (practice)") {
                        retrying = true
                        reset()
                    }
                    .buttonStyle(.forgeSecondary)
                }
            } else if player.queued.contains(plan.beatId) && !retrying {
                Label("Saved. It's graded when you're back online.", systemImage: "tray.and.arrow.up")
                    .font(BrandFont.small)
                    .foregroundStyle(theme.ink2)
            } else {
                answerArea
            }
            if let error = player.error {
                Text(error).font(BrandFont.caption).foregroundStyle(theme.danger)
            }
        }
        .forgeCard()
        .padding(.horizontal, 8)
        .onAppear { reset() }
        .onChange(of: plan.beatId) { _, _ in
            retrying = false
            reset()
        }
    }

    private func reset() {
        order = interaction.steps ?? []
        opened = []
        taps = []
    }

    @ViewBuilder private var answerArea: some View {
        switch interaction.type {
        case .vote:
            ForEach(interaction.options ?? []) { option in
                Button {
                    send(.vote(plan.beatId, option: option.id))
                } label: {
                    Text(option.text).frame(maxWidth: .infinity, alignment: .leading)
                }
                .buttonStyle(.forgeSecondary)
            }
        case .sequence:
            List {
                ForEach(order) { step in Text(step.text) }
                    .onMove { from, to in order.move(fromOffsets: from, toOffset: to) }
            }
            .environment(\.editMode, .constant(.active))
            .listStyle(.plain)
            .frame(minHeight: CGFloat(order.count) * 48)
            Button("Check my order") { send(.sequence(plan.beatId, order: order.map(\.id))) }
                .buttonStyle(.forgePrimary)
        case .inspect:
            let hotspots = plan.visible.filter { (interaction.hotspots ?? []).contains($0.id) }
            ForEach(hotspots) { spot in
                Button {
                    opened.insert(spot.id)
                } label: {
                    VStack(alignment: .leading, spacing: 4) {
                        Label(spot.label ?? spot.id, systemImage: opened.contains(spot.id) ? "checkmark.circle.fill" : "circle")
                            .foregroundStyle(opened.contains(spot.id) ? theme.success : theme.ink)
                        if opened.contains(spot.id) {
                            Text(spot.detail ?? spot.text ?? "").font(BrandFont.small).foregroundStyle(theme.ink2)
                        }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                }
                .buttonStyle(.plain)
            }
            Button("Done inspecting") { send(.inspect(plan.beatId, opened: Array(opened))) }
                .buttonStyle(.forgePrimary)
                .disabled(opened.count < hotspots.count)
        case .hunt:
            Text(taps.isEmpty ? "Tap each hazard you can see on the scene." : "\(taps.count) tap\(taps.count == 1 ? "" : "s"). Tap more, or check.")
                .font(BrandFont.small)
                .foregroundStyle(theme.ink2)
            HuntList(plan: plan, taps: $taps)
            HStack {
                Button("Clear") { taps = [] }
                    .buttonStyle(.forgeSecondary)
                    .disabled(taps.isEmpty)
                Spacer()
                Button("Check my hazards") { send(.hunt(plan.beatId, taps: taps)) }
                    .buttonStyle(.forgePrimary)
                    .disabled(taps.isEmpty)
            }
        }
    }

    private func send(_ body: BeatAnswerBody) {
        Task {
            await player.submit(body)
            retrying = false
        }
    }
}
