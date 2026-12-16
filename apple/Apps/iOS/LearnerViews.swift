import SwiftUI
import ForgeBrand
import ForgeAPI
import ForgeCore
import ForgeLive
import ForgeStage
import VisionKit

/// Join a class: enter or scan the code on the big screen, then follow it.
struct JoinClassView: View {
    @Environment(\.forgeTheme) private var theme
    @Environment(AppModel.self) private var app
    let me: Me
    /// A join link the app was opened with (a scanned QR code from the Camera app).
    @Binding var pendingLink: URL?

    @State private var code = ""
    @State private var scanning = false
    @State private var joining = false
    @State private var error: String?
    /// The class being followed lives on the app model, not in this view: on an iPad the
    /// layout switches between sidebar and tab bar as Split View is resized, which
    /// rebuilds this view, and that must never drop someone out of a live class.
    private var session: LiveSession? { app.liveSession }

    var body: some View {
        NavigationStack {
            Group {
                if let session {
                    FollowView(session: session) { leave() }
                } else {
                    joinForm
                }
            }
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    Menu {
                        Text(me.tenant?.name ?? "")
                        Button("Sign out") {
                            leave()
                            Task { await app.signOut() }
                        }
                    } label: {
                        Label(me.member.displayName ?? "Account", systemImage: "person.crop.circle")
                    }
                }
            }
        }
        .onChange(of: pendingLink, initial: true) { _, link in
            guard let link else { return }
            pendingLink = nil
            join(link.absoluteString)
        }
    }

    private var joinForm: some View {
        VStack(spacing: 24) {
            Spacer()
            BrandLockup(height: 40)
            Text("Join your class").font(BrandFont.pageTitle).foregroundStyle(theme.ink)
            Text("Type the code on the big screen, or scan its QR code.")
                .font(BrandFont.body)
                .foregroundStyle(theme.ink2)
                .multilineTextAlignment(.center)
            TextField("ABC 123", text: $code)
                .font(.system(size: 34, weight: .bold, design: .monospaced))
                .multilineTextAlignment(.center)
                .textInputAutocapitalization(.characters)
                .autocorrectionDisabled()
                .padding()
                .background(theme.surface, in: RoundedRectangle(cornerRadius: BrandMetric.radiusMd))
                .overlay(RoundedRectangle(cornerRadius: BrandMetric.radiusMd).stroke(theme.line, lineWidth: 1))
                .frame(maxWidth: 320)
                .onSubmit { join(code) }
            HStack(spacing: 16) {
                Button("Join") { join(code) }
                    .buttonStyle(.forgePrimary)
                    .disabled(joining || code.filter { $0.isLetter || $0.isNumber }.count < 6)
                if QRScanner.isAvailable {
                    Button { scanning = true } label: { Label("Scan", systemImage: "qrcode.viewfinder") }
                        .buttonStyle(.forgeSecondary)
                }
            }
            .controlSize(.large)
            if joining { ProgressView() }
            if let error { Text(error).font(BrandFont.small).foregroundStyle(theme.danger).multilineTextAlignment(.center) }
            Spacer()
        }
        .padding(32)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(theme.cream.ignoresSafeArea())
        .sheet(isPresented: $scanning) {
            QRScanner { text in
                scanning = false
                join(text)
            }
            .ignoresSafeArea()
        }
    }

    private func join(_ text: String) {
        guard let link = JoinLink.parse(text) else {
            error = "That isn't a Forge Immersive join code."
            return
        }
        if let tenant = link.tenant, let mine = me.tenant?.id, tenant != mine {
            error = "That code is for another organization's class."
            return
        }
        joining = true
        error = nil
        Task {
            defer { joining = false }
            do {
                let answer = try await app.live.join(code: link.code)
                let live = LiveSession(sessionId: answer.sessionId, api: app.live)
                await live.start()
                if let problem = live.error {
                    error = problem
                } else {
                    code = ""
                    app.liveSession = live
                }
            } catch {
                self.error = error.localizedDescription
            }
        }
    }

    private func leave() {
        app.leaveClass()
    }
}

/// Following a live class on a device. In `follow` mode the device shows the
/// presenter's beat; in `free` mode the learner steps through the lesson on their own;
/// in `eyesUp` the screen dims and points at the big screen.
struct FollowView: View {
    @Environment(\.forgeTheme) private var theme
    let session: LiveSession
    let onLeave: () -> Void

    /// Free mode only: where this learner is.
    @State private var own: (scene: String, beat: Int)?
    /// Hunts: this device's taps on the scene, until sent.
    @State private var taps: [Tap] = []

    var body: some View {
        if let game = session.state?.game, game.isPlaying, !session.ended {
            CrewGamePlayView(session: session, game: game)
                .frame(maxWidth: 640)
                .frame(maxWidth: .infinity)
                .navigationTitle(game.title)
                .navigationBarTitleDisplayMode(.inline)
                .toolbar { ToolbarItem(placement: .topBarLeading) { Button("Leave", action: onLeave) } }
        } else if let board = session.state?.board, board.isPlaying, let clue = board.clue, !session.ended {
            BoardClueView(session: session, board: board, clue: clue)
                .frame(maxWidth: 640)
                .frame(maxWidth: .infinity)
                .navigationTitle(board.title)
                .navigationBarTitleDisplayMode(.inline)
                .toolbar { ToolbarItem(placement: .topBarLeading) { Button("Leave", action: onLeave) } }
        } else {
            lesson
        }
    }

    /// Whether the activity (or a revealed answer) has something to show beside the scene.
    private var panelShown: Bool {
        guard mode == .follow, !session.ended, let plan = session.plan else { return false }
        return plan.interaction != nil || plan.reveal.flatMap { session.revealedAnswers[$0] } != nil
    }

    /// Answering is for the beat the class is on, so only when following.
    private var huntOpen: Bool {
        mode == .follow && session.plan?.interaction?.type == .hunt && session.currentAnswer == nil
    }

    private func addTap(_ tap: Tap) {
        if taps.count < 60 { taps.append(tap) }
    }

    private var lesson: some View {
        VStack(spacing: 0) {
            header
            // Stacked on a phone; side by side on an unfolded iPhone Duo or an iPad;
            // either side of the fold when half open. Taps and answers survive a fold.
            AdaptiveStage(hasPanel: panelShown) {
                ZStack {
                    if let plan = shownPlan {
                        StageView(
                            plan: plan,
                            audience: .device,
                            marks: huntOpen ? taps : [],
                            onTap: huntOpen ? { @MainActor @Sendable tap in addTap(tap) } : nil
                        )
                        .padding(8)
                    } else if session.ended {
                        message("Class ended", "Thanks for taking part.", "checkmark.circle")
                    } else if session.pointer == nil {
                        message("You're in", "The presenter hasn't started a lesson in this class.", "person.3")
                    } else {
                        ProgressView("Getting the lesson…")
                    }
                    if mode == .eyesUp && !session.ended {
                        eyesUp
                    }
                }
            } panel: {
                if mode == .follow, !session.ended, let plan = session.plan {
                    if let interaction = plan.interaction {
                        InteractionPanel(session: session, plan: plan, interaction: interaction, taps: $taps)
                            .padding(.bottom, 8)
                    } else if let revealed = plan.reveal, let mine = session.revealedAnswers[revealed] {
                        RevealCard(answer: mine).padding(.bottom, 8)
                    }
                }
            }
            if mode == .free && !session.ended { freeControls }
        }
        .background(theme.cream.ignoresSafeArea())
        .navigationTitle(session.state?.title ?? "Class")
        .navigationBarTitleDisplayMode(.inline)
        .toolbar {
            ToolbarItem(placement: .topBarLeading) {
                Button("Leave", action: onLeave)
            }
            ToolbarItem(placement: .topBarTrailing) {
                ZoomButton(session: session)
            }
        }
        .onChange(of: mode) { _, next in
            if next != .free { own = nil }
        }
        .animation(.easeInOut(duration: 0.35), value: mode)
    }

    private var mode: FollowMode { session.pointer?.followMode ?? .follow }

    private var shownPlan: BeatPlan? {
        if mode == .free, let own { return session.previewPlan(scene: own.scene, beat: own.beat) }
        return session.plan
    }

    private var header: some View {
        HStack {
            if let plan = shownPlan {
                Text(plan.sceneTitle).font(BrandFont.bodyMedium.weight(.semibold)).foregroundStyle(theme.ink)
                Text("\(plan.beatIndex + 1) / \(plan.beatCount)").font(BrandFont.small).foregroundStyle(theme.muted)
            }
            Spacer()
            Label(session.streaming ? "Live" : "Reconnecting", systemImage: session.streaming ? "dot.radiowaves.left.and.right" : "wifi.exclamationmark")
                .font(.caption)
                .foregroundStyle(session.streaming ? theme.success : theme.warning)
        }
        .padding(.horizontal)
        .padding(.vertical, 8)
    }

    private var freeControls: some View {
        HStack {
            Button { step(back: true) } label: { Label("Back", systemImage: "chevron.left") }
            Spacer()
            Button("Back to the class") { own = nil }
                .disabled(own == nil)
            Spacer()
            Button { step(back: false) } label: { Label("Next", systemImage: "chevron.right") }
        }
        .padding()
        .background(.bar)
    }

    private func step(back: Bool) {
        guard let outline = session.outline, let pointer = session.pointer else { return }
        let from = own ?? (scene: pointer.sceneId, beat: pointer.beatIndex)
        let to = back ? outline.before(scene: from.scene, beat: from.beat) : outline.after(scene: from.scene, beat: from.beat)
        if let to { own = to }
    }

    private var eyesUp: some View {
        ZStack {
            Rectangle().fill(.ultraThinMaterial)
            theme.charcoal.opacity(0.8)
            VStack(spacing: 14) {
                Image(systemName: "arrow.up.circle").font(.system(size: 64)).foregroundStyle(theme.amber)
                Text("Eyes on the big screen").font(.largeTitle.bold())
            }
            .foregroundStyle(.white)
        }
        .transition(.opacity)
    }

    private func message(_ title: String, _ detail: String, _ symbol: String) -> some View {
        VStack(spacing: 12) {
            Image(systemName: symbol).font(.system(size: 48)).foregroundStyle(theme.ember)
            Text(title).font(BrandFont.pageTitle).foregroundStyle(theme.ink)
            Text(detail).font(BrandFont.body).foregroundStyle(theme.ink2).multilineTextAlignment(.center)
        }
        .padding()
    }
}

/// The camera QR scanner (VisionKit). Not available in the simulator or on devices
/// without a camera, where only typing the code is offered.
@MainActor
struct QRScanner: UIViewControllerRepresentable {
    let found: (String) -> Void

    static var isAvailable: Bool {
        DataScannerViewController.isSupported && DataScannerViewController.isAvailable
    }

    func makeUIViewController(context: Context) -> DataScannerViewController {
        let scanner = DataScannerViewController(
            recognizedDataTypes: [.barcode(symbologies: [.qr])],
            qualityLevel: .balanced,
            recognizesMultipleItems: false,
            isHighFrameRateTrackingEnabled: false,
            isHighlightingEnabled: true
        )
        scanner.delegate = context.coordinator
        return scanner
    }

    func updateUIViewController(_ scanner: DataScannerViewController, context: Context) {
        if !scanner.isScanning {
            try? scanner.startScanning()
        }
    }

    func makeCoordinator() -> Coordinator { Coordinator(found: found) }

    @MainActor
    final class Coordinator: NSObject, DataScannerViewControllerDelegate {
        let found: (String) -> Void
        private var done = false

        init(found: @escaping (String) -> Void) {
            self.found = found
        }

        func dataScanner(_ dataScanner: DataScannerViewController, didAdd addedItems: [RecognizedItem], allItems: [RecognizedItem]) {
            guard !done else { return }
            for item in addedItems {
                if case .barcode(let code) = item, let text = code.payloadStringValue {
                    done = true
                    dataScanner.stopScanning()
                    found(text)
                    return
                }
            }
        }
    }
}
