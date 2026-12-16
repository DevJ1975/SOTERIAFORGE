import Foundation
import ForgeAPI

/// One item under Updates: news from the learner's organization or from Soteria Forge
/// (backend/apps/notify, `GET notify/updates`). Members with the app also got it as a push.
public struct Announcement: Decodable, Identifiable, Equatable, Sendable {
    public enum Source: String, Decodable, Sendable {
        /// Soteria Forge, to every organization.
        case forge
        /// The learner's own organization.
        case organization
    }

    public let id: String
    public let title: String
    public let body: String
    /// An optional https:// page for "Learn more"; empty when there is none.
    public let url: String
    public let createdAt: String
    public let source: Source
    public let sourceName: String

    public init(
        id: String, title: String, body: String, url: String = "",
        createdAt: String, source: Source, sourceName: String
    ) {
        self.id = id
        self.title = title
        self.body = body
        self.url = url
        self.createdAt = createdAt
        self.source = source
        self.sourceName = sourceName
    }

    /// The link, when it is a real https:// page.
    public var link: URL? {
        guard let link = URL(string: url), link.scheme?.lowercased() == "https" else { return nil }
        return link
    }

    /// When it was posted. The server sends ISO 8601, with microseconds unless they are 0.
    public var date: Date? {
        if let plain = ISO8601DateFormatter().date(from: createdAt) { return plain }
        // Foundation reads at most milliseconds: drop the rest of the fraction.
        guard let dot = createdAt.firstIndex(of: "."),
              let zone = createdAt[dot...].firstIndex(where: { $0 == "Z" || $0 == "+" || $0 == "-" })
        else { return nil }
        let millis = createdAt[createdAt.index(after: dot)..<zone].prefix(3)
        let trimmed = createdAt[..<dot] + "." + millis + createdAt[zone...]
        let withFraction = ISO8601DateFormatter()
        withFraction.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        return withFraction.date(from: String(trimmed))
    }
}

extension LearnAPI {
    /// Newest first: Soteria Forge's news and the signed-in organization's.
    public func updates() async throws -> [Announcement] {
        try await client.send(.get("notify/updates"))
    }
}

/// Which updates this member has seen on this device, for the unread count. Kept per
/// member, so a shared iPad doesn't carry one person's "seen" over to the next.
public struct UpdatesSeen {
    public let member: String
    private let defaults: UserDefaults

    public init(member: String, defaults: UserDefaults = .standard) {
        self.member = member
        self.defaults = defaults
    }

    private var key: String { "forgeUpdatesSeen.\(member)" }

    /// When the newest update the member has seen was posted.
    public var newestSeen: Date? {
        defaults.object(forKey: key) == nil ? nil : Date(timeIntervalSince1970: defaults.double(forKey: key))
    }

    public func unread(in items: [Announcement]) -> Int {
        guard let seen = newestSeen else { return items.count }
        return items.filter { ($0.date ?? .distantPast) > seen }.count
    }

    public func markSeen(_ items: [Announcement]) {
        guard let newest = items.compactMap(\.date).max() else { return }
        if let seen = newestSeen, seen >= newest { return }
        defaults.set(newest.timeIntervalSince1970, forKey: key)
    }
}
