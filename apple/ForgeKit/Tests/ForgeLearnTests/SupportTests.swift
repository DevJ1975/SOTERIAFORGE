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

/// Messages (apps/notify/announcements.py) and the app version check (GET app/ios).
final class AnnouncementTests: XCTestCase {
    func testAMessageDecodes() throws {
        let json = #"""
        {"announcements":[{"id":"a1","title":"Shutdown Friday","body":"Plant closed.","link":"",
          "fromForge":false,"audience":"everyone","createdAt":"2026-12-16T12:00:00.123456+00:00"},
         {"id":"a2","title":"New app version","body":"Update today.","link":"https://example.com/notes",
          "fromForge":true,"audience":"everyone","createdAt":"2026-12-16T11:00:00+00:00"}]}
        """#
        struct List: Decodable { let announcements: [Announcement] }
        let list = try JSONDecoder().decode(List.self, from: Data(json.utf8)).announcements
        XCTAssertNil(list[0].url)
        XCTAssertNotNil(list[0].createdDate)
        XCTAssertTrue(list[1].fromForge)
        XCTAssertEqual(list[1].url?.host, "example.com")
    }

    func testANotificationOpensMessages() throws {
        let one = try XCTUnwrap(URL(string: "forgeimmersive://messages?id=a1"))
        XCTAssertEqual(AppLink(one), .messages(id: "a1"))
        XCTAssertEqual(AppLink(try XCTUnwrap(URL(string: "forgeimmersive://messages"))), .messages(id: nil))
    }

    func testVersionsCompareNumberByNumber() {
        XCTAssertEqual(AppVersion.compare("1.9", "1.10"), .orderedAscending)
        XCTAssertEqual(AppVersion.compare("1.4", "1.4.0"), .orderedSame)
        XCTAssertEqual(AppVersion.compare("2.0.1", "2.0"), .orderedDescending)
    }

    func testUpdateStatus() {
        let info = AppVersionInfo(latestVersion: "1.4.0", minimumVersion: "1.2.0")
        XCTAssertEqual(info.status(installed: "1.1.9"), .required)
        XCTAssertEqual(info.status(installed: "1.3"), .available("1.4.0"))
        XCTAssertEqual(info.status(installed: "1.4.0"), .current)
        // Nothing set on the server: the app says nothing.
        XCTAssertEqual(AppVersionInfo().status(installed: "0.1"), .current)
    }

    func testReadMessagesArePerPersonAndForgetOldOnes() throws {
        let defaults = try XCTUnwrap(UserDefaults(suiteName: "AnnouncementTests"))
        defaults.removePersistentDomain(forName: "AnnouncementTests")
        let inbox = [
            Announcement(id: "a1", title: "t", body: "b", createdAt: ""),
            Announcement(id: "a2", title: "t", body: "b", createdAt: ""),
        ]
        let ann = ReadMessages(member: "ann", defaults: defaults)
        XCTAssertEqual(ann.unread(in: inbox), 2)
        ann.markRead(["a1", "a2", "gone"], inbox: inbox)
        XCTAssertEqual(ann.unread(in: inbox), 0)
        XCTAssertEqual(ann.ids, ["a1", "a2"])
        // Bo on the same shared iPad still has both unread.
        XCTAssertEqual(ReadMessages(member: "bo", defaults: defaults).unread(in: inbox), 2)
    }
}
