import Foundation
import ForgeAPI

// Messages (apps/notify/announcements.py on the server): announcements from the
// learner's company admins, and from Soteria Forge to every company. They arrive as a
// push when the sender asks, but the list here is the record: someone with
// notifications off, or who swiped one away, still finds it in Messages.
//
// Also the "is this app out of date?" check (GET app/ios), which the server answers
// before anyone signs in, because an old enough build may not be able to sign in.

/// One message in the inbox.
public struct Announcement: Codable, Sendable, Equatable, Identifiable, Hashable {
    public var id: String
    public var title: String
    public var body: String
    /// "" when the sender didn't add one; otherwise an https link.
    public var link: String
    /// Sent by Soteria Forge rather than the learner's own company.
    public var fromForge: Bool
    public var audience: String
    public var createdAt: String

    public var url: URL? { link.isEmpty ? nil : URL(string: link) }

    public var createdDate: Date? {
        ISO8601DateFormatter.forge.date(from: createdAt) ?? ISO8601DateFormatter.forgeFractional.date(from: createdAt)
    }

    public init(id: String, title: String, body: String, link: String = "", fromForge: Bool = false,
                audience: String = "everyone", createdAt: String) {
        self.id = id
        self.title = title
        self.body = body
        self.link = link
        self.fromForge = fromForge
        self.audience = audience
        self.createdAt = createdAt
    }
}

/// What the server says about app versions. Every field is optional: a server with
/// nothing configured answers all nulls, and the app then says nothing.
public struct AppVersionInfo: Codable, Sendable, Equatable {
    public var latestVersion: String?
    public var minimumVersion: String?
    public var storeUrl: String?
    public var note: String?

    public init(latestVersion: String? = nil, minimumVersion: String? = nil,
                storeUrl: String? = nil, note: String? = nil) {
        self.latestVersion = latestVersion
        self.minimumVersion = minimumVersion
        self.storeUrl = storeUrl
        self.note = note
    }

    /// What the app should do, running `installed` (CFBundleShortVersionString).
    public func status(installed: String) -> AppUpdateStatus {
        if let minimum = minimumVersion, AppVersion.compare(installed, minimum) == .orderedAscending {
            return .required
        }
        if let latest = latestVersion, AppVersion.compare(installed, latest) == .orderedAscending {
            return .available(latest)
        }
        return .current
    }
}

public enum AppUpdateStatus: Equatable, Sendable {
    /// Nothing to say.
    case current
    /// A newer version is in the App Store; a banner offers it.
    case available(String)
    /// This build is too old for the server: the app asks to update before going on.
    case required
}

/// Dotted version numbers ("1.4.10"), compared number by number so 1.10 is newer than 1.9.
public enum AppVersion {
    public static func compare(_ a: String, _ b: String) -> ComparisonResult {
        let left = parts(a), right = parts(b)
        for index in 0..<max(left.count, right.count) {
            let l = index < left.count ? left[index] : 0
            let r = index < right.count ? right[index] : 0
            if l != r { return l < r ? .orderedAscending : .orderedDescending }
        }
        return .orderedSame
    }

    /// Non-numbers (a "1.4-beta" typo on the server) count as 0 rather than failing.
    private static func parts(_ version: String) -> [Int] {
        version.trimmingCharacters(in: .whitespaces).split(separator: ".").map { Int($0) ?? 0 }
    }
}

/// Which messages this person has opened, kept on the device per person (a shared iPad
/// has several). The server doesn't track reads: it would be one more thing for a
/// company to ask about, and the badge is the only place it matters.
public struct ReadMessages: Sendable {
    private let key: String
    private let defaults: UserDefaults

    public init(member: String, defaults: UserDefaults = .standard) {
        self.key = "forgeReadMessages.\(member)"
        self.defaults = defaults
    }

    public var ids: Set<String> { Set(defaults.stringArray(forKey: key) ?? []) }

    public func unread(in messages: [Announcement]) -> Int {
        let seen = ids
        return messages.filter { !seen.contains($0.id) }.count
    }

    /// Mark these as read. Only ids still in the inbox are kept, so the list can't grow forever.
    public func markRead(_ read: [String], inbox: [Announcement]) {
        let live = Set(inbox.map(\.id))
        let kept = ids.union(read).intersection(live)
        defaults.set(Array(kept), forKey: key)
    }
}

extension LearnAPI {
    /// The signed-in person's messages, newest first.
    public func announcements() async throws -> [Announcement] {
        struct List: Decodable, Sendable { let announcements: [Announcement] }
        let list: List = try await client.send(.get("announcements"))
        return list.announcements
    }

    /// No sign-in needed (see the note at the top).
    public func appVersion(platform: String = "ios") async throws -> AppVersionInfo {
        try await client.send(Endpoint("GET", "app/\(platform)", authenticated: false))
    }
}
