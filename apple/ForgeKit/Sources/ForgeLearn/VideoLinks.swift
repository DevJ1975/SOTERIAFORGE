import Foundation

/// Turns the video links authors paste (a Vimeo or YouTube page) into the address of
/// the provider's own embeddable player, which is what a web view can show inline.
///
/// Accepts the same links as the web player (libs/player/src/lib/video-player.component.ts),
/// with two small extras: Vimeo keeps the private "h" hash an unlisted video needs, and
/// YouTube goes through the no-cookie domain so a safety video sets no tracking cookies.
public enum VideoLink {
    public static func embedURL(_ raw: String) -> URL? {
        guard let url = URL(string: raw.trimmingCharacters(in: .whitespacesAndNewlines)),
              let host = url.host?.lowercased() else { return nil }
        let parts = url.pathComponents.filter { $0 != "/" }

        if host == "player.vimeo.com" { return url }
        if host == "vimeo.com" || host == "www.vimeo.com" {
            // vimeo.com/123456 or vimeo.com/123456/abcdef (unlisted: the hash is required).
            guard let id = parts.first, id.allSatisfy(\.isNumber) else { return nil }
            var player = URLComponents(string: "https://player.vimeo.com/video/\(id)")!
            if parts.count > 1 { player.queryItems = [URLQueryItem(name: "h", value: parts[1])] }
            return player.url
        }

        let youtube: String?
        switch host {
        case "youtu.be":
            youtube = parts.first
        case "youtube.com", "www.youtube.com", "m.youtube.com", "www.youtube-nocookie.com":
            if parts.first == "watch" {
                youtube = URLComponents(url: url, resolvingAgainstBaseURL: false)?
                    .queryItems?.first { $0.name == "v" }?.value
            } else if ["embed", "shorts", "live"].contains(parts.first ?? ""), parts.count > 1 {
                youtube = parts[1]
            } else {
                youtube = nil
            }
        default:
            youtube = nil
        }
        guard let id = youtube, !id.isEmpty, id.allSatisfy({ $0.isLetter || $0.isNumber || $0 == "-" || $0 == "_" }) else {
            return nil
        }
        // playsinline keeps it in the slide on iPhone instead of jumping to full screen.
        return URL(string: "https://www.youtube-nocookie.com/embed/\(id)?playsinline=1&rel=0")
    }

    /// A direct link to a video file (plays in the native player, not a web view).
    public static func isFile(_ raw: String) -> Bool {
        let path = (URL(string: raw)?.path ?? raw).lowercased()
        return [".mp4", ".m4v", ".mov", ".webm"].contains { path.hasSuffix($0) }
    }
}
