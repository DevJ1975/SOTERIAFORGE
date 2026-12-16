import Foundation
import ForgeAPI

/// The preset profile pictures. Keep in step with AVATAR_PRESETS in
/// libs/shared/src/lib/avatars.ts and PRESET_AVATARS in backend/apps/accounts/avatars.py;
/// the pictures themselves are in the app's asset catalog as `avatar-<slug>`, written by
/// scripts/avatars/generate-avatars.mjs.
public struct AvatarPreset: Sendable, Equatable, Identifiable {
    public var slug: String
    public var label: String
    /// "person" or "icon": the picker shows them in two groups.
    public var kind: String
    public var id: String { slug }

    public static let all: [AvatarPreset] = [
        .init(slug: "crew-lead", label: "Crew lead", kind: "person"),
        .init(slug: "welder", label: "Welder", kind: "person"),
        .init(slug: "lineman", label: "Lineman", kind: "person"),
        .init(slug: "forklift-operator", label: "Forklift operator", kind: "person"),
        .init(slug: "safety-lead", label: "Safety lead", kind: "person"),
        .init(slug: "mechanic", label: "Mechanic", kind: "person"),
        .init(slug: "electrician", label: "Electrician", kind: "person"),
        .init(slug: "hazmat-tech", label: "Hazmat tech", kind: "person"),
        .init(slug: "miner", label: "Miner", kind: "person"),
        .init(slug: "ironworker", label: "Ironworker", kind: "person"),
        .init(slug: "gear-works", label: "Gears", kind: "icon"),
        .init(slug: "hazard-sign", label: "Hazard sign", kind: "icon"),
        .init(slug: "forklift", label: "Forklift", kind: "icon"),
        .init(slug: "crane-hook", label: "Crane hook", kind: "icon"),
        .init(slug: "hard-hat", label: "Hard hat", kind: "icon"),
        .init(slug: "wrench-shield", label: "Wrench shield", kind: "icon"),
        .init(slug: "high-voltage", label: "High voltage", kind: "icon"),
        .init(slug: "fire-extinguisher", label: "Fire extinguisher", kind: "icon"),
    ]

    /// The preset in a member's `avatar` value ("preset:<slug>"), if it's one we know.
    public static func from(_ value: String?) -> AvatarPreset? {
        guard let value, value.hasPrefix("preset:") else { return nil }
        let slug = String(value.dropFirst("preset:".count))
        return all.first { $0.slug == slug }
    }
}

/// `me/avatar`: what the member's picture is now.
public struct AvatarState: Codable, Sendable, Equatable {
    /// "", "preset:<slug>" or "photo".
    public var avatar: String
    /// Short-lived link to the photo, when it's a photo.
    public var avatarUrl: String?
}

extension LearnAPI {
    public func choosePreset(_ slug: String) async throws -> AvatarState {
        struct Body: Encodable { let preset: String }
        var endpoint = try Endpoint.post("me/avatar", Body(preset: slug))
        endpoint.method = "PUT"
        return try await client.send(endpoint)
    }

    public func clearAvatar() async throws -> AvatarState {
        try await client.send(Endpoint("DELETE", "me/avatar"))
    }

    /// Upload a photo (JPEG, already shrunk to about 512 px: the server takes 512 KB at
    /// most). Sent as a one-file form, the same as the web.
    public func uploadPhoto(_ jpeg: Data) async throws -> AvatarState {
        let boundary = "forge-\(UUID().uuidString)"
        var body = Data()
        body.append(Data("--\(boundary)\r\n".utf8))
        body.append(Data("Content-Disposition: form-data; name=\"file\"; filename=\"avatar.jpg\"\r\n".utf8))
        body.append(Data("Content-Type: image/jpeg\r\n\r\n".utf8))
        body.append(jpeg)
        body.append(Data("\r\n--\(boundary)--\r\n".utf8))
        let endpoint = Endpoint("POST", "me/avatar/photo", body: body, headers: ["Content-Type": "multipart/form-data; boundary=\(boundary)"])
        return try await client.send(endpoint)
    }
}
