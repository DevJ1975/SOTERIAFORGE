import Foundation
#if canImport(FoundationNetworking)
import FoundationNetworking
#endif

// The Forge API client the apps share. Every request carries the bearer token and the
// tenant (`X-Forge-Tenant`); a 401 refreshes the tokens once and retries. Native apps
// sign in with `client: "mobile"`, so the refresh token comes back in the body and is
// kept in the Keychain (ForgeAuth), never in a cookie.

/// The tokens a sign-in or refresh returns.
public struct Tokens: Codable, Sendable, Equatable {
    public var access: String
    public var refresh: String?
    public var expiresIn: Int?
    /// The known-device token: send it back with later sign-ins.
    public var device: String?

    public init(access: String, refresh: String?, expiresIn: Int? = nil, device: String? = nil) {
        self.access = access
        self.refresh = refresh
        self.expiresIn = expiresIn
        self.device = device
    }
}

/// Where the client keeps tokens between requests. ForgeAuth provides the Keychain one.
public protocol TokenStore: Sendable {
    func load() async -> Tokens?
    func save(_ tokens: Tokens?) async
}

/// An error from the API. `message` is the server's `detail`, safe to show.
public struct APIError: Error, Sendable, Equatable, LocalizedError {
    public var status: Int
    public var message: String

    public init(status: Int, message: String) {
        self.status = status
        self.message = message
    }

    public var errorDescription: String? { message }

    public static let signedOut = APIError(status: 401, message: "Please sign in again.")

    /// The server answered, but not in a shape this build understands. In practice that
    /// means the server is newer than the app (a renamed field), so the message points
    /// people at the App Store instead of showing Swift's "data couldn't be read" text.
    public static let unreadableAnswer = APIError(
        status: 0,
        message: "Forge sent something this version of the app can't read. Updating the app usually fixes it."
    )

    /// 401 and 403 mean the server knows who this is and won't let them in (signed out,
    /// account switched off, organization suspended). Anything else, a 500 while the
    /// server restarts or no connection at all, says nothing about the session.
    public var endsSession: Bool { status == 401 || status == 403 }
}

/// One request to the API, relative to `/api/`.
public struct Endpoint: Sendable {
    public var method: String
    public var path: String
    public var body: Data?
    /// Sign-in endpoints don't send a bearer token or refresh on 401.
    public var authenticated: Bool
    /// Extra request headers. Passkey sign-in needs `Origin`, which a browser sets on
    /// its own but a native app has to send itself (see ForgeAuth/Passkeys.swift).
    public var headers: [String: String]

    public init(_ method: String, _ path: String, body: Data? = nil, authenticated: Bool = true, headers: [String: String] = [:]) {
        self.method = method
        self.path = path
        self.body = body
        self.authenticated = authenticated
        self.headers = headers
    }

    public static func get(_ path: String) -> Endpoint { Endpoint("GET", path) }

    public static func post<B: Encodable>(_ path: String, _ body: B, authenticated: Bool = true) throws -> Endpoint {
        Endpoint("POST", path, body: try JSONEncoder().encode(body), authenticated: authenticated)
    }
}

public actor APIClient {
    // Immutable and Sendable, so other modules may read it without awaiting the actor.
    nonisolated public let baseURL: URL
    public private(set) var tenant: String?
    private let session: URLSession
    private let store: TokenStore
    private var refreshing: Task<Tokens, Error>?
    /// Called once the refresh token is refused, so the app can go back to its sign-in
    /// screen instead of leaving every open screen to fail on its own.
    private var sessionEnded: (@Sendable () async -> Void)?

    /// `baseURL` is the API origin, e.g. `https://api.soteriaforge.online`.
    public init(baseURL: URL, tenant: String? = nil, store: TokenStore, session: URLSession = .shared) {
        self.baseURL = baseURL
        self.tenant = tenant
        self.store = store
        self.session = session
    }

    public func setTenant(_ tenant: String?) {
        self.tenant = tenant
    }

    /// `handler` runs when the server refuses the refresh token: the session is over
    /// (revoked on another device, the member was switched off, it simply expired).
    /// It does not run for an outage; those keep the session, see `refreshTokens()`.
    public func onSessionEnded(_ handler: @escaping @Sendable () async -> Void) {
        sessionEnded = handler
    }

    /// Send a request and decode the JSON answer.
    public func send<T: Decodable & Sendable>(_ endpoint: Endpoint, as type: T.Type = T.self) async throws -> T {
        let data = try await sendRaw(endpoint)
        do {
            return try JSONDecoder().decode(type, from: data)
        } catch is DecodingError {
            throw APIError.unreadableAnswer
        }
    }

    /// Send a request and return the raw answer body.
    public func data(_ endpoint: Endpoint) async throws -> Data {
        try await sendRaw(endpoint)
    }

    /// An absolute URL for a path the API returned (e.g. `/api/engage/events?ticket=...`).
    public func absoluteURL(_ path: String) -> URL? {
        URL(string: path, relativeTo: baseURL)?.absoluteURL
    }

    /// Send a request whose answer is not needed (204, 202).
    public func sendIgnoringBody(_ endpoint: Endpoint) async throws {
        _ = try await sendRaw(endpoint)
    }

    func sendRaw(_ endpoint: Endpoint) async throws -> Data {
        let tokens = endpoint.authenticated ? await store.load() : nil
        // An empty access token is what a sign-out leaves (the device token stays).
        if endpoint.authenticated && (tokens?.access ?? "").isEmpty {
            throw APIError.signedOut
        }
        let (data, status) = try await perform(endpoint, access: tokens?.access)
        if status == 401 && endpoint.authenticated {
            let fresh = try await refreshTokens()
            let (retryData, retryStatus) = try await perform(endpoint, access: fresh.access)
            return try check(retryData, retryStatus)
        }
        return try check(data, status)
    }

    private func perform(_ endpoint: Endpoint, access: String?) async throws -> (Data, Int) {
        var request = URLRequest(url: url(for: endpoint.path))
        request.httpMethod = endpoint.method
        request.setValue("application/json", forHTTPHeaderField: "Accept")
        if let body = endpoint.body {
            request.httpBody = body
            request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        }
        if let tenant, !tenant.isEmpty {
            request.setValue(tenant, forHTTPHeaderField: "X-Forge-Tenant")
        }
        if let access {
            request.setValue("Bearer \(access)", forHTTPHeaderField: "Authorization")
        }
        for (name, value) in endpoint.headers {
            request.setValue(value, forHTTPHeaderField: name)
        }
        let (data, response) = try await session.data(for: request)
        return (data, (response as? HTTPURLResponse)?.statusCode ?? 0)
    }

    /// `path` may carry a query (`engage/sessions/1/results?beatId=b1`).
    func url(for path: String) -> URL {
        let trimmed = path.hasPrefix("/") ? String(path.dropFirst()) : path
        let parts = trimmed.split(separator: "?", maxSplits: 1)
        let url = baseURL.appendingPathComponent("api").appendingPathComponent(String(parts.first ?? ""))
        guard parts.count == 2, var components = URLComponents(url: url, resolvingAgainstBaseURL: false) else {
            return url
        }
        components.percentEncodedQuery = String(parts[1])
        return components.url ?? url
    }

    private func check(_ data: Data, _ status: Int) throws -> Data {
        guard (200..<300).contains(status) else {
            struct Detail: Decodable { let detail: String? }
            let detail = (try? JSONDecoder().decode(Detail.self, from: data))?.detail
            throw APIError(status: status, message: detail ?? "Something went wrong (\(status)).")
        }
        return data.isEmpty ? Data("null".utf8) : data
    }

    /// One refresh at a time: concurrent 401s wait for the same refresh.
    private func refreshTokens() async throws -> Tokens {
        if let refreshing {
            return try await refreshing.value
        }
        let task = Task { () throws -> Tokens in
            guard let refresh = await store.load()?.refresh else {
                throw APIError.signedOut
            }
            struct Body: Encodable {
                let refresh: String
                let client = "mobile"
            }
            let endpoint = try Endpoint.post("auth/refresh", Body(refresh: refresh), authenticated: false)
            let (data, status) = try await perform(endpoint, access: nil)
            // Only a 401 means the refresh token itself is dead (revoked, expired, or the
            // member was deactivated); then the session really is over. Anything else (a
            // 5xx while the server restarts, a 429, a 409 "refreshed elsewhere") is a
            // temporary problem, and wiping the tokens for it would sign the learner out
            // and strand whatever is still waiting in their offline outbox. So keep the
            // tokens and let the caller try again later.
            if status == 401 {
                // Keep the known-device token so the next sign-in on this device isn't
                // treated as a brand-new device (same as a normal sign-out).
                let device = await store.load()?.device
                await store.save(device.map { Tokens(access: "", refresh: nil, device: $0) })
                // Told from its own task: the app may well call the API while it tidies
                // up, and that call must not wait on this refresh, which is still running.
                if let handler = self.sessionEnded { Task { await handler() } }
                throw APIError.signedOut
            }
            guard (200..<300).contains(status) else {
                throw APIError(status: status, message: "Couldn't reach Forge just now. Please try again.")
            }
            var tokens = try JSONDecoder().decode(Tokens.self, from: data)
            if tokens.refresh == nil {
                tokens.refresh = refresh
            }
            await store.save(tokens)
            return tokens
        }
        refreshing = task
        defer { refreshing = nil }
        return try await task.value
    }
}
