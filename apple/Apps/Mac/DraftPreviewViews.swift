import SwiftUI
import ForgeBrand
import ForgeCore
import ForgeLive
import ForgeStage

/// Draft preview: watch a Forge Immersive draft change as Claude (or another author)
/// edits it. Reloads every two seconds; your place in the lesson is kept.
enum DraftPreviewWindow {
    static let id = "draft-preview"
    static let title = "Draft preview"
}

struct DraftPreviewRoot: View {
    @Environment(AppModel.self) private var app
    @State private var drafts: [DraftLesson] = []
    @State private var selection: String?
    @State private var preview: DraftPreview?
    @State private var error: String?

    var body: some View {
        NavigationSplitView {
            List(drafts, selection: $selection) { item in
                VStack(alignment: .leading, spacing: 2) {
                    Text(item.title)
                    Text(subtitle(item)).font(.caption).foregroundStyle(.secondary)
                }
                .tag(item.id)
            }
            .navigationSplitViewColumnWidth(min: 220, ideal: 260)
            .toolbar {
                Button("Refresh", systemImage: "arrow.clockwise") { Task { await load() } }
            }
            .overlay {
                if drafts.isEmpty {
                    Text("No Forge Immersive drafts yet. Ask Claude to build one with the Forge connector.")
                        .multilineTextAlignment(.center)
                        .foregroundStyle(.secondary)
                        .padding()
                }
            }
        } detail: {
            if let preview {
                DraftPreviewDetail(preview: preview)
            } else {
                Text(error ?? "Pick a lesson to preview its draft.").foregroundStyle(.secondary)
            }
        }
        .task { await load() }
        .onChange(of: selection) { _, lessonId in
            preview?.stop()
            preview = nil
            guard let lessonId else { return }
            let next = DraftPreview(lessonId: lessonId, api: app.live)
            preview = next
            Task { await next.start() }
        }
        .onDisappear { preview?.stop() }
    }

    private func subtitle(_ item: DraftLesson) -> String {
        let published = item.publishedVersion.map { "published v\($0)" } ?? "not published"
        return "\(item.courseTitle) · revision \(item.revision) · \(published)"
    }

    private func load() async {
        do {
            drafts = try await app.live.drafts()
            error = nil
        } catch {
            self.error = error.localizedDescription
        }
    }
}

struct DraftPreviewDetail: View {
    @Environment(\.forgeTheme) private var theme
    let preview: DraftPreview

    var body: some View {
        HSplitView {
            VStack(alignment: .leading, spacing: 10) {
                header
                ZStack {
                    theme.darkBg
                    if let plan = preview.plan {
                        StageView(plan: plan, audience: .presenterPreview)
                    } else {
                        ProgressView()
                    }
                }
                .aspectRatio(16 / 9, contentMode: .fit)
                .clipShape(RoundedRectangle(cornerRadius: 8))
                HStack {
                    Button("Previous", systemImage: "chevron.left") { preview.previous() }
                        .keyboardShortcut(.leftArrow, modifiers: [])
                    Button("Next", systemImage: "chevron.right") { preview.next() }
                        .keyboardShortcut(.rightArrow, modifiers: [])
                    Spacer()
                    if let scene = preview.scene {
                        Text("\(scene) · beat \(preview.beat + 1)").font(.caption.monospaced())
                    }
                }
                if let error = preview.error {
                    Text(error).font(BrandFont.small).foregroundStyle(theme.danger)
                }
                issues
            }
            .padding(16)
            .frame(minWidth: 560)
            scenes
                .frame(minWidth: 220, idealWidth: 260, maxWidth: 360)
        }
    }

    private var header: some View {
        HStack {
            if let draft = preview.draft {
                Text("Revision \(draft.revision)").font(.headline)
                Text(draft.publishedVersion.map { "Published: version \($0)" } ?? "Not published yet")
                    .foregroundStyle(.secondary)
            }
            Spacer()
            if let changedAt = preview.changedAt {
                // Re-evaluates every second so "just now" ages.
                TimelineView(.periodic(from: .now, by: 1)) { context in
                    let recent = context.date.timeIntervalSince(changedAt) < 8
                    Label(
                        "Updated " + changedAt.formatted(.relative(presentation: .named)),
                        systemImage: "sparkles"
                    )
                    .font(.caption)
                    .foregroundStyle(recent ? theme.ember : theme.muted)
                }
            }
        }
    }

    @ViewBuilder private var issues: some View {
        if let draft = preview.draft, !draft.issues.isEmpty {
            VStack(alignment: .leading, spacing: 4) {
                Text("Fix before publishing").font(.headline)
                ForEach(draft.issues, id: \.self) { issue in
                    Label(issue, systemImage: "exclamationmark.triangle").foregroundStyle(theme.warning)
                }
            }
        }
    }

    private var scenes: some View {
        List {
            ForEach(preview.outline?.scenes ?? []) { scene in
                Section(scene.title.isEmpty ? scene.id : scene.title) {
                    ForEach(0 ..< scene.beatCount, id: \.self) { index in
                        Button {
                            preview.show(scene: scene.id, beat: index)
                        } label: {
                            HStack {
                                Text("Beat \(index + 1)")
                                if scene.hidden == true { Text("hidden").font(.caption).foregroundStyle(.secondary) }
                                Spacer()
                                if preview.scene == scene.id && preview.beat == index {
                                    Image(systemName: "play.fill").foregroundStyle(Color.accentColor)
                                }
                            }
                        }
                        .buttonStyle(.plain)
                    }
                }
            }
        }
    }
}
