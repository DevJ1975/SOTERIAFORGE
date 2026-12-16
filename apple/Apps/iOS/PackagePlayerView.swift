import SwiftUI
import WebKit
import ForgeBrand
import ForgeLearn

/// A SCORM, cmi5 or Unity lesson in the app. The content runs on its own origin in a web
/// view, as it does on the web; progress is saved by the server, never on the device.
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

    var body: some View {
        NavigationStack {
            Group {
                if let content {
                    PackageWebView(content: content, onCommit: commit)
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
                if content != nil, kind == .scorm {
                    ToolbarItem(placement: .status) {
                        Text(status).font(BrandFont.caption).foregroundStyle(theme.muted)
                    }
                }
            }
        }
        .task { await open() }
    }

    private func open() async {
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
    let onCommit: @MainActor (String, Int, Data) async -> Bool

    func makeCoordinator() -> Coordinator { Coordinator(onCommit: onCommit) }

    func makeUIView(context: Context) -> WKWebView {
        let config = WKWebViewConfiguration()
        config.allowsInlineMediaPlayback = true
        config.mediaTypesRequiringUserActionForPlayback = []
        // Nothing from one lesson stays for the next person on a shared iPad.
        config.websiteDataStore = .nonPersistent()
        config.userContentController.add(context.coordinator, name: "forge")
        let view = WKWebView(frame: .zero, configuration: config)
        context.coordinator.webView = view
        switch content {
        case .scorm(let launch, let url, let host):
            context.coordinator.launchId = launch.id
            view.loadHTMLString(Self.hostPage(launch: launch, url: url), baseURL: host)
        case .direct(let url):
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
    final class Coordinator: NSObject, WKScriptMessageHandler {
        let onCommit: @MainActor (String, Int, Data) async -> Bool
        weak var webView: WKWebView?
        var launchId = ""
        private var saving = false

        init(onCommit: @escaping @MainActor (String, Int, Data) async -> Bool) {
            self.onCommit = onCommit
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
