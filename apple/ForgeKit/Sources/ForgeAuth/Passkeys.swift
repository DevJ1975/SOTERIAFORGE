import Foundation
import ForgeAPI

// Passkey sign-in (Face ID / Touch ID) for the iPhone and iPad app.
//
// The website already supports passkeys (backend/apps/accounts/passkeys.py). A passkey
// belongs to the root domain (PASSKEY_RP_ID, "soteriaforge.online" in production), so
// the same passkey a learner made on the website works here, as long as:
//
//   1. the app has the associated domain `webcredentials:<rp id>` (apple/Apps/project.yml),
//   2. the website serves /.well-known/apple-app-site-association listing the app
//      (apps/storefront/src/server.ts, FORGE_APPLE_APP_IDS), and
//   3. our requests carry `Origin: https://<rp id>`. That's the origin iOS writes into
//      the signed clientDataJSON for an app, and the server checks the two match.
//
// The ceremony itself (the Face ID sheet) needs a window, so it runs in the view with
// SwiftUI's `authorizationController`. This file only talks to the server: fetch a
// challenge, then hand back what iOS signed.

/// Step 1's answer: the challenge to sign and the domain the passkey must belong to.
public struct PasskeyChallenge: Sendable, Equatable {
    public var challengeId: String
    public var challenge: Data
    public var relyingParty: String
}

/// What iOS returns after Face ID (ASAuthorizationPlatformPublicKeyCredentialAssertion),
/// copied out so ForgeAuth doesn't depend on AuthenticationServices.
public struct PasskeyAssertion: Sendable, Equatable {
    public var credentialID: Data
    public var clientDataJSON: Data
    public var authenticatorData: Data
    public var signature: Data
    public var userID: Data?

    public init(credentialID: Data, clientDataJSON: Data, authenticatorData: Data, signature: Data, userID: Data?) {
        self.credentialID = credentialID
        self.clientDataJSON = clientDataJSON
        self.authenticatorData = authenticatorData
        self.signature = signature
        self.userID = userID
    }

    /// The WebAuthn `PublicKeyCredential` JSON the server's verifier expects, with every
    /// binary field base64url-encoded (no padding), exactly as a browser would send it.
    var json: [String: Any] {
        var response: [String: Any] = [
            "clientDataJSON": clientDataJSON.base64URL,
            "authenticatorData": authenticatorData.base64URL,
            "signature": signature.base64URL,
        ]
        if let userID { response["userHandle"] = userID.base64URL }
        let id = credentialID.base64URL
        return ["id": id, "rawId": id, "type": "public-key", "response": response, "clientExtensionResults": [:] as [String: Any]]
    }
}

extension Auth {
    /// The domain passkeys belong to: the API host without its first label
    /// (`api.soteriaforge.online` -> `soteriaforge.online`). A private deployment set up
    /// through MDM gets its own domain the same way.
    public var passkeyDomain: String? {
        guard let host = api.baseURL.host, host.split(separator: ".").count > 2 else { return nil }
        return host.split(separator: ".").dropFirst().joined(separator: ".")
    }

    private var passkeyHeaders: [String: String] {
        passkeyDomain.map { ["Origin": "https://\($0)"] } ?? [:]
    }

    /// Step 1: ask the server for a challenge. `tenant` is the shared iPad's organization;
    /// on a personal phone it is nil and the passkey decides the organization.
    public func passkeyChallenge(tenant: String?) async throws -> PasskeyChallenge {
        struct Body: Encodable { let tenant: String? }
        struct Answer: Decodable {
            struct Options: Decodable {
                let challenge: String
                let rpId: String
            }
            let challengeId: String
            let publicKey: Options
        }
        var endpoint = try Endpoint.post("auth/passkeys/sign-in/options", Body(tenant: tenant), authenticated: false)
        endpoint.headers = passkeyHeaders
        let answer: Answer = try await api.send(endpoint)
        guard let challenge = Data(base64URL: answer.publicKey.challenge) else {
            throw APIError(status: 0, message: "Face ID sign-in isn't available right now.")
        }
        return PasskeyChallenge(challengeId: answer.challengeId, challenge: challenge, relyingParty: answer.publicKey.rpId)
    }

    /// Step 2: send what iOS signed and keep the session, like any other sign-in.
    public func finishPasskey(_ challenge: PasskeyChallenge, _ assertion: PasskeyAssertion, tenant: String?) async throws {
        let device = await store.load()?.device
        var body: [String: Any] = [
            "challengeId": challenge.challengeId,
            "credential": assertion.json,
            "client": "mobile",
        ]
        if let tenant { body["tenant"] = tenant }
        if let device { body["device"] = device }
        let data = try JSONSerialization.data(withJSONObject: body)
        let endpoint = Endpoint("POST", "auth/passkeys/sign-in", body: data, authenticated: false, headers: passkeyHeaders)
        let tokens: Tokens = try await api.send(endpoint)
        guard !tokens.access.isEmpty else {
            throw APIError(status: 500, message: "The server didn't return a session.")
        }
        await store.save(Tokens(access: tokens.access, refresh: tokens.refresh, expiresIn: tokens.expiresIn, device: tokens.device ?? device))
    }
}

// MARK: Adding a passkey from the app (Account > Face ID sign-in)

/// `GET auth/passkeys`: the signed-in member's passkeys and whether they may add one.
public struct PasskeyStatus: Codable, Sendable, Equatable {
    public struct Passkey: Codable, Sendable, Equatable, Identifiable {
        public var id: String
        public var name: String
        public var synced: Bool
        public var createdAt: String
        public var lastUsedAt: String?
    }

    public var passkeys: [Passkey]
    public var canAdd: Bool
    /// Why not, in words the app can show (PIN-only and demo accounts can't add one).
    public var reason: String
    /// Adding asks for the current password first, so a stolen session alone can't.
    public var needsPassword: Bool
}

/// What iOS needs to create a passkey, from `auth/passkeys/register/options`.
public struct PasskeyRegistrationChallenge: Sendable, Equatable {
    public var challengeId: String
    public var challenge: Data
    public var relyingParty: String
    public var userID: Data
    public var userName: String
}

/// What iOS returns after creating the passkey
/// (ASAuthorizationPlatformPublicKeyCredentialRegistration).
public struct PasskeyRegistration: Sendable, Equatable {
    public var credentialID: Data
    public var clientDataJSON: Data
    public var attestationObject: Data

    public init(credentialID: Data, clientDataJSON: Data, attestationObject: Data) {
        self.credentialID = credentialID
        self.clientDataJSON = clientDataJSON
        self.attestationObject = attestationObject
    }
}

extension Auth {
    public func passkeyStatus() async throws -> PasskeyStatus {
        try await api.send(Endpoint("GET", "auth/passkeys", headers: passkeyHeaders))
    }

    /// Step 1 of adding a passkey. `password` is required when `needsPassword`.
    public func passkeyRegistrationChallenge(password: String?) async throws -> PasskeyRegistrationChallenge {
        struct Body: Encodable { let password: String? }
        struct Answer: Decodable {
            struct Options: Decodable {
                struct RP: Decodable { let id: String }
                struct User: Decodable {
                    let id: String
                    let name: String
                }
                let challenge: String
                let rp: RP
                let user: User
            }
            let challengeId: String
            let publicKey: Options
        }
        var endpoint = try Endpoint.post("auth/passkeys/register/options", Body(password: password))
        endpoint.headers = passkeyHeaders
        let answer: Answer = try await api.send(endpoint)
        guard let challenge = Data(base64URL: answer.publicKey.challenge),
              let user = Data(base64URL: answer.publicKey.user.id)
        else {
            throw APIError(status: 0, message: "Couldn't start adding a passkey. Try again.")
        }
        return PasskeyRegistrationChallenge(
            challengeId: answer.challengeId,
            challenge: challenge,
            relyingParty: answer.publicKey.rp.id,
            userID: user,
            userName: answer.publicKey.user.name
        )
    }

    /// Step 2: hand the new passkey to the server. `name` is what the list shows
    /// ("Pat's iPad"); the server makes one up when it's empty.
    public func finishPasskeyRegistration(_ challenge: PasskeyRegistrationChallenge, _ registration: PasskeyRegistration, name: String) async throws {
        let id = registration.credentialID.base64URL
        let credential: [String: Any] = [
            "id": id,
            "rawId": id,
            "type": "public-key",
            "response": [
                "clientDataJSON": registration.clientDataJSON.base64URL,
                "attestationObject": registration.attestationObject.base64URL,
                "transports": ["internal", "hybrid"],
            ] as [String: Any],
            "clientExtensionResults": [:] as [String: Any],
        ]
        let body: [String: Any] = ["challengeId": challenge.challengeId, "credential": credential, "name": name]
        let data = try JSONSerialization.data(withJSONObject: body)
        try await api.sendIgnoringBody(Endpoint("POST", "auth/passkeys/register", body: data, headers: passkeyHeaders))
    }

    public func removePasskey(id: String) async throws {
        try await api.sendIgnoringBody(Endpoint("DELETE", "auth/passkeys/\(id)", headers: passkeyHeaders))
    }
}

extension Data {
    /// base64url without padding (RFC 4648 section 5), the encoding WebAuthn uses.
    var base64URL: String {
        base64EncodedString()
            .replacingOccurrences(of: "+", with: "-")
            .replacingOccurrences(of: "/", with: "_")
            .replacingOccurrences(of: "=", with: "")
    }

    init?(base64URL text: String) {
        var plain = text.replacingOccurrences(of: "-", with: "+").replacingOccurrences(of: "_", with: "/")
        while plain.count % 4 != 0 { plain += "=" }
        self.init(base64Encoded: plain)
    }
}
