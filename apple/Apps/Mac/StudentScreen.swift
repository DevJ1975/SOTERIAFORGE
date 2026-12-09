import AppKit
import SwiftUI
import ForgeBrand
import ForgeCore
import ForgeLive
import ForgeStage

enum StudentScreen {
    static let windowId = "student-view"
    static let title = "Forge Immersive: student view"
}

/// The student view: what the TV or projector shows over HDMI or AirPlay. It never
/// shows answers before the reveal, presenter notes, or anyone's name.
struct StudentScreenView: View {
    @Environment(PresenterModel.self) private var presenter
    @Environment(\.forgeTheme) private var theme
    let tenant: String?

    var body: some View {
        ZStack {
            theme.darkBg
            if let game = presenter.game, let session = presenter.session {
                CrewGameScreen(game: game, serverNow: { session.serverNow() })
            } else if let board = presenter.board, presenter.boardOnScreen, let session = presenter.session {
                BoardScreen(board: board, showGrid: presenter.showBoardGrid, serverNow: { session.serverNow() })
            } else if let plan = presenter.bigScreenPlan {
                StageView(plan: plan, audience: .bigScreen)
                if let results = presenter.bigScreenResults, !presenter.frozen {
                    ResultsView(results: results, large: true)
                        .frame(maxWidth: 900)
                        .background(theme.charcoal.opacity(0.92), in: RoundedRectangle(cornerRadius: 24))
                        .overlay(RoundedRectangle(cornerRadius: 24).stroke(theme.ember.opacity(0.5), lineWidth: 2))
                        .transition(.opacity)
                }
            } else if presenter.session == nil {
                waiting("Start a class on the Mac to show it here.")
            } else if presenter.session?.ended == true {
                waiting("Class ended. Thanks, everyone.")
            } else {
                waiting("Getting the lesson ready…")
            }
            if presenter.showJoin, let code = presenter.session?.state?.joinCode {
                joinBanner(code)
            }
            if presenter.blackout {
                Color.black
            }
        }
        .ignoresSafeArea()
        .background(ExternalScreenPlacer())
        .animation(.easeInOut(duration: 0.4), value: presenter.blackout)
        .animation(.easeInOut(duration: 0.3), value: presenter.showJoin)
    }

    private func waiting(_ text: String) -> some View {
        VStack(spacing: 28) {
            BrandLockup(height: 120, onDark: true)
            Text(text).font(.system(size: 30, weight: .medium)).foregroundStyle(theme.darkText)
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .background(LinearGradient(colors: [theme.charcoal, theme.darkBg], startPoint: .top, endPoint: .bottom))
    }

    private func joinBanner(_ code: String) -> some View {
        VStack {
            Spacer()
            HStack(spacing: 28) {
                QRCodeView(text: JoinLink.url(code: code, tenant: tenant)?.absoluteString ?? code)
                    .padding(10)
                    .background(.white, in: RoundedRectangle(cornerRadius: 10))
                    .frame(width: 170, height: 170)
                VStack(alignment: .leading, spacing: 8) {
                    Text("Join on your iPad or iPhone").font(.system(size: 30, weight: .semibold))
                    Text("Open Forge Immersive and scan, or type").font(.title2).foregroundStyle(theme.darkText)
                    Text(spaced(code)).font(.system(size: 64, weight: .heavy, design: .monospaced)).foregroundStyle(theme.gold)
                }
                .foregroundStyle(.white)
            }
            .padding(28)
            .background(theme.charcoal.opacity(0.94), in: RoundedRectangle(cornerRadius: 22))
            .overlay(alignment: .top) {
                theme.emberGradient.frame(height: 4).clipShape(Capsule()).padding(.horizontal, 22)
            }
            .padding(.bottom, 48)
        }
        .transition(.move(edge: .bottom).combined(with: .opacity))
    }
}

/// Puts the student view on the external display (the HDMI or AirPlay screen) in full
/// screen, and moves it again when displays are connected or disconnected. With one
/// display it stays an ordinary window the presenter can drag.
struct ExternalScreenPlacer: NSViewRepresentable {
    func makeNSView(context: Context) -> PlacerView { PlacerView() }
    func updateNSView(_ nsView: PlacerView, context: Context) {}

    final class PlacerView: NSView {
        nonisolated(unsafe) private var observer: NSObjectProtocol?

        override func viewDidMoveToWindow() {
            super.viewDidMoveToWindow()
            guard let window else { return }
            window.title = StudentScreen.title
            window.collectionBehavior.insert(.fullScreenPrimary)
            place(window)
            if observer == nil {
                observer = NotificationCenter.default.addObserver(
                    forName: NSApplication.didChangeScreenParametersNotification,
                    object: nil,
                    queue: .main
                ) { [weak self] _ in
                    MainActor.assumeIsolated {
                        guard let self, let window = self.window else { return }
                        self.place(window)
                    }
                }
            }
        }

        private func place(_ window: NSWindow) {
            let screens = NSScreen.screens
            guard screens.count > 1 else { return }
            // The external screen: any screen other than the one with the menu bar.
            guard let external = screens.first(where: { $0 != NSScreen.main }) ?? screens.last else { return }
            if window.screen == external && window.styleMask.contains(.fullScreen) { return }
            if window.styleMask.contains(.fullScreen) { window.toggleFullScreen(nil) }
            window.setFrame(external.visibleFrame, display: true)
            Task { @MainActor [weak window] in
                try? await Task.sleep(nanoseconds: 400_000_000)
                guard let window, !window.styleMask.contains(.fullScreen) else { return }
                window.toggleFullScreen(nil)
            }
        }

        deinit {
            if let observer { NotificationCenter.default.removeObserver(observer) }
        }
    }
}
