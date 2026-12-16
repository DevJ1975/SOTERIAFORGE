import SwiftUI
import WebKit
import AVFoundation
import ForgeBrand
import ForgeLearn

/// A SCORM, cmi5 or Unity lesson in the app. The content runs on its own origin in a web
/// view, as it does on the web; progress is saved by the server, never on the device.
///
/// Unity games are WebGL builds, so they run in WebKit here exactly as they do in Safari:
/// if a game plays in Safari on the same iPad, it plays here. What the app adds is what a
/// browser tab would give for free: sound that plays with the silent switch on, the
/// game's full-screen button, no page bounce under a drag, and a way back when iOS stops
/// a game that used too much memory (the page would otherwise just go blank).
struct PackagePlayerView: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme
    @Environment(\.dismiss) private var dismiss
    let lesson: CourseOutline.LessonSummary
    let kind: PackageKind
    /// "daily" when opened from the Arcade's daily challenge.
    var challenge: String? = nil

    @State private var content: WebContent?
    @State private var status = "Opening the lesson…"
    @State private var error: String?
    @State private var auSession: String?
    /// Set when the web content stopped: iOS ended it (memory) or the page didn't load.
    @State private var stopped: String?
    /// Bumped by "Try again" so the web view is built afresh with a new launch.
    @State private var attempt = 0
    /// The Report a problem sheet is up.
    @State private var reporting = false

    var body: some View {
        NavigationStack {
            Group {
                if let stopped {
                    ContentUnavailableView {
                        Label("The lesson stopped", systemImage: "exclamationmark.triangle")
                    } description: {
                        Text(stopped)
                    } actions: {
                        Button("Try again") { Task { await relaunch() } }
                            .buttonStyle(.borderedProminent)
                            .tint(theme.ember)
                    }
                } else if let content {
                    PackageWebView(
                        content: content,
                        // Personal device: keep the game's downloaded files between runs, so
                        // a 50 MB simulator isn't fetched again every time. A shared iPad keeps
                        // nothing, so one person's lesson state never meets the next person's.
                        keepsFiles: app.deviceTenant == nil && kind != .scorm,
                        onCommit: commit,
                        onStop: { stopped = $0 }
                    )
                    .id(attempt)
                    .ignoresSafeArea(edges: .bottom)
                } else if let error {
                    ContentUnavailableView("Can't open this lesson", systemImage: "exclamationmark.triangle", description: Text(error))
                } else {
                    ProgressView(status)
                }
            }
            .navigationTitle(lesson.title)
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Done") { Task { await close() } }
                }
                // Report a problem with the sim or package. The server adds the
                // learner's latest run of it (and the sim's build version, once sims
                // report one), so support can find the exact session.
                ToolbarItem(placement: .primaryAction) {
                    Button { reporting = true } label: {
                        Label("Report a problem", systemImage: "flag")
                    }
                }
                if content != nil, kind == .scorm {
                    ToolbarItem(placement: .status) {
                        Text(status).font(BrandFont.caption).foregroundStyle(theme.muted)
                    }
                }
            }
        }
        .sheet(isPresented: $reporting) {
            ReportProblemSheet(lessonId: lesson.id, lessonTitle: lesson.title)
        }
        .task { await open() }
    }

    private func open() async {
        // The launch intro leaves the audio session "ambient", which the silent switch
        // mutes. Games and SCORM narration are part of the lesson, so play them like a
        // video does: through the speaker even with the switch on.
        try? AVAudioSession.sharedInstance().setCategory(.playback, mode: .default)
        try? AVAudioSession.sharedInstance().setActive(true)
        do {
            switch kind {
            case .scorm:
                let launch = try await app.learn.scormLaunch(lesson.id)
                guard let url = URL(string: launch.url), let host = launch.nativeOrigin.flatMap(URL.init(string:)) else {
                    throw URLError(.badURL)
                }
                content = .scorm(launch: launch, url: url, hostOrigin: host)
                status = "Progress is saved online."
            case .cmi5, .unity:
                let launch = try await app.learn.cmi5Launch(lesson.id, challenge: challenge)
                guard let url = launch.launchURL else { throw URLError(.badURL) }
                auSession = launch.id
                content = .direct(url)
            }
        } catch {
            self.error = isOffline(error)
                ? "This lesson needs a connection."
                : "Ask your training admin to check this lesson."
        }
    }

    /// After the web content stopped: a fresh launch (a cmi5 session can't be resumed by
    /// reloading the old URL once its token was used) in a new web view.
    private func relaunch() async {
        content = nil
        stopped = nil
        error = nil
        attempt += 1
        await open()
    }

    /// One SCORM save. The player keeps it until the ack, and resends it if needed.
    private func commit(_ launchId: String, _ sequence: Int, _ cmi: Data) async -> Bool {
        status = "Saving…"
        do {
            let result = try await app.learn.scormCommit(launchId, sequence: sequence, cmiJSON: cmi)
            status = result.completion?.completed == true ? "Lesson complete. Progress saved." : "Progress saved."
            return true
        } catch {
            status = "Progress not saved yet. Check your connection."
            return false
        }
    }

    private func close() async {
        if let auSession, let session = try? await app.learn.cmi5Session(auSession), session.completed {
            status = "Lesson complete."
        }
        dismiss()
    }
}

enum WebContent: Equatable {
    /// The SCORM player, framed by a page the app serves under `hostOrigin`.
    case scorm(launch: ScormLaunch, url: URL, hostOrigin: URL)
    /// cmi5 / Unity: the AU itself.
    case direct(URL)
}

struct PackageWebView: UIViewRepresentable {
    let content: WebContent
    /// Keep downloaded files (Unity's data cache) between runs. Off on shared iPads.
    var keepsFiles = false
    let onCommit: @MainActor (String, Int, Data) async -> Bool
    /// The content stopped and can't carry on: the message to show instead.
    var onStop: @MainActor (String) -> Void = { _ in }

    func makeCoordinator() -> Coordinator { Coordinator(onCommit: onCommit, onStop: onStop) }

    func makeUIView(context: Context) -> WKWebView {
        let config = WKWebViewConfiguration()
        config.allowsInlineMediaPlayback = true
        config.mediaTypesRequiringUserActionForPlayback = []
        // Unity's full-screen button (requestFullscreen on the canvas). iPadOS honors it;
        // an iPhone only allows video full screen, and the game already fills the sheet.
        config.preferences.isElementFullscreenEnabled = true
        config.websiteDataStore = keepsFiles ? .default() : .nonPersistent()
        config.userContentController.add(context.coordinator, name: "forge")
        if case .direct = content {
            // iPadOS browses as a Mac by default, and Unity's page template then draws the
            // game as a fixed 960x600 box with a footer. As a tablet the template fills the
            // window and the game turns on its touch controls, which is what an iPad needs.
            config.defaultWebpagePreferences.preferredContentMode = .mobile
            // A press-and-hold in a game is a control, not a request for the text
            // magnifier or the "Save image" menu.
            config.userContentController.addUserScript(WKUserScript(
                source: """
                const s = document.createElement('style');
                s.textContent = 'html,body,canvas{-webkit-user-select:none;user-select:none;-webkit-touch-callout:none}';
                document.documentElement.appendChild(s);
                """,
                injectionTime: .atDocumentEnd,
                forMainFrameOnly: true
            ))
        }
        let view = WKWebView(frame: .zero, configuration: config)
        view.navigationDelegate = context.coordinator
        view.uiDelegate = context.coordinator
        #if DEBUG
        // Safari > Develop on a Mac can inspect a lesson in a debug build.
        view.isInspectable = true
        #endif
        context.coordinator.webView = view
        switch content {
        case .scorm(let launch, let url, let host):
            context.coordinator.launchId = launch.id
            view.loadHTMLString(Self.hostPage(launch: launch, url: url), baseURL: host)
        case .direct(let url):
            // A game is a fixed stage: dragging the joystick mustn't scroll or bounce the page.
            view.scrollView.isScrollEnabled = false
            view.scrollView.bounces = false
            view.scrollView.contentInsetAdjustmentBehavior = .never
            view.load(URLRequest(url: url))
        }
        return view
    }

    func updateUIView(_ view: WKWebView, context: Context) {}

    static func dismantleUIView(_ view: WKWebView, coordinator: Coordinator) {
        view.configuration.userContentController.removeScriptMessageHandler(forName: "forge")
    }

    /// The page the SCORM player sees as its parent: it answers `ready` with `connect`
    /// and hands each commit to the app, which acks once the server has it.
    static func hostPage(launch: ScormLaunch, url: URL) -> String {
        func js(_ text: String) -> String {
            let data = (try? JSONEncoder().encode(text)) ?? Data("\"\"".utf8)
            return String(decoding: data, as: UTF8.self).replacingOccurrences(of: "</", with: "<\\/")
        }
        return """
        <!doctype html><html><head><meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <style>html,body,iframe{margin:0;border:0;width:100%;height:100%;background:#16181C}</style>
        </head><body><iframe id="f" allow="fullscreen; autoplay"></iframe><script>
        const content = \(js(launch.origin)), launchId = \(js(launch.id));
        const f = document.getElementById("f");
        f.src = \(js(url.absoluteString));
        window.addEventListener("message", (e) => {
          if (e.origin !== content || e.source !== f.contentWindow) return;
          const d = e.data;
          if (!d || d.launchId !== launchId) return;
          if (d.type === "forge.scorm.ready") {
            f.contentWindow.postMessage({ type: "forge.scorm.connect", launchId }, content);
          } else if (d.type === "forge.scorm.commit") {
            window.webkit.messageHandlers.forge.postMessage(JSON.stringify({ sequence: d.sequence, cmi: d.cmi }));
          }
        });
        window.forgeReply = (type, sequence) =>
          f.contentWindow.postMessage({ type, launchId, sequence }, content);
        </script></body></html>
        """
    }

    @MainActor
    final class Coordinator: NSObject, WKScriptMessageHandler, WKNavigationDelegate, WKUIDelegate {
        let onCommit: @MainActor (String, Int, Data) async -> Bool
        let onStop: @MainActor (String) -> Void
        weak var webView: WKWebView?
        var launchId = ""
        private var saving = false

        init(onCommit: @escaping @MainActor (String, Int, Data) async -> Bool,
             onStop: @escaping @MainActor (String) -> Void) {
            self.onCommit = onCommit
            self.onStop = onStop
        }

        /// iOS ended the page's process, almost always because a WebGL game outgrew the
        /// memory it allows a web page. Without this the lesson just turns blank.
        func webViewWebContentProcessDidTerminate(_ webView: WKWebView) {
            onStop("This device ran short of memory for the lesson. Close other apps and try again. Your progress up to now is saved.")
        }

        /// The first page didn't load at all (no connection, or the game's host is down).
        func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) {
            let code = (error as NSError).code
            // A cancelled load is the page moving on by itself, not a failure.
            guard code != NSURLErrorCancelled else { return }
            onStop(isOffline(error)
                ? "The lesson needs a connection. Check your Wi-Fi and try again."
                : "The lesson couldn't be loaded. Try again, or ask your training admin to check it.")
        }

        /// A link that opens a new tab (a reference sheet, a help page) goes to Safari
        /// rather than replacing the lesson.
        func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration,
                     for navigationAction: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
            if let url = navigationAction.request.url, ["https", "http"].contains(url.scheme) {
                UIApplication.shared.open(url)
            }
            return nil
        }

        func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
            guard !saving, let text = message.body as? String,
                  let object = try? JSONSerialization.jsonObject(with: Data(text.utf8)) as? [String: Any],
                  let sequence = object["sequence"] as? Int,
                  let cmi = object["cmi"] as? [String: Any],
                  let cmiData = try? JSONSerialization.data(withJSONObject: cmi) else { return }
            saving = true
            Task {
                let saved = await onCommit(launchId, sequence, cmiData)
                saving = false
                answer(saved ? "forge.scorm.ack" : "forge.scorm.error", sequence: sequence)
            }
        }

        /// Tells the page's SCORM shim how the save went. Deliberately the callback form of
        /// evaluateJavaScript, kept outside the Task: the async form traps when the script
        /// returns nothing (forgeReply returns undefined), and calling the callback form from
        /// async code draws a "use the async alternative" warning.
        private func answer(_ reply: String, sequence: Int) {
            webView?.evaluateJavaScript("forgeReply(\"\(reply)\", \(sequence))", completionHandler: nil)
        }
    }
}
