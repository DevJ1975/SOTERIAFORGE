import Foundation

// Answers of the endpoints the apps use first. Shapes follow the Django serializers
// (backend/apps/accounts); `backend/openapi.json` is the full contract.

/// `GET /api/me`.
public struct Me: Codable, Sendable, Equatable {
    public struct Member: Codable, Sendable, Equatable {
        public var uid: String
        public var email: String?
        public var username: String?
        public var displayName: String?
        public var avatar: String?
        public var role: String
        public var status: String?
    }

    public struct Tenant: Codable, Sendable, Equatable {
        public var id: String
        public var name: String
    }

    public var member: Member
    public var tenant: Tenant?
    public var canAuthor: Bool
    public var avatarUrl: String?
}

/// `POST /api/auth/login`: tokens, or an MFA challenge.
public struct LoginAnswer: Codable, Sendable, Equatable {
    public var access: String?
    public var refresh: String?
    public var expiresIn: Int?
    public var device: String?
    public var mfaRequired: Bool?
    public var challenge: String?
}

/// `POST /api/auth/email/verify`: tokens, or the tenants to choose from.
public struct EmailVerifyAnswer: Codable, Sendable, Equatable {
    public struct TenantChoice: Codable, Sendable, Equatable, Identifiable {
        public var id: String
        public var name: String
    }

    public var access: String?
    public var refresh: String?
    public var expiresIn: Int?
    public var device: String?
    public var chooseTenant: Bool?
    public var ticket: String?
    public var tenants: [TenantChoice]?
}
