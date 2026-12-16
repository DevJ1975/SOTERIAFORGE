import SwiftUI
import ForgeBrand
import ForgeStudio

/// Build a Hazard Board: categories across, clues down, each clue a question with 2 to 6
/// answers and one right one. Saves to the same boards Claude makes through the MCP.
struct BoardBuilder: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme
    let boardId: String?
    let changed: @MainActor () async -> Void

    @State private var board: HazardBoardDoc?
    @State private var selected: ClueRef?
    @State private var saving = false
    @State private var dirty = false
    @State private var message: String?
    @State private var confirmDelete = false

    struct ClueRef: Hashable {
        var category: Int
        var clue: Int
    }

    var body: some View {
        Group {
            if let board {
                editor(board)
            } else if let message {
                Text(message).foregroundStyle(theme.danger)
            } else {
                ProgressView()
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(theme.cream)
        .task { await load() }
    }

    private func editor(_ current: HazardBoardDoc) -> some View {
        HStack(spacing: 0) {
            VStack(alignment: .leading, spacing: BrandMetric.space4) {
                HStack {
                    TextField("Board title", text: binding(\.title))
                        .font(BrandFont.sectionTitle)
                        .textFieldStyle(.plain)
                    Spacer()
                    if dirty { Text("Unsaved").font(BrandFont.caption).foregroundStyle(theme.muted) }
                    Button("Save") { Task { await save() } }
                        .buttonStyle(.forgePrimary)
                        .keyboardShortcut("s")
                        .disabled(saving || !dirty)
                }
                if let message {
                    Text(message).font(BrandFont.small).foregroundStyle(current.problem == nil ? theme.success : theme.danger)
                }
                grid(current)
                HStack {
                    Button("Add category", systemImage: "plus") {
                        edit { $0.categories.append(HazardBoardDoc.Category(title: "New category", clues: (1...5).map { HazardBoardDoc.Clue(points: $0 * 100) })) }
                    }
                    .disabled(current.categories.count >= 6)
                    Spacer()
                    if current.id != nil {
                        Button("Delete board", systemImage: "trash", role: .destructive) { confirmDelete = true }
                    }
                }
            }
            .padding(BrandMetric.space6)
            Divider()
            clueEditor(current)
                .frame(width: 340)
                .background(theme.surface)
        }
        .confirmationDialog("Delete \(current.title)?", isPresented: $confirmDelete) {
            Button("Delete", role: .destructive) { Task { await delete() } }
        } message: {
            Text("Classes that already played it keep their scores.")
        }
    }

    /// The board as the TV shows it: charcoal tiles, ember headers, gold points.
    private func grid(_ current: HazardBoardDoc) -> some View {
        HStack(alignment: .top, spacing: BrandMetric.space2) {
            ForEach(Array(current.categories.enumerated()), id: \.offset) { c, category in
                VStack(spacing: BrandMetric.space2) {
                    TextField("Category", text: binding(\.categories[c].title))
                        .textFieldStyle(.plain)
                        .multilineTextAlignment(.center)
                        .font(BrandFont.bodyMedium.weight(.bold))
                        .foregroundStyle(.white)
                        .padding(BrandMetric.space2)
                        .frame(maxWidth: .infinity, minHeight: 52)
                        .background(theme.ember, in: RoundedRectangle(cornerRadius: BrandMetric.radiusSm))
                    ForEach(Array(category.clues.enumerated()), id: \.offset) { k, clue in
                        let ref = ClueRef(category: c, clue: k)
                        Button {
                            selected = ref
                        } label: {
                            Text("\(clue.points)")
                                .font(BrandFont.score(22))
                                .foregroundStyle(theme.gold)
                                .frame(maxWidth: .infinity, minHeight: 52)
                                .background(theme.charcoal, in: RoundedRectangle(cornerRadius: BrandMetric.radiusSm))
                                .overlay(
                                    RoundedRectangle(cornerRadius: BrandMetric.radiusSm)
                                        .stroke(selected == ref ? theme.flame : (clue.prompt.isEmpty ? theme.danger.opacity(0.6) : .clear), lineWidth: 2)
                                )
                        }
                        .buttonStyle(.plain)
                    }
                    HStack {
                        Button("Add clue", systemImage: "plus") {
                            edit { $0.categories[c].clues.append(HazardBoardDoc.Clue(points: (category.clues.count + 1) * 100)) }
                        }
                        .disabled(category.clues.count >= 5)
                        Button("Remove category", systemImage: "trash") {
                            selected = nil
                            edit { $0.categories.remove(at: c) }
                        }
                        .disabled(current.categories.count <= 1)
                    }
                    .labelStyle(.iconOnly)
                    .buttonStyle(.borderless)
                }
            }
        }
    }

    @ViewBuilder private func clueEditor(_ current: HazardBoardDoc) -> some View {
        if let ref = selected, current.categories.indices.contains(ref.category),
           current.categories[ref.category].clues.indices.contains(ref.clue) {
            let clue = current.categories[ref.category].clues[ref.clue]
            let path: WritableKeyPath<HazardBoardDoc, HazardBoardDoc.Clue> = \HazardBoardDoc.categories[ref.category].clues[ref.clue]
            ScrollView {
                VStack(alignment: .leading, spacing: BrandMetric.space3) {
                    Text("\(current.categories[ref.category].title) for \(clue.points)")
                        .font(BrandFont.sectionTitle)
                        .foregroundStyle(theme.ink)
                    Stepper("Points: \(clue.points)", value: binding(path.appending(path: \HazardBoardDoc.Clue.points)), in: 50...2000, step: 50)
                    TextField("Question", text: binding(path.appending(path: \HazardBoardDoc.Clue.prompt)), axis: .vertical)
                        .lineLimit(2...5)
                        .textFieldStyle(.roundedBorder)
                    Text("Answers: pick the right one").font(BrandFont.caption).foregroundStyle(theme.muted)
                    ForEach(clue.options.indices, id: \.self) { i in
                        HStack {
                            Button {
                                edit { $0[keyPath: path].correctIndex = i }
                            } label: {
                                Image(systemName: clue.correctIndex == i ? "checkmark.circle.fill" : "circle")
                                    .foregroundStyle(clue.correctIndex == i ? theme.success : theme.muted)
                            }
                            .buttonStyle(.borderless)
                            .help("The right answer")
                            TextField("Answer \(i + 1)", text: binding(path.appending(path: \HazardBoardDoc.Clue.options[i])))
                                .textFieldStyle(.roundedBorder)
                            Button("Remove", systemImage: "minus.circle") {
                                edit { board in
                                    board[keyPath: path].options.remove(at: i)
                                    let right = board[keyPath: path].correctIndex
                                    if right >= i && right > 0 { board[keyPath: path].correctIndex = right - 1 }
                                }
                            }
                            .labelStyle(.iconOnly)
                            .buttonStyle(.borderless)
                            .disabled(clue.options.count <= 2)
                        }
                    }
                    Button("Add answer", systemImage: "plus") { edit { $0[keyPath: path].options.append("") } }
                        .disabled(clue.options.count >= 6)
                    TextField("Why (shown at the reveal)", text: Binding(
                        get: { clue.explain ?? "" },
                        set: { text in edit { $0[keyPath: path].explain = text } }
                    ), axis: .vertical)
                    .lineLimit(2...4)
                    .textFieldStyle(.roundedBorder)
                    Button("Remove clue", systemImage: "trash", role: .destructive) {
                        selected = nil
                        edit { $0.categories[ref.category].clues.remove(at: ref.clue) }
                    }
                    .disabled(current.categories[ref.category].clues.count <= 1)
                }
                .padding(BrandMetric.space4)
            }
        } else {
            Text("Pick a tile to write its question and answers.")
                .font(BrandFont.body)
                .foregroundStyle(theme.ink2)
                .padding()
                .frame(maxWidth: .infinity, maxHeight: .infinity)
        }
    }

    private func binding<Value>(_ path: WritableKeyPath<HazardBoardDoc, Value>) -> Binding<Value> {
        Binding(
            get: { board![keyPath: path] },
            set: { value in edit { $0[keyPath: path] = value } }
        )
    }

    private func edit(_ update: (inout HazardBoardDoc) -> Void) {
        guard var next = board else { return }
        update(&next)
        board = next
        dirty = true
        message = nil
    }

    private func load() async {
        guard let boardId else {
            board = .blank()
            dirty = true
            return
        }
        do {
            board = try await app.studio.board(boardId)
        } catch {
            message = error.localizedDescription
        }
    }

    private func save() async {
        guard let current = board else { return }
        if let problem = current.problem {
            message = problem
            return
        }
        saving = true
        defer { saving = false }
        do {
            board = try await app.studio.save(current)
            dirty = false
            message = "Saved. Start it from a live class with Hazard Board."
            await changed()
        } catch {
            message = error.localizedDescription
        }
    }

    private func delete() async {
        guard let id = board?.id else { return }
        do {
            try await app.studio.deleteBoard(id)
            board = nil
            message = "Deleted."
            await changed()
        } catch {
            message = error.localizedDescription
        }
    }
}
