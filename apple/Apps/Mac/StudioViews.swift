import SwiftUI
import ForgeAPI
import ForgeBrand
import ForgeCore
import ForgeLearn
import ForgeLive
import ForgeStage
import ForgeStudio

/// Forge Studio: build Forge Immersive lessons and Hazard Boards on the Mac. Edits are
/// the same ops Claude sends through the Forge MCP, so both can work on one lesson.
enum StudioWindow {
    static let id = "studio"
    static let title = "Forge Studio"
}

extension AppModel {
    /// The studio endpoints, on the signed-in client.
    var studio: StudioAPI { StudioAPI(client: auth.api) }
}

/// Scene kits from the server's library, falling back to the ones built into the app.
@MainActor
@Observable
final class KitCatalog {
    private(set) var kits: [SceneKitInfo] = KitLibrary.all

    func load(_ api: StudioAPI) async {
        if let list = try? await api.kits(), !list.isEmpty { kits = list }
    }

    func kit(for ref: String?) -> SceneKitInfo? {
        guard let ref, ref.hasPrefix("kit:") else { return nil }
        let slug = String(ref.dropFirst(4))
        return kits.first { $0.slug == slug } ?? KitLibrary.kit(for: ref)
    }
}

struct StudioRoot: View {
    enum Item: Hashable {
        case lesson(String)
        case board(String)
        case newBoard
    }

    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme
    @State private var drafts: [DraftLesson] = []
    @State private var boards: [HazardBoardSummary] = []
    @State private var selection: Item?
    @State private var document: StudioDocument?
    @State private var catalog = KitCatalog()
    @State private var addingLesson = false
    @State private var error: String?

    var body: some View {
        if app.me == nil {
            Text("Sign in in the Forge Immersive window first.").foregroundStyle(theme.ink2)
        } else {
            split
        }
    }

    private var split: some View {
        NavigationSplitView {
            List(selection: $selection) {
                Section("Lessons") {
                    ForEach(drafts) { item in
                        VStack(alignment: .leading, spacing: 2) {
                            Text(item.title).foregroundStyle(theme.ink)
                            Text(item.publishedVersion.map { "\(item.courseTitle) · published v\($0)" } ?? "\(item.courseTitle) · not published")
                                .font(BrandFont.caption)
                                .foregroundStyle(theme.muted)
                        }
                        .tag(Item.lesson(item.lessonId))
                    }
                }
                Section("Hazard Boards") {
                    ForEach(boards) { board in
                        Label(board.title, systemImage: "square.grid.3x3.fill").tag(Item.board(board.id))
                    }
                    Label("New board", systemImage: "plus").tag(Item.newBoard)
                }
            }
            .navigationSplitViewColumnWidth(min: 230, ideal: 270)
            .toolbar {
                Button("New lesson", systemImage: "plus") { addingLesson = true }
                Button("Refresh", systemImage: "arrow.clockwise") { Task { await load() } }
            }
        } detail: {
            detail
        }
        .sheet(isPresented: $addingLesson) {
            NewLessonSheet { lessonId in
                Task {
                    await load()
                    selection = .lesson(lessonId)
                }
            }
        }
        .task {
            await catalog.load(app.studio)
            await load()
        }
        .onChange(of: selection) { _, item in
            guard case .lesson(let id) = item else {
                document = nil
                return
            }
            Task { await open(id) }
        }
    }

    @ViewBuilder private var detail: some View {
        switch selection {
        case .lesson:
            if let document {
                StudioEditor(document: document, catalog: catalog)
                    .id(document.lessonId)
            } else if let error {
                Text(error).foregroundStyle(theme.danger)
            } else {
                ProgressView()
            }
        case .board(let id):
            BoardBuilder(boardId: id) { await load() }
                .id(id)
        case .newBoard:
            BoardBuilder(boardId: nil) { await load() }
        case nil:
            VStack(spacing: BrandMetric.space3) {
                ForgeShield().frame(height: 56)
                Text("Pick a lesson or a Hazard Board, or start a new lesson.")
                    .font(BrandFont.body)
                    .foregroundStyle(theme.ink2)
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .background(theme.cream)
        }
    }

    private func load() async {
        do {
            drafts = try await app.studio.drafts()
            boards = try await app.studio.boards()
            error = nil
        } catch {
            self.error = error.localizedDescription
        }
    }

    private func open(_ lessonId: String) async {
        document = nil
        error = nil
        do {
            let draft = try await app.studio.draft(lessonId)
            let title = drafts.first { $0.lessonId == lessonId }?.title ?? "Lesson"
            document = try StudioDocument(draft: draft, title: title, api: app.studio)
        } catch {
            self.error = error.localizedDescription
        }
    }
}

/// Add a slide lesson to a course and start a Forge Immersive draft on it.
struct NewLessonSheet: View {
    @Environment(AppModel.self) private var app
    @Environment(\.dismiss) private var dismiss
    @Environment(\.forgeTheme) private var theme
    let created: @MainActor (String) -> Void

    @State private var courses: [StudioCourse] = []
    @State private var courseId: String?
    @State private var outline: CourseOutline?
    @State private var moduleId: String?
    @State private var title = ""
    @State private var busy = false
    @State private var error: String?

    var body: some View {
        VStack(alignment: .leading, spacing: BrandMetric.space4) {
            Text("New Forge Immersive lesson").font(BrandFont.sectionTitle).foregroundStyle(theme.ink)
            Picker("Course", selection: $courseId) {
                Text("Choose a course").tag(String?.none)
                ForEach(courses) { Text($0.title).tag(Optional($0.id)) }
            }
            Picker("Module", selection: $moduleId) {
                Text("Choose a module").tag(String?.none)
                ForEach(outline?.modules ?? []) { Text($0.title).tag(Optional($0.id)) }
            }
            .disabled(outline == nil)
            TextField("Lesson title", text: $title)
            if let error {
                Text(error).font(BrandFont.small).foregroundStyle(theme.danger)
            }
            HStack {
                Spacer()
                Button("Cancel") { dismiss() }
                    .buttonStyle(.forgeSecondary)
                Button("Create") { Task { await create() } }
                    .buttonStyle(.forgePrimary)
                    .keyboardShortcut(.defaultAction)
                    .disabled(busy || moduleId == nil || title.trimmingCharacters(in: .whitespaces).isEmpty)
            }
        }
        .padding(BrandMetric.space6)
        .frame(width: 460)
        .task {
            courses = (try? await app.studio.courses()) ?? []
        }
        .onChange(of: courseId) { _, id in
            outline = nil
            moduleId = nil
            guard let id else { return }
            Task { outline = try? await app.studio.course(id) }
        }
    }

    private func create() async {
        guard let moduleId else { return }
        busy = true
        defer { busy = false }
        do {
            let order = (outline?.modules.first { $0.id == moduleId }?.lessons.count ?? 0) + 1
            let lesson = try await app.studio.addLesson(module: moduleId, title: title, order: order)
            _ = try await app.studio.create(lesson.id, lessonJSON: StudioLesson.starter(title: title))
            created(lesson.id)
            dismiss()
        } catch {
            self.error = error.localizedDescription
        }
    }
}

/// One lesson in the studio: scenes on the left, the stage with the beat timeline under
/// it, and the inspector on the right.
struct StudioEditor: View {
    @Environment(\.openWindow) private var openWindow
    @Environment(\.forgeTheme) private var theme
    @Bindable var document: StudioDocument
    let catalog: KitCatalog

    @State private var publishing = false

    var body: some View {
        HStack(spacing: 0) {
            SceneList(document: document, catalog: catalog)
                .frame(width: 230)
            Divider()
            VStack(spacing: 0) {
                stage
                Divider()
                BeatTimeline(document: document)
                    .frame(height: 96)
            }
            .frame(minWidth: 520)
            Divider()
            StudioInspector(document: document, catalog: catalog)
                .frame(width: 320)
        }
        .background(theme.cream)
        .toolbar {
            ToolbarItemGroup {
                saveStatus
                Button("Reload", systemImage: "arrow.clockwise") { Task { await document.reload() } }
                    .help("See edits Claude or other authors made")
                Button("Preview", systemImage: "eye") { openWindow(id: DraftPreviewWindow.id) }
                Button("Publish…") { publishing = true }
                    .buttonStyle(.forgePrimary)
            }
        }
        .confirmationDialog("Publish \(document.title)?", isPresented: $publishing) {
            Button("Publish to learners") { Task { _ = await document.publish() } }
                .disabled(!document.issues.isEmpty)
        } message: {
            if document.issues.isEmpty {
                Text("Learners get this version from their next start. Live classes keep the version they started with.")
            } else {
                Text("Fix these first:\n" + document.issues.joined(separator: "\n"))
            }
        }
    }

    private var stage: some View {
        VStack(spacing: BrandMetric.space2) {
            if let message = document.message {
                HStack {
                    Image(systemName: "exclamationmark.triangle.fill").foregroundStyle(theme.warning)
                    Text(message).font(BrandFont.small).foregroundStyle(theme.ink)
                    Spacer()
                    Button("Dismiss") { document.message = nil }.buttonStyle(.borderless)
                }
                .padding(BrandMetric.space2)
                .background(theme.flameCream, in: RoundedRectangle(cornerRadius: BrandMetric.radiusSm))
            }
            if let plan = document.plan {
                StageView(plan: plan, kit: catalog.kit(for: plan.stage.kitRef), audience: .presenterPreview)
                    .clipShape(RoundedRectangle(cornerRadius: BrandMetric.radiusMd))
                    .shadow(color: .black.opacity(0.15), radius: 8, y: 3)
            } else {
                ContentUnavailableView("Nothing to show", systemImage: "rectangle.dashed")
            }
            if let notes = document.scene?.notes, !notes.isEmpty {
                Text("Notes: \(notes)").font(BrandFont.caption).foregroundStyle(theme.muted).lineLimit(2)
            }
        }
        .padding(BrandMetric.space4)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
    }

    @ViewBuilder private var saveStatus: some View {
        if document.hasUnsavedEdits {
            Label("Saving", systemImage: "arrow.triangle.2.circlepath").foregroundStyle(theme.muted)
        } else if !document.issues.isEmpty {
            Label("\(document.issues.count) to fix", systemImage: "exclamationmark.circle")
                .foregroundStyle(theme.warning)
                .help(document.issues.joined(separator: "\n"))
        } else {
            Label(document.publishedVersion.map { "Saved · live v\($0)" } ?? "Saved", systemImage: "checkmark.circle")
                .foregroundStyle(theme.success)
        }
    }
}

/// The lesson's scenes, in order, with add, move, hide and delete.
struct SceneList: View {
    @Environment(\.forgeTheme) private var theme
    let document: StudioDocument
    let catalog: KitCatalog

    var body: some View {
        VStack(spacing: 0) {
            List(selection: Binding(get: { document.sceneId }, set: { if let id = $0 { document.select(scene: id) } })) {
                ForEach(Array(document.lesson.scenes.enumerated()), id: \.element.id) { index, scene in
                    HStack(spacing: BrandMetric.space2) {
                        Text("\(index + 1)").font(BrandFont.caption).foregroundStyle(theme.muted).frame(width: 18)
                        Image(systemName: icon(scene.stage.kind)).foregroundStyle(theme.ember)
                        VStack(alignment: .leading, spacing: 1) {
                            Text(scene.title?.isEmpty == false ? scene.title! : scene.id)
                                .foregroundStyle(scene.hidden == true ? theme.muted : theme.ink)
                            Text("\(scene.beats.count) beat\(scene.beats.count == 1 ? "" : "s")\(scene.hidden == true ? " · hidden" : "")")
                                .font(BrandFont.caption)
                                .foregroundStyle(theme.muted)
                        }
                    }
                    .tag(scene.id)
                    .contextMenu {
                        Button("Move up") { document.moveScene(scene.id, by: -1) }
                        Button("Move down") { document.moveScene(scene.id, by: 1) }
                        Button(scene.hidden == true ? "Show to learners" : "Hide from learners") {
                            document.change(scene: scene.id) { $0.hidden = !(scene.hidden ?? false) }
                        }
                        Divider()
                        Button("Delete scene", role: .destructive) { document.removeScene(scene.id) }
                    }
                }
            }
            Divider()
            Menu {
                Button("Title or text scene") {
                    document.addScene(title: "New scene", stage: Stage(kind: .flat))
                }
                Section("On a scene kit") {
                    ForEach(catalog.kits, id: \.slug) { kit in
                        Button(kit.title) {
                            let kind = Stage.Kind(rawValue: kit.kind ?? "layered") ?? .layered
                            document.addScene(title: kit.title, stage: Stage(kind: kind, kitRef: "kit:\(kit.slug)", mood: .normal))
                        }
                    }
                }
            } label: {
                Label("Add scene", systemImage: "plus")
            }
            .menuStyle(.borderlessButton)
            .padding(BrandMetric.space2)
        }
    }

    private func icon(_ kind: Stage.Kind) -> String {
        switch kind {
        case .flat: "rectangle"
        case .layered: "square.3.layers.3d"
        case .panorama: "pano"
        case .video: "film"
        }
    }
}

/// The selected scene's beats, left to right.
struct BeatTimeline: View {
    @Environment(\.forgeTheme) private var theme
    let document: StudioDocument

    var body: some View {
        HStack(spacing: BrandMetric.space2) {
            ScrollView(.horizontal) {
                HStack(spacing: BrandMetric.space2) {
                    ForEach(Array((document.scene?.beats ?? []).enumerated()), id: \.element.id) { index, beat in
                        Button {
                            document.beatIndex = index
                        } label: {
                            chip(index: index, beat: beat)
                        }
                        .buttonStyle(.plain)
                    }
                }
                .padding(.horizontal, BrandMetric.space3)
            }
            VStack(spacing: 4) {
                Button("Add beat", systemImage: "plus") { document.addBeat() }
                HStack {
                    Button("Earlier", systemImage: "chevron.left") { document.moveBeat(by: -1) }
                        .labelStyle(.iconOnly)
                    Button("Later", systemImage: "chevron.right") { document.moveBeat(by: 1) }
                        .labelStyle(.iconOnly)
                    Button("Delete beat", systemImage: "trash") { document.removeBeat() }
                        .labelStyle(.iconOnly)
                }
            }
            .padding(.trailing, BrandMetric.space3)
        }
        .padding(.vertical, BrandMetric.space2)
        .background(theme.surface)
    }

    private func chip(index: Int, beat: StudioBeat) -> some View {
        let selected = index == document.beatIndex
        return VStack(alignment: .leading, spacing: 4) {
            Text("Beat \(index + 1)").font(BrandFont.caption.weight(.semibold))
            HStack(spacing: 4) {
                if let kind = beat.interaction?.type {
                    Image(systemName: interactionIcon(kind))
                }
                if beat.narration != nil { Image(systemName: "waveform") }
                if beat.camera != nil { Image(systemName: "camera.viewfinder") }
                if beat.reveal != nil { Image(systemName: "eye") }
            }
            .font(.caption)
        }
        .foregroundStyle(selected ? Color.white : theme.ink)
        .padding(BrandMetric.space2)
        .frame(width: 96, height: 56, alignment: .topLeading)
        .background(selected ? theme.ember : theme.cream, in: RoundedRectangle(cornerRadius: BrandMetric.radiusSm))
        .overlay(RoundedRectangle(cornerRadius: BrandMetric.radiusSm).stroke(theme.line))
    }
}

func interactionIcon(_ kind: Interaction.Kind) -> String {
    switch kind {
    case .hunt: "scope"
    case .sequence: "list.number"
    case .inspect: "magnifyingglass"
    case .vote: "hand.raised"
    }
}
