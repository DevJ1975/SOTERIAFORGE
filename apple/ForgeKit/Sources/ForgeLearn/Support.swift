import Foundation
import ForgeAPI

// Support tickets (apps/support on the server, the web's /support pages). A learner opens
// a ticket, the company's admins (or Forge staff) answer it, and the conversation lives on
// the ticket. Numbers carry the company prefix ("GPD-0042"), so they're what we route on.
//
// The server records the request's User-Agent as the ticket's "device", which is how
// support can tell an iPad ticket from a browser one without asking the learner.

/// One ticket as the requester sees it (`ticket_json` with staff_view false).
public struct SupportTicket: Codable, Sendable, Equatable, Identifiable, Hashable {
    public var id: String
    public var number: String
    public var subject: String
    public var category: String
    public var categoryLabel: String
    public var priority: String
    /// open, in_progress, waiting, resolved or closed.
    public var status: String
    public var statusLabel: String
    public var createdAt: String
    public var lastActivityAt: String
    public var resolvedAt: String?
    /// Staff replied since the learner last opened it.
    public var unread: Bool
    public var messageCount: Int?

    /// Resolved and closed tickets don't owe anybody anything; they sort below the rest.
    public var isDone: Bool { status == "resolved" || status == "closed" }
    /// "Waiting on you": staff asked the learner something.
    public var needsMe: Bool { status == "waiting" }
}

public struct SupportMessage: Codable, Sendable, Equatable, Identifiable {
    public var id: String
    public var authorName: String
    /// Written by support rather than by the learner: drawn on the other side.
    public var staff: Bool
    public var body: String
    /// Set when this message moved the ticket (a bare status change has an empty body).
    public var statusChange: String?
    public var statusChangeLabel: String?
    public var createdAt: String
}

/// `GET support/tickets/<number>`.
public struct SupportThread: Codable, Sendable, Equatable {
    public var ticket: SupportTicket
    public var messages: [SupportMessage]
}

/// `GET support/options`: the choices for a new ticket, with the server's own labels.
public struct SupportOptions: Codable, Sendable, Equatable {
    public struct Choice: Codable, Sendable, Equatable, Hashable, Identifiable {
        public var value: String
        public var label: String
        public var id: String { value }

        // Public so the app can keep a built-in copy for when support/options is unreachable.
        public init(value: String, label: String) {
            self.value = value
            self.label = label
        }
    }

    public var categories: [Choice]
    public var priorities: [Choice]
}

extension LearnAPI {
    public func supportOptions() async throws -> SupportOptions {
        try await client.send(.get("support/options"))
    }

    public func myTickets() async throws -> [SupportTicket] {
        struct List: Decodable { let tickets: [SupportTicket] }
        let list: List = try await client.send(.get("support/tickets"))
        return list.tickets
    }

    /// Opens a ticket. The server tidies the subject (one line) and rejects blank text
    /// with a field error, which `APIError` carries back for the form to show.
    ///
    /// `device` replaces the User-Agent for this one request: the server stores that
    /// header as the ticket's device, and URLSession's own ("ForgeImmersive/1
    /// CFNetwork Darwin") doesn't say which iPad or app version it was.
    public func openTicket(
        subject: String, body: String, category: String, priority: String, device: String? = nil
    ) async throws -> SupportTicket {
        struct Body: Encodable { let subject, body, category, priority: String }
        var endpoint = try Endpoint.post(
            "support/tickets",
            Body(subject: subject, body: body, category: category, priority: priority)
        )
        if let device { endpoint.headers["User-Agent"] = device }
        return try await client.send(endpoint)
    }

    /// Reading a ticket also marks support's replies as read on the server.
    public func ticket(_ number: String) async throws -> SupportThread {
        try await client.send(.get("support/tickets/\(number)"))
    }

    /// A reply, a status change, or both. Learners may only send "closed" (it's sorted)
    /// or "open" (reopen); replying to a waiting or closed ticket reopens it anyway.
    public func reply(to number: String, body: String, status: String? = nil) async throws -> SupportTicket {
        struct Body: Encodable { let body: String; let status: String? }
        struct Result: Decodable { let ticket: SupportTicket }
        let result: Result = try await client.send(try .post(
            "support/tickets/\(number)/replies", Body(body: body, status: status)
        ))
        return result.ticket
    }
}
