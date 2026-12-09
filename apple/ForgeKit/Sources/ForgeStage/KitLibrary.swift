import Foundation
import ForgeCore

/// Scene kits bundled with the apps. Phase 2 ships the forklift bay (the same file as the
/// Rust test fixture; CI checks the copies match). Phase 6 adds the server's kit library.
public enum KitLibrary {
    private static let bundled: [String: SceneKitInfo] = {
        var kits: [String: SceneKitInfo] = [:]
        let urls = Bundle.module.urls(forResourcesWithExtension: "json", subdirectory: "Kits") ?? []
        for url in urls {
            guard let text = try? String(contentsOf: url, encoding: .utf8),
                  let kit = try? SceneKitInfo(json: text) else { continue }
            kits[kit.slug] = kit
        }
        return kits
    }()

    /// Every kit built into the app, by title.
    public static var all: [SceneKitInfo] {
        bundled.values.sorted { $0.title < $1.title }
    }

    /// The kit a stage names (`kit:forklift-bay`), if this build has it.
    public static func kit(for ref: String?) -> SceneKitInfo? {
        guard let ref, ref.hasPrefix("kit:") else { return nil }
        return bundled[String(ref.dropFirst(4))]
    }
}
