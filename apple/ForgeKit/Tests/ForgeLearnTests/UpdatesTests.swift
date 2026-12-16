import XCTest
import ForgeAPI
@testable import ForgeLearn

/// Announcements as backend/apps/notify/views_announce.py sends them to the apps.
final class UpdatesTests: XCTestCase {
    private let feed = #"""
    [{"id":"b","title":"Stand-down Friday","body":"Dock 3, 7am.","url":"","createdAt":"2026-12-15T14:00:00.123456Z",
      "source":"organization","sourceName":"Lakewood"},
     {"id":"a","title":"New in Forge","body":"Arcade season 2.","url":"https://soteriaforge.com/new",
      "createdAt":"2026-12-14T09:30:00Z","source":"forge","sourceName":"Soteria Forge"}]
    """#

    private func items() throws -> [Announcement] {
        try JSONDecoder().decode([Announcement].self, from: Data(feed.utf8))
    }

    func testTheFeedDecodesWithDatesAndLinks() throws {
        let items = try items()
        XCTAssertEqual(items.map(\.source), [.organization, .forge])
        XCTAssertNotNil(items[0].date, "microseconds")
        XCTAssertNotNil(items[1].date, "no fraction")
        XCTAssertGreaterThan(items[0].date!, items[1].date!)
        XCTAssertNil(items[0].link)
        XCTAssertEqual(items[1].link?.host, "soteriaforge.com")
    }

    func testOnlyHttpsLinksOpen() {
        let item = Announcement(
            id: "x", title: "t", body: "b", url: "javascript:alert(1)",
            createdAt: "2026-12-14T09:30:00Z", source: .forge, sourceName: "Soteria Forge"
        )
        XCTAssertNil(item.link)
    }

    func testUnreadCountsPerMember() throws {
        let defaults = UserDefaults(suiteName: "UpdatesTests-\(UUID())")!
        let items = try items()
        let ann = UpdatesSeen(member: "ann", defaults: defaults)
        XCTAssertEqual(ann.unread(in: items), 2)
        ann.markSeen(Array(items.suffix(1)))
        XCTAssertEqual(ann.unread(in: items), 1)
        ann.markSeen(items)
        XCTAssertEqual(ann.unread(in: items), 0)
        // A shared iPad: the next person still has both to read.
        XCTAssertEqual(UpdatesSeen(member: "bo", defaults: defaults).unread(in: items), 2)
    }

    func testAnUpdatesLinkOpensUpdates() {
        XCTAssertEqual(AppLink(URL(string: "forgeimmersive://updates?id=abc")!), .updates(id: "abc"))
        XCTAssertEqual(AppLink(URL(string: "forgeimmersive://updates")!), .updates(id: nil))
    }
}
