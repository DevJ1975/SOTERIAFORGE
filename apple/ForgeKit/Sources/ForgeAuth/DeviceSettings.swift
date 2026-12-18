import Foundation
import ForgeAPI

// Things this device remembers between launches, outside the session itself: who was
// signed in last (so the app can open offline), which organization a shared iPad
// belongs to, what an MDM told us, and which Forge server to talk to.
//
// They used to live inside the app's AppModel, reading UserDefaults directly, which
// made them impossible to test without a simulator. Here each one takes its storage
// as a parameter, and the tests hand in a throwaway UserDefaults suite.

// MARK: - The cached profile

/// Where `Auth` keeps the last `GET me` answer.
public protocol ProfileStore: Sendable {
    func load() async -> Me?
    func save(_ me: Me?) async
}

/// The profile in memory only: tests, previews, UI test runs.
public actor MemoryProfileStore: ProfileStore {
    private var me: Me?

    public init(_ me: Me? = nil) {
        self.me = me
    }

    public func load() async -> Me? { me }

    public func save(_ me: Me?) async {
        self.me = me
    }
}

#if canImport(Security)
/// The profile in the Keychain, next to the tokens it belongs to. It holds a name and
/// a work email, which is why it isn't in UserDefaults (that is a plain file in the
/// app's container).
public actor KeychainProfileStore: ProfileStore {
    private let slot: KeychainSlot

    public init(service: String = "com.soteriaforge.immersive", account: String = "profile") {
        slot = KeychainSlot(service: service, account: account)
    }

    public func load() async -> Me? {
        slot.read().flatMap { try? JSONDecoder().decode(Me.self, from: $0) }
    }

    public func save(_ me: Me?) async {
        slot.write(me.flatMap { try? JSONEncoder().encode($0) })
    }
}
#endif

// MARK: - Which server

/// Which Forge API the app talks to.
public enum APIAddress {
    /// Production. The .com domain is parked, so this is the only public address.
    public static let production = URL(string: "https://api.soteriaforge.online")!

    /// The MDM's address wins (a company running its own copy of Forge), then a
    /// developer's `forgeAPI` default, then production.
    ///
    /// The developer override used to be force-unwrapped straight into `URL(string:)`,
    /// so an empty or mistyped value crashed the app on launch. Anything that isn't a
    /// full https address is now ignored. Plain http would be blocked by App Transport
    /// Security anyway, and failing every request is harder to spot than this fallback.
    public static func resolve(managed: String?, override: String?) -> URL {
        for candidate in [managed, override] {
            if let url = httpsURL(candidate) { return url }
        }
        return production
    }

    static func httpsURL(_ text: String?) -> URL? {
        guard let text = text?.trimmingCharacters(in: .whitespacesAndNewlines),
              let url = URL(string: text),
              url.scheme?.lowercased() == "https",
              let host = url.host, !host.isEmpty
        else { return nil }
        return url
    }
}

// MARK: - MDM settings

/// Managed app configuration pushed by an MDM (Jamf, Intune, Apple Business Essentials).
/// The keys are documented in docs/apple-mdm.md.
public struct ManagedConfig: Equatable, Sendable {
    /// The 6-digit Tenant ID that turns this into a shared device for one organization.
    public var tenantNumber: String?
    /// Another Forge API, for a private deployment. Only ever an https address.
    public var apiBase: String?

    /// Reads the raw dictionary iOS stores under `com.apple.configuration.managed`.
    /// MDM consoles differ in how they type values (Jamf sends the Tenant ID as a
    /// string, some Intune templates as an integer), so both are accepted.
    public init(_ values: [String: Any]) {
        let rawNumber = (values["forgeTenantNumber"] as? String) ?? (values["forgeTenantNumber"] as? Int).map(String.init)
        tenantNumber = rawNumber.flatMap(DeviceTenant.normalizedNumber)
        apiBase = APIAddress.httpsURL(values["forgeAPI"] as? String)?.absoluteString
    }

    public static func current(_ defaults: UserDefaults = .standard) -> ManagedConfig {
        ManagedConfig(defaults.dictionary(forKey: "com.apple.configuration.managed") ?? [:])
    }
}

// MARK: - Shared iPads

/// The organization a shared iPad is set up for.
public struct DeviceTenant: Codable, Equatable, Sendable {
    public var id: String
    public var name: String
    public var number: String

    public init(id: String, name: String, number: String) {
        self.id = id
        self.name = name
        self.number = number
    }

    private static let key = "forgeDeviceTenant"

    public static func saved(in defaults: UserDefaults = .standard) -> DeviceTenant? {
        defaults.data(forKey: key).flatMap { try? JSONDecoder().decode(DeviceTenant.self, from: $0) }
    }

    public static func save(_ value: DeviceTenant?, in defaults: UserDefaults = .standard) {
        if let value, let data = try? JSONEncoder().encode(value) {
            defaults.set(data, forKey: key)
        } else {
            defaults.removeObject(forKey: key)
        }
    }

    /// A Tenant ID as typed or pasted ("123 456", "123-456") down to its six digits, or
    /// nil if it isn't six digits. Checked here so a typo never costs a server round trip.
    public static func normalizedNumber(_ text: String) -> String? {
        let digits = text.westernDigits
        return digits.count == 6 ? digits : nil
    }
}

// MARK: - Digits from any keyboard

extension String {
    /// Only the digits of this text, written 0-9.
    ///
    /// The number pad types the digits of the device's language, so an iPad set to
    /// Arabic sends "١٢٣٤٥٦" for a Tenant ID, a PIN or an emailed code. The server only
    /// reads 0-9, and those codes would be refused as wrong even though the learner
    /// typed them correctly. Everything that isn't a digit (spaces, dashes) is dropped.
    public var westernDigits: String {
        compactMap { character -> String? in
            guard let value = character.wholeNumberValue, (0...9).contains(value) else { return nil }
            return String(value)
        }
        .joined()
    }
}
