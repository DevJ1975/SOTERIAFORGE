import XCTest
import ForgeAPI
@testable import ForgeLearn

/// Support tickets as apps/support/views.py sends them to the person who opened them.
final class SupportTests: XCTestCase {
    func testATicketThreadDecodes() throws {
        let body = #"""
        {"ticket":{"id":"t1","number":"GPD-0042","subject":"Narration won't play","category":"app",
                   "categoryLabel":"iPhone or iPad app","priority":"high","status":"waiting",
                   "statusLabel":"Waiting on you","createdAt":"2026-12-16T03:00:00+00:00",
                   "lastActivityAt":"2026-12-16T03:10:00+00:00","resolvedAt":null,"unread":true},
         "messages":[
           {"id":"m1","authorName":"Sam Ortiz","staff":false,"body":"No sound on slide 3.","statusChange":null,
            "statusChangeLabel":null,"createdAt":"2026-12-16T03:00:00+00:00"},
           {"id":"m2","authorName":"Training team","staff":true,"body":"Is the silent switch on?","statusChange":"waiting",
            "statusChangeLabel":"Waiting on you","createdAt":"2026-12-16T03:10:00+00:00"}],
         "asStaff":false}
        """#
        let thread = try JSONDecoder().decode(SupportThread.self, from: Data(body.utf8))
        XCTAssertTrue(thread.ticket.needsMe)
        XCTAssertFalse(thread.ticket.isDone)
        XCTAssertTrue(thread.ticket.unread)
        XCTAssertEqual(thread.messages.last?.staff, true)
        XCTAssertEqual(thread.messages.last?.statusChangeLabel, "Waiting on you")
    }

    func testResolvedAndClosedTicketsAreDone() throws {
        for status in ["resolved", "closed"] {
            let json = #"""
            {"id":"t","number":"N-1","subject":"S","category":"other","categoryLabel":"Something else",
             "priority":"normal","status":"\#(status)","statusLabel":"x","createdAt":"","lastActivityAt":"",
             "resolvedAt":null,"unread":false,"messageCount":1}
            """#
            let ticket = try JSONDecoder().decode(SupportTicket.self, from: Data(json.utf8))
            XCTAssertTrue(ticket.isDone, status)
        }
    }

    func testOptionsKeepTheServersLabels() throws {
        let json = #"""
        {"categories":[{"value":"app","label":"iPhone or iPad app"}],
         "priorities":[{"value":"normal","label":"Normal"},{"value":"high","label":"It stops my work"}],
         "statuses":[],"canAnswer":false}
        """#
        let options = try JSONDecoder().decode(SupportOptions.self, from: Data(json.utf8))
        XCTAssertEqual(options.categories.first?.label, "iPhone or iPad app")
        XCTAssertEqual(options.priorities.count, 2)
    }
}
