import XCTest
import ForgeAPI
@testable import ForgeLearn

/// The shapes behind My progress, the Arcade and profile pictures (Phase 3). Each body
/// below is copied from what the Django views return, so a renamed field on either side
/// shows up here before it shows up as an empty screen on someone's iPad.
final class ProgressArcadeTests: XCTestCase {
    private func decode<T: Decodable>(_ type: T.Type, _ json: String) throws -> T {
        try JSONDecoder().decode(T.self, from: Data(json.utf8))
    }

    func testBadgesKnowWhenTheyAreEarned() throws {
        let badges = try decode([Badge].self, #"""
        [{"id":"b1","key":"recruit","name":"Recruit","description":"Finish a lesson","icon":"badge-recruit",
          "kind":"mission","state":"earned","progress":null,"earnedAt":"2026-12-01T10:00:00Z","awardId":"a1"},
         {"id":"b2","key":"forklift","name":"Forklift operator","description":"Pass the course","icon":"badge-forklift",
          "kind":"credential","state":"progress","progress":{"current":3,"target":5}}]
        """#)
        XCTAssertTrue(badges[0].isEarned)
        XCTAssertFalse(badges[0].isCredential)
        // Not earned yet: no award behind it, so there's no credential to share.
        XCTAssertFalse(badges[1].isEarned)
        XCTAssertTrue(badges[1].isCredential)
        XCTAssertEqual(badges[1].progress?.target, 5)
    }

    func testTheCrewBoardDecodesFractionalScores() throws {
        // Scores are averages per member, so they arrive as decimals, not whole numbers.
        let board = try decode(CrewBoard.self, #"""
        {"period":"weekly","scoring":"Average XP per crew member",
         "crews":[{"rank":1,"crewId":"c1","name":"Dock crew","score":42.5,"memberCount":4,"mine":true}]}
        """#)
        XCTAssertEqual(board.crews.first?.score, 42.5)
        XCTAssertTrue(board.crews.first?.mine == true)
    }

    func testArcadeGamesWithAndWithoutABestScore() throws {
        let games = try decode(ArcadeGames.self, #"""
        {"season":"2026-12","games":[
          {"key":"forklift","title":"Forklift run","category":"equipment","ranked":true,"daily":false,
           "lessonId":"L1","courseId":"C1","enrolled":true,
           "best":{"score":9120,"clean":true,"passed":true,"rankedAttempts":2}},
          {"key":"fire","title":"Fire drill","category":"general-industry","ranked":true,"daily":true,
           "lessonId":null,"courseId":"C2","enrolled":false,"best":null}]}
        """#)
        XCTAssertEqual(games.games.count, 2)
        XCTAssertEqual(games.games[0].best?.score, 9120)
        XCTAssertNil(games.games[1].best)
        XCTAssertNil(games.games[1].lessonId)
    }

    func testADayWithNoDailyChallengeStillDecodes() throws {
        // The server sends {"day", "game": null} when nothing is scheduled.
        let daily = try decode(ArcadeDaily.self, #"{"day":"2026-12-16","game":null}"#)
        XCTAssertNil(daily.game)
        XCTAssertEqual(daily.day, "2026-12-16")
    }

    func testStandingsSayWhereIStand() throws {
        let top = try decode(ArcadeStandings.self, #"""
        {"season":"2026-12","top":[{"rank":1,"handle":"J. Lee","crew":"Granite Peak","points":300,"cleanRuns":2,"games":3}],
         "me":{"points":300,"cleanRuns":2,"games":3,"onBoard":true,"rank":1,"band":null,"of":40}}
        """#)
        XCTAssertEqual(top.me?.summary, "#1 of 40")

        // Past the top ten the server sends a band instead of a rank.
        let banded = try decode(ArcadeStandings.self, #"""
        {"season":"2026-12","top":[],"me":{"points":5,"cleanRuns":0,"games":1,"onBoard":true,"rank":null,"band":"top 25%","of":400}}
        """#)
        XCTAssertEqual(banded.me?.summary, "top 25%")

        // Off the boards: points are kept but there's no place to show.
        let hidden = try decode(ArcadeStandings.self, #"""
        {"season":"2026-12","top":[],"me":{"points":5,"cleanRuns":0,"games":1,"onBoard":false}}
        """#)
        XCTAssertNil(hidden.me?.summary)

        let nobody = try decode(ArcadeStandings.self, #"{"season":"2026-12","top":[],"me":null}"#)
        XCTAssertNil(nobody.me)
    }

    func testAvatarPresetsMatchTheWebSet() {
        XCTAssertEqual(AvatarPreset.all.count, 18)
        XCTAssertEqual(Set(AvatarPreset.all.map(\.slug)).count, 18, "slugs must be unique")
        XCTAssertEqual(AvatarPreset.from("preset:welder")?.label, "Welder")
        XCTAssertNil(AvatarPreset.from("photo"))
        XCTAssertNil(AvatarPreset.from("preset:not-a-thing"))
        XCTAssertNil(AvatarPreset.from(nil))
    }
}
