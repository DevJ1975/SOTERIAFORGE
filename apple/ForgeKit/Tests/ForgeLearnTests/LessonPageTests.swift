import XCTest
import ForgeAPI
@testable import ForgeLearn

/// The shapes behind the iPad lesson screen (Phase 2): every lesson type, read the way
/// the server sends it.
final class LessonPageTests: XCTestCase {
    func testALessonPageDecodesWithItsQuiz() throws {
        let body = #"""
        {"standardsManaged":false,"xpReward":20,"id":"L1","courseId":"C","moduleId":"M","moduleTitle":"Before you drive",
         "moduleLabel":"Module 1","title":"Pre-op check","order":1,"contentType":"slides","assetRef":"","externalUrl":"",
         "scormVersion":"","estimatedMinutes":8,"frameworkTags":[],"keyPoints":[{"title":"Walk around first","body":""}],
         "transcript":"","alternatives":[],"progress":{"completedAt":null,"score":null,"runtime":{}},
         "quiz":{"id":"Q","title":"Check","mode":"check","passThreshold":80,"maxAttempts":null,
                 "questions":[{"id":"q1","type":"matching","prompt":"Match","points":1,"options":[],
                               "matching":{"left":["Forks"],"right":["Lift"]}}],
                 "answered":{"q1":{"firstCorrect":true,"solved":true}}}}
        """#
        let lesson = try JSONDecoder().decode(LessonDetail.self, from: Data(body.utf8))
        XCTAssertEqual(lesson.keyPoints?.first?.title, "Walk around first")
        XCTAssertFalse(lesson.completed)
        XCTAssertTrue(lesson.quiz?.isCheck == true)
        XCTAssertEqual(lesson.quiz?.answered?["q1"]?.solved, true)
        XCTAssertEqual(lesson.quiz?.questions.first?.matching?.right, ["Lift"])
    }

    /// Picture questions and answers, photo matching and the read-aloud clip, for
    /// learners who read little. Older questions without them still decode.
    func testPictureQuestionsDecodeAndReadAloud() throws {
        let body = #"""
        [{"id":"g","type":"mcq","prompt":"Which glove?","points":1,
          "image":{"src":"asset:00000000-0000-4000-8000-000000000001","alt":"A drum of acid"},
          "audio":"https://cdn.example.com/ray.mp3",
          "options":[{"id":"a","text":"","image":{"src":"https://cdn/x.jpg","alt":"Green rubber glove"}},
                     {"id":"b","text":"Cotton glove"}]},
         {"id":"m","type":"matching","prompt":"Match","points":1,"options":[],
          "matching":{"left":["Flame"],"right":["Flammable"],
                      "images":{"Flame":{"src":"https://cdn/f.png","alt":"Pictogram: a flame"}}}},
         {"id":"o","type":"mcq","prompt":"Old","points":1,"options":[{"id":"a","text":"Yes"}]}]
        """#
        let qs = try JSONDecoder().decode([Question].self, from: Data(body.utf8))
        XCTAssertEqual(qs[0].image?.alt, "A drum of acid")
        XCTAssertEqual(qs[0].audio, "https://cdn.example.com/ray.mp3")
        XCTAssertEqual(qs[0].options[0].name, "Green rubber glove")
        XCTAssertEqual(qs[0].speech, "Which glove?. A: Green rubber glove. B: Cotton glove")
        XCTAssertEqual(qs[1].matching?.images?["Flame"]?.alt, "Pictogram: a flame")
        XCTAssertEqual(qs[1].speech, "Match. Pictogram: a flame. Flammable")
        XCTAssertNil(qs[2].image)
        XCTAssertNil(qs[2].audio)
    }

    func testPictureSortBoardsDecodeAndReadTheirCards() throws {
        let config: JSONObject = try JSONDecoder().decode(JSONObject.self, from: Data(#"""
        {"kind":"sort_buckets","title":"Put each item in its bin","audioUrl":"https://cdn/ray.mp3",
         "cards":[{"id":"rag","label":"Oily rag","imageUrl":"https://cdn/rag.jpg","pictureOnly":true}],
         "buckets":[{"id":"red","label":"Oily waste can","imageUrl":"https://cdn/red.jpg","imageAlt":"Red can","correctCardIds":[]},
                    {"id":"blue","label":"Recycling","correctCardIds":[]}]}
        """#.utf8))
        let game = try XCTUnwrap(CardGameConfig(config))
        XCTAssertEqual(game.cards?.first?.pictureOnly, true)
        XCTAssertEqual(game.buckets?.first?.imageAlt, "Red can")
        XCTAssertEqual(game.audioUrl, "https://cdn/ray.mp3")
        XCTAssertEqual(
            game.speech,
            "Put each item in its bin. Drag each card into the box where it belongs. "
                + "The boxes are: Oily waste can, Recycling. The cards are: Oily rag."
        )
    }

    func testOnlyAGameWithARealIdPlaysInTheApp() throws {
        func lesson(_ type: String, _ ref: String) throws -> LessonDetail {
            let json = #"{"id":"L","courseId":"C","title":"T","contentType":"\#(type)","assetRef":"\#(ref)","externalUrl":""}"#
            return try JSONDecoder().decode(LessonDetail.self, from: Data(json.utf8))
        }
        let id = "7c9e6679-7425-40de-944b-e07fc1f90ae7"
        XCTAssertEqual(try lesson("game", id).gameId, id)
        XCTAssertNil(try lesson("game", "https://old.example/game").gameId)
        XCTAssertNil(try lesson("video", id).gameId)
        XCTAssertEqual(try lesson("video", "asset:\(id)").assetId, id)
        XCTAssertNil(try lesson("video", "asset:not-a-uuid").assetId)
    }

    func testAnAnswerSendsOnlyWhatItHas() throws {
        let answer = QuestionAnswer(questionId: "q1", text: "  ")
        XCTAssertFalse(answer.isComplete, "spaces alone aren't an answer")
        let json = String(decoding: try JSONEncoder().encode(QuestionAnswer(questionId: "q1", order: ["b", "a"])), as: UTF8.self)
        XCTAssertTrue(json.contains(#""order":["b","a"]"#))
        XCTAssertFalse(json.contains("selectedOptionIds"), "nil fields are left out, as the API expects")
    }

    func testASlideDeckReadsEveryBlockAndSkipsNewOnes() throws {
        let deck = #"""
        {"format":1,"slides":[
          {"id":"s1","title":"Walk around","layout":"split","background":{"kind":"color","color":"#1E1E1E"},
           "narration":{"script":"Start at the forks."},
           "blocks":[{"type":"text","id":"b1","text":"Look first"},
                     {"type":"picture","id":"b2","assetRef":"asset:7c9e6679-7425-40de-944b-e07fc1f90ae7","alt":"Forks"},
                     {"type":"question","id":"b3","prompt":"Safe?","choices":[{"id":"y","text":"Yes"},{"id":"n","text":"No"}],"multiple":false,"xp":5},
                     {"type":"hologram","id":"b4"}]},
          {"id":"s2","title":"Draft","hidden":true,"blocks":[]}]}
        """#
        let parsed = try XCTUnwrap(SlideDeck.parse(deck))
        XCTAssertEqual(parsed.visibleSlides.map(\.id), ["s1"], "hidden slides are the author's drafts")
        let blocks = parsed.slides[0].blocks
        XCTAssertEqual(blocks.count, 4)
        XCTAssertEqual(blocks[3], .unknown(id: "b4"), "a newer block type is skipped, not fatal")
        XCTAssertTrue(blocks[2].isInteractive)
        XCTAssertEqual(parsed.slides[0].clipBlockId, "b2", "with no video block, a clip stands in for the first picture")
        XCTAssertEqual(parsed.slides[0].prefersLightText, true)
        XCTAssertNil(SlideDeck.parse(#"{"format":2,"scenes":[]}"#), "format 2 goes to the Immersive player")
    }

    func testTextColourFollowsTheWebRule() {
        XCTAssertTrue(Slide.prefersLightText(on: "#1E1E1E"))
        XCTAssertFalse(Slide.prefersLightText(on: "#FFFFFF"))
        XCTAssertFalse(Slide.prefersLightText(on: "#F5B700"), "gold takes dark text")
        XCTAssertFalse(Slide.prefersLightText(on: "not a colour"))
    }

    func testAPublishedDeckListsEveryFileItNeeds() throws {
        let picture = "asset:7c9e6679-7425-40de-944b-e07fc1f90ae7"
        let voice = "asset:16fd2706-8baf-433b-82eb-8c7fada847da"
        let body = #"""
        {"lessonId":"L","version":3,
         "deck":{"format":1,"slides":[{"id":"s1","title":"A","background":{"kind":"picture","assetRef":"\#(picture)","dim":true},"blocks":[]}]},
         "narration":{"s1":"\#(voice)"},"clips":{}}
        """#
        let published = try PublishedLesson(data: Data(body.utf8))
        XCTAssertEqual(published.narration?["s1"], voice)
        XCTAssertEqual(published.assetRefs, [picture, voice])
        XCTAssertNotNil(published.slideDeck)
    }

    func testCardGamesReadTheirConfigAndSendOneField() throws {
        let config: JSONObject = [
            "kind": .string("inspect_hotspots"),
            "title": .string("Pre-shift walk-around"),
            "imageUrl": .string("asset:7c9e6679-7425-40de-944b-e07fc1f90ae7"),
            "imageAlt": .string("A forklift"),
            "spots": .array([.object(["id": .string("chain"), "label": .string("Chains"), "x": .number(40), "y": .number(30), "finding": .string("Slack")])]),
        ]
        let game = try XCTUnwrap(CardGameConfig(config))
        XCTAssertEqual(game.knownKind, .inspectHotspots)
        XCTAssertEqual(game.spots?.first?.finding, "Slack")
        XCTAssertNil(CardGameConfig(["kind": .string("hologram"), "title": .string("New")])?.knownKind)

        let sent = String(decoding: try JSONEncoder().encode(ActivityResponses(verdicts: ["chain": "defect"], decision: "remove")), as: UTF8.self)
        XCTAssertTrue(sent.contains(#""decision":"remove""#))
        XCTAssertFalse(sent.contains("placements"), "only the game's own field is sent")
    }

    func testAGradeWithADecimalScoreDecodes() throws {
        let body = #"{"result":{"kind":"match_pairs","totalItems":3,"correctCount":2,"score":66.7,"passMark":null,"passed":true,"unsafe":false,"items":[]},"completion":{"progressPct":50,"completed":false,"firstCompletion":true,"award":null}}"#
        let result = try JSONDecoder().decode(ActivityResult.self, from: Data(body.utf8))
        XCTAssertEqual(result.result.score, 66.7)
        XCTAssertEqual(result.completion?.firstCompletion, true)
    }

    func testVideoLinksBecomeEmbeddablePlayers() {
        XCTAssertEqual(VideoLink.embedURL("https://vimeo.com/123456")?.absoluteString, "https://player.vimeo.com/video/123456")
        XCTAssertEqual(VideoLink.embedURL("https://vimeo.com/123456/abcdef")?.absoluteString, "https://player.vimeo.com/video/123456?h=abcdef")
        XCTAssertEqual(VideoLink.embedURL("https://youtu.be/dQw4w9WgXcQ")?.absoluteString, "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ?playsinline=1&rel=0")
        XCTAssertEqual(VideoLink.embedURL("https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=5")?.host, "www.youtube-nocookie.com")
        XCTAssertNil(VideoLink.embedURL("https://example.com/video"))
        XCTAssertNil(VideoLink.embedURL("https://youtu.be/bad%20id"))
        XCTAssertTrue(VideoLink.isFile("https://cdn.example/clip.MP4?sig=1"))
    }

    func testTrainingProgramsJoinOnCourseIds() throws {
        let body = #"""
        [{"id":"F","slug":"forklift","title":"Forklift Operator","summary":"Drive safely","intro":"Wear boots\n\n Bring your badge ",
          "trailerRef":"asset:7c9e6679-7425-40de-944b-e07fc1f90ae7","trailerKind":"video","posterRef":"",
          "courses":[{"courseId":"C1","note":"","minutes":30},{"courseId":"C2","note":"After C1","minutes":45}]}]
        """#
        let folders = try JSONDecoder().decode([CourseFolder].self, from: Data(body.utf8))
        XCTAssertEqual(folders.first?.introPoints, ["Wear boots", "Bring your badge"])
        XCTAssertEqual(folders.first?.totalMinutes, 75)
    }

    func testSavedVideoLessonsCountAsSaved() async throws {
        let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        let library = OfflineLibrary(tenant: "lakewood", member: "m1", root: root)
        let json = #"{"id":"V","courseId":"C","title":"Clip","contentType":"video","assetRef":"asset:7c9e6679-7425-40de-944b-e07fc1f90ae7","externalUrl":""}"#
        try await library.save(try JSONDecoder().decode(LessonDetail.self, from: Data(json.utf8)))
        let ids = await library.savedLessonIds()
        XCTAssertEqual(ids, ["V"])
        let detail = await library.detail("V")
        XCTAssertEqual(detail?.title, "Clip")
    }
}
