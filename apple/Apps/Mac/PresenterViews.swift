import SwiftUI
import ForgeBrand
import ForgeAPI
import ForgeCore
import ForgeLive
import ForgeStage

/// Signed in on the Mac: pick a classroom and a lesson, or reopen a live class.
struct PresenterRootView: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme
    @Environment(PresenterModel.self) private var presenter
    let me: Me

    var body: some View {
        Group {
            if let session = presenter.session {
                InstructorView(session: session, tenant: me.tenant?.id)
            } else {
                StartClassView()
            }
        }
        .toolbar {
            ToolbarItem(placement: .navigation) {
                BrandLockup(height: 22, showsProduct: false)
            }
            ToolbarItem(placement: .automatic) {
                Menu(me.member.displayName ?? me.member.email ?? "Account") {
                    Text(me.tenant?.name ?? "Platform")
                    Button("Sign out") {
                        presenter.leave()
                        Task { await app.signOut() }
                    }
                }
            }
        }
        .task { await presenter.load(app.live) }
    }
}

struct StartClassView: View {
    @Environment(AppModel.self) private var app
    @Environment(PresenterModel.self) private var presenter
    @Environment(\.openWindow) private var openWindow
    @Environment(\.forgeTheme) private var theme
    @State private var classroomId: String?
    @State private var lessonId: String?

    var body: some View {
        let classroom = presenter.classrooms.first { $0.id == classroomId }
        let lesson = presenter.lessons.first { $0.id == lessonId }
        VStack(alignment: .leading, spacing: 18) {
            HStack(spacing: BrandMetric.space4) {
                ForgeShield().frame(height: 48)
                VStack(alignment: .leading, spacing: 2) {
                    Text("Start a live class").font(BrandFont.pageTitle).foregroundStyle(theme.ink)
                    Text("Pick a classroom and a lesson. The lesson goes on the big screen; learners join on their phones.")
                        .font(BrandFont.body)
                        .foregroundStyle(theme.ink2)
                }
            }
            HStack(alignment: .top, spacing: 24) {
                VStack(alignment: .leading) {
                    Text("Classroom").font(BrandFont.sectionTitle).foregroundStyle(theme.ink)
                    List(presenter.classrooms, selection: $classroomId) { room in
                        VStack(alignment: .leading) {
                            Text(room.title)
                            if room.liveSessionId != nil {
                                Text("Live now").font(BrandFont.caption).foregroundStyle(theme.success)
                            } else if let cohort = room.cohortName {
                                Text(cohort).font(.caption).foregroundStyle(.secondary)
                            }
                        }
                        .tag(room.id)
                    }
                    .frame(minHeight: 220)
                }
                VStack(alignment: .leading) {
                    Text("Lesson").font(BrandFont.sectionTitle).foregroundStyle(theme.ink)
                    List(presenter.lessons, selection: $lessonId) { item in
                        VStack(alignment: .leading) {
                            Text(item.title)
                            Text("\(item.courseTitle) · version \(item.deckVersion)")
                                .font(.caption)
                                .foregroundStyle(.secondary)
                        }
                        .tag(item.id)
                    }
                    .frame(minHeight: 220)
                }
            }
            if presenter.lessons.isEmpty && !presenter.busy {
                Text("No lessons have a published deck yet. Publish one in the course builder, or load the demo with seed_immersive_demo.")
                    .foregroundStyle(.secondary)
            }
            HStack {
                if let live = classroom?.liveSessionId {
                    Button("Rejoin the live class") {
                        Task { await presenter.open(app.live, sessionId: live) }
                    }
                    .buttonStyle(.forgePrimary)
                } else {
                    Button("Start class") {
                        guard let classroom, let lesson else { return }
                        Task { await presenter.start(app.live, classroom: classroom, lesson: lesson) }
                    }
                    .buttonStyle(.forgePrimary)
                    .keyboardShortcut(.defaultAction)
                    .disabled(classroom == nil || lesson == nil || presenter.busy)
                }
                Button("Refresh") { Task { await presenter.load(app.live) } }
                    .buttonStyle(.forgeSecondary)
                Spacer()
                Button("Open studio", systemImage: "paintbrush.pointed") { openWindow(id: StudioWindow.id) }
                    .buttonStyle(.forgeSecondary)
                Button("Preview drafts", systemImage: "eye") { openWindow(id: DraftPreviewWindow.id) }
                    .buttonStyle(.forgeSecondary)
                    .help("Watch a Forge Immersive draft update as Claude builds it.")
            }
            if let error = presenter.error {
                Text(error).font(BrandFont.small).foregroundStyle(theme.danger)
            }
        }
        .padding(28)
        .background(theme.cream)
    }
}

/// The instructor view on the Mac: what the room sees, what comes next, the lesson,
/// notes and the controls. The student view (StudentScreenView) is the other window.
struct InstructorView: View {
    @Environment(PresenterModel.self) private var presenter
    @Environment(\.forgeTheme) private var theme
    @Environment(\.openWindow) private var openWindow
    let session: LiveSession
    let tenant: String?

    var body: some View {
        HSplitView {
            VStack(alignment: .leading, spacing: 12) {
                bigScreenPreview
                HStack(alignment: .top, spacing: 12) {
                    nextPreview
                    controls
                }
            }
            .padding(16)
            .frame(minWidth: 620)
            sidebar
                .frame(minWidth: 280, idealWidth: 320, maxWidth: 420)
        }
        .onAppear { openWindow(id: StudentScreen.windowId) }
    }

    private var bigScreenPreview: some View {
        VStack(alignment: .leading, spacing: 6) {
            HStack {
                Text("On the big screen").font(.headline)
                if presenter.blackout { tag("BLACK", .gray) }
                if presenter.frozen { tag("FROZEN", theme.amber) }
                Spacer()
                ZoomButton(session: session).controlSize(.small)
                Label(session.streaming ? "Live link" : "Polling", systemImage: session.streaming ? "dot.radiowaves.left.and.right" : "arrow.triangle.2.circlepath")
                    .font(.caption)
                    .foregroundStyle(session.streaming ? theme.success : theme.warning)
            }
            ZStack {
                if let plan = presenter.bigScreenPlan {
                    StageView(plan: plan, audience: .presenterPreview)
                } else {
                    theme.darkBg.overlay(Text(session.ended ? "Class ended" : "Loading the lesson…").foregroundStyle(.white))
                }
                if presenter.blackout {
                    Color.black.opacity(0.85).overlay(Text("Big screen is black").foregroundStyle(.white))
                }
            }
            .aspectRatio(16 / 9, contentMode: .fit)
            .clipShape(RoundedRectangle(cornerRadius: 12))
        }
    }

    @ViewBuilder private var nextPreview: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text("Next").font(.headline)
            if let pointer = session.pointer,
               let to = session.outline?.after(scene: pointer.sceneId, beat: pointer.beatIndex),
               let plan = session.previewPlan(scene: to.scene, beat: to.beat) {
                StageView(plan: plan, audience: .presenterPreview, showsCaptions: false)
                    .aspectRatio(16 / 9, contentMode: .fit)
                Text("\(plan.sceneTitle), beat \(plan.beatIndex + 1) of \(plan.beatCount)")
                    .font(.caption)
                    .foregroundStyle(.secondary)
            } else {
                RoundedRectangle(cornerRadius: 12).fill(.quaternary)
                    .aspectRatio(16 / 9, contentMode: .fit)
                    .overlay(Text("End of the lesson").foregroundStyle(.secondary))
            }
        }
        .frame(maxWidth: 300)
    }

    private var controls: some View {
        @Bindable var model = presenter
        return VStack(alignment: .leading, spacing: 10) {
            HStack {
                Button { Task { await presenter.previous() } } label: { Label("Back", systemImage: "chevron.left") }
                    .keyboardShortcut(.leftArrow, modifiers: [])
                Button { Task { await presenter.next() } } label: { Label("Next", systemImage: "chevron.right") }
                    .keyboardShortcut(.rightArrow, modifiers: [])
                    .buttonStyle(.borderedProminent)
            }
            // Clickers send Page Up / Page Down; Space also advances.
            HStack(spacing: 0) {
                Button("") { Task { await presenter.next() } }.keyboardShortcut(.pageDown, modifiers: [])
                Button("") { Task { await presenter.next() } }.keyboardShortcut(.space, modifiers: [])
                Button("") { Task { await presenter.previous() } }.keyboardShortcut(.pageUp, modifiers: [])
            }
            .frame(width: 0, height: 0)
            .opacity(0)
            .accessibilityHidden(true)
            Toggle("Black screen (B)", isOn: $model.blackout)
                .keyboardShortcut("b", modifiers: [])
            Toggle("Freeze big screen (F)", isOn: $model.frozen)
                .keyboardShortcut("f", modifiers: [])
            Toggle("Show join code (J)", isOn: $model.showJoin)
                .keyboardShortcut("j", modifiers: [])
            Toggle("Show answers on the big screen (R)", isOn: $model.showResults)
                .keyboardShortcut("r", modifiers: [])
            Picker("Devices", selection: $model.deviceMode) {
                Text("Follow me").tag(FollowMode.follow)
                Text("Explore").tag(FollowMode.free)
                Text("Eyes up").tag(FollowMode.eyesUp)
            }
            .pickerStyle(.segmented)
            HStack {
                Button("Student view window") { openWindow(id: StudentScreen.windowId) }
                Spacer()
                Button("End class", role: .destructive) { Task { await presenter.end() } }
                    .disabled(session.ended)
            }
            if let error = session.error ?? presenter.error {
                Text(error).font(BrandFont.caption).foregroundStyle(theme.danger)
            }
        }
        .toggleStyle(.switch)
    }

    private var sidebar: some View {
        List {
            if let results = session.results {
                Section("Answers") {
                    ResultsView(results: results)
                }
            }
            crewGameSection
            hazardBoardSection
            if let code = session.state?.joinCode {
                Section("Join") {
                    HStack(spacing: 12) {
                        QRCodeView(text: JoinLink.url(code: code, tenant: tenant)?.absoluteString ?? code)
                            .frame(width: 84, height: 84)
                        VStack(alignment: .leading) {
                            Text(spaced(code)).font(.system(size: 28, weight: .bold, design: .monospaced)).foregroundStyle(theme.ember)
                            Text("Scan or type in the Forge Immersive app").font(.caption).foregroundStyle(.secondary)
                        }
                    }
                }
            }
            if let outline = session.outline {
                Section("Lesson") {
                    ForEach(outline.playable) { scene in
                        DisclosureGroup(isExpanded: .constant(scene.id == session.pointer?.sceneId)) {
                            ForEach(0..<scene.beatCount, id: \.self) { beat in
                                Button {
                                    Task { await session.move(scene: scene.id, beat: beat) }
                                } label: {
                                    HStack {
                                        Text("Beat \(beat + 1)")
                                        Spacer()
                                        if scene.id == session.pointer?.sceneId && beat == session.pointer?.beatIndex {
                                            Image(systemName: "play.fill").foregroundStyle(.tint)
                                        }
                                    }
                                }
                                .buttonStyle(.plain)
                            }
                        } label: {
                            Button(scene.title) { Task { await session.move(scene: scene.id, beat: 0) } }
                                .buttonStyle(.plain)
                                .fontWeight(scene.id == session.pointer?.sceneId ? .bold : .regular)
                        }
                    }
                }
                if let current = session.pointer.flatMap({ outline.scene($0.sceneId) }), let notes = current.notes, !notes.isEmpty {
                    Section("Notes (only you see these)") {
                        Text(notes)
                    }
                }
            }
        }
    }

    @ViewBuilder private var hazardBoardSection: some View {
        @Bindable var model = presenter
        Section("Hazard Board") {
            if let board = presenter.board {
                Toggle("On the big screen", isOn: $model.boardOnScreen)
                BoardGridView(board: board) { category, index in
                    Task { await presenter.openClue(category, index) }
                }
                if let clue = board.clue {
                    ClueScreen(clue: clue, serverNow: { session.serverNow() }, showKey: true)
                    HStack {
                        Button("Reveal") { Task { await session.revealClue() } }
                            .disabled(clue.isRevealed)
                            .buttonStyle(.borderedProminent)
                        Button("Back to the board") { model.showBoardGrid = true }
                            .disabled(presenter.showBoardGrid)
                    }
                }
                Button("Finish the game") { Task { await session.finishBoard() } }
            } else if presenter.boards.isEmpty {
                Text("No boards yet. Ask Claude to make one, or load the demo board.")
                    .font(.caption)
                    .foregroundStyle(.secondary)
            } else {
                ForEach(presenter.boards) { item in
                    Button {
                        Task { await presenter.startBoard(item.id) }
                    } label: {
                        Label("Play \(item.title)", systemImage: "square.grid.3x3.fill")
                    }
                    .disabled(session.ended)
                }
            }
        }
    }

    /// Crew games: start one, run its rounds, finish it. The big screen follows.
    @ViewBuilder private var crewGameSection: some View {
        Section("Crew games") {
            if let game = presenter.game {
                Text("\(game.kind.title): \(game.title)").font(BrandFont.bodyMedium)
                switch game.kind {
                case .hazardBingo:
                    let called = game.bingo?.called.count ?? 0
                    Text("\(called) of \(game.rounds) hazards called").font(.caption).foregroundStyle(.secondary)
                    if let last = game.bingo?.called.last { Text("Last call: \(last.text)") }
                    Button("Call the next hazard") { Task { await session.nextRound() } }
                        .buttonStyle(.borderedProminent)
                        .disabled(game.isLastRound)
                    if let names = game.bingo?.winnerNames, !names.isEmpty {
                        Text("Bingo (only you see names): " + names.prefix(5).joined(separator: ", "))
                            .font(.caption)
                    }
                case .twoSafeOneNot, .tugOfWar:
                    if let round = game.roundState {
                        Text("Round \(round.index + 1) of \(game.rounds): \(round.answered) answered")
                            .font(.caption)
                            .foregroundStyle(.secondary)
                        if let right = round.options.first(where: { $0.id == round.correct }) {
                            Text((game.kind == .twoSafeOneNot ? "Unsafe: " : "Answer: ") + right.text).font(.caption)
                        }
                    }
                    HStack {
                        Button("Reveal") { Task { await session.revealRound() } }
                            .disabled(game.roundState == nil || game.revealed)
                        Button(game.roundState == nil ? "First round" : "Next round") {
                            Task { await session.nextRound(seconds: game.kind == .tugOfWar ? 15 : 20) }
                        }
                        .buttonStyle(.borderedProminent)
                        .disabled(game.isLastRound || (game.roundState != nil && !game.revealed))
                    }
                }
                Button("Finish the game") { Task { await session.finishGame() } }
            } else if presenter.gameSets.isEmpty && presenter.boards.isEmpty {
                Text("No crew games yet. Build one in Forge Studio or ask Claude.")
                    .font(.caption)
                    .foregroundStyle(.secondary)
            } else {
                ForEach(presenter.gameSets) { item in
                    Button {
                        Task { await session.startGame(gameSet: item.id) }
                    } label: {
                        Label("\(item.kind.title): \(item.title)", systemImage: gameIcon(item.kind))
                    }
                    .disabled(session.ended)
                }
                if !presenter.boards.isEmpty {
                    Menu("Tug-of-War from a Hazard Board") {
                        ForEach(presenter.boards) { item in
                            Button(item.title) { Task { await session.startGame(board: item.id) } }
                        }
                    }
                    .disabled(session.ended)
                }
            }
        }
    }

    private func tag(_ text: String, _ color: Color) -> some View {
        Text(text).font(.caption.bold()).padding(.horizontal, 6).padding(.vertical, 2)
            .background(color.opacity(0.3), in: Capsule())
    }
}

func spaced(_ code: String) -> String {
    code.count == 6 ? "\(code.prefix(3)) \(code.suffix(3))" : code
}

func gameIcon(_ kind: CrewGameState.Kind) -> String {
    switch kind {
    case .hazardBingo: "square.grid.4x3.fill"
    case .twoSafeOneNot: "exclamationmark.triangle"
    case .tugOfWar: "arrow.left.and.right"
    }
}
