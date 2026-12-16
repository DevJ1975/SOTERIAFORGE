import SwiftUI
import ForgeLive

/// When the class runs on Zoom: opens the Zoom app on the meeting (as host on the Mac
/// that runs the class), or the meeting in a browser when Zoom isn't installed.
struct ZoomButton: View {
    @Environment(\.openURL) private var openURL
    let session: LiveSession
    @State private var opening = false
    @State private var failed = false

    var body: some View {
        if session.state?.usesZoom == true, !session.ended {
            Button {
                Task { await open() }
            } label: {
                Label(failed ? "Zoom didn't open. Try again" : "Open Zoom", systemImage: "video")
            }
            .disabled(opening)
            .help("Join this class's Zoom meeting")
        }
    }

    private func open() async {
        opening = true
        defer { opening = false }
        guard let join = try? await session.api.zoom(session.sessionId) else {
            failed = true
            return
        }
        failed = false
        #if os(macOS)
        let scheme = "zoommtg"
        #else
        let scheme = "zoomus"
        #endif
        let web = join.webURL
        if let app = join.appURL(scheme: scheme) {
            openURL(app) { accepted in
                if !accepted, let web { openURL(web) }
            }
        } else if let web {
            openURL(web)
        }
    }
}
