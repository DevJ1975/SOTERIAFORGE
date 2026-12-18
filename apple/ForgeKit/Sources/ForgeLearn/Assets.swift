import Foundation
import ForgeAPI

/// Where the app gets a lesson's stored files (`asset:<uuid>`: pictures, narration,
/// uploaded video clips).
///
/// A file saved on the device always wins, so a course saved for offline plays on a
/// plane. Otherwise the API hands out a short-lived signed link; it's reused until a
/// minute before it expires, because a deck with 20 pictures would otherwise ask for 20
/// new links every time a slide is revisited.
///
/// Files live next to the offline library, one folder per organization, kept out of
/// backups. They are course content, not personal data, so on a shared iPad they stay
/// for the next learner of the same organization (as on the web, PR 91).
public actor AssetStore {
    private let folder: URL
    private let api: LearnAPI
    private var links: [String: (url: URL, expires: Date)] = [:]

    public init(tenant: String, api: LearnAPI, root: URL? = nil) {
        let base = root ?? FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask)[0]
            .appendingPathComponent("ForgeImmersive", isDirectory: true)
        let safe = tenant.filter { $0.isLetter || $0.isNumber || $0 == "-" || $0 == "_" }
        folder = base.appendingPathComponent(safe.isEmpty ? "default" : safe, isDirectory: true)
            .appendingPathComponent("assets", isDirectory: true)
        self.api = api
    }

    /// A URL to show or play `ref`: the saved file, or a fresh signed link. Nil for a
    /// ref that isn't a stored asset (empty, or an external link the caller handles).
    public func url(for ref: String) async throws -> URL? {
        guard let id = AssetRef.id(ref) else { return nil }
        let local = file(id)
        if FileManager.default.fileExists(atPath: local.path) { return local }
        if let cached = links[id], cached.expires > Date() { return cached.url }
        let link = try await api.assetLink(id)
        guard let url = URL(string: link.url) else { return nil }
        links[id] = (url, Date().addingTimeInterval(TimeInterval(max(link.expiresIn - 60, 0))))
        return url
    }

    public func isSaved(_ ref: String) -> Bool {
        guard let id = AssetRef.id(ref) else { return false }
        return FileManager.default.fileExists(atPath: file(id).path)
    }

    /// Download and keep `ref` (no-op when it's already here).
    public func save(_ ref: String) async throws {
        guard let id = AssetRef.id(ref), !isSaved(ref) else { return }
        let data = try await api.assetFile(id)
        let fm = FileManager.default
        if !fm.fileExists(atPath: folder.path) {
            try fm.createDirectory(at: folder, withIntermediateDirectories: true)
            var url = folder
            var values = URLResourceValues()
            values.isExcludedFromBackup = true
            try? url.setResourceValues(values)
        }
        #if os(iOS)
        try data.write(to: file(id), options: [.atomic, .completeFileProtectionUntilFirstUserAuthentication])
        #else
        try data.write(to: file(id), options: .atomic)
        #endif
    }

    /// Bytes kept on this device, for the Account screen.
    ///
    /// Reads only each file's size. `attributesOfItem` would also pull its dates, and
    /// file dates are one of Apple's "required reason" APIs that the privacy manifest
    /// would then have to explain.
    public func savedBytes() -> Int64 {
        let files = (try? FileManager.default.contentsOfDirectory(
            at: folder, includingPropertiesForKeys: [.fileSizeKey]
        )) ?? []
        return files.reduce(0) { total, file in
            total + Int64((try? file.resourceValues(forKeys: [.fileSizeKey]))?.fileSize ?? 0)
        }
    }

    public func removeAll() {
        try? FileManager.default.removeItem(at: folder)
        links = [:]
    }

    private func file(_ id: String) -> URL {
        // The id is a validated UUID (AssetRef.id), so it is safe as a file name.
        folder.appendingPathComponent(id)
    }
}
