package com.soteriaforge.forgelearn

import com.soteriaforge.forgeapi.forgeJson
import kotlinx.serialization.json.jsonObject
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test

// The pure parts of lesson playback: reading decks and game configs forgivingly, which
// files a lesson needs offline, and turning pasted video links into players.
class LessonsTest {
    private val pic = "asset:11111111-2222-3333-4444-555555555555"
    private val bg = "asset:aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
    private val audio = "asset:99999999-8888-7777-6666-555555555555"

    private val deckJson = """
        {"format":1,"slides":[
          {"id":"s1","title":"Pre-shift","background":{"kind":"picture","assetRef":"$bg"},
           "blocks":[{"type":"text","id":"b1","text":"Walk around"},
                     {"type":"picture","id":"b2","assetRef":"$pic","alt":"Forks"},
                     {"type":"hologram","id":"b3"},
                     {"type":"question","id":"q1","prompt":"Ready?","choices":[{"id":"y","text":"Yes"}],"xp":5}],
           "narration":{"script":"Hello"}},
          {"id":"s2","title":"Draft","hidden":true,"blocks":[]},
          {"id":"s3","title":"Dark","background":{"kind":"color","color":"#111111"},"blocks":[{"type":"video","id":"v","url":"https://vimeo.com/1"}]}
        ]}
    """.trimIndent()

    @Test
    fun `decks parse forgivingly and hide drafts`() {
        val deck = SlideDeck.parse(deckJson)!!
        assertEquals(listOf("s1", "s3"), deck.visibleSlides.map { it.id })
        val blocks = deck.slides[0].blocks
        assertTrue(blocks[2] is SlideBlock.Unknown, "a block type from a newer server is skipped, not fatal")
        assertEquals(5, (blocks[3] as SlideBlock.Question).xp)
        assertTrue(blocks[3].isInteractive)
        assertEquals("Hello", deck.slides[0].narration?.script)
        assertEquals("v", deck.slides[2].clipBlockId)
        assertEquals("b2", deck.slides[0].clipBlockId)
    }

    @Test
    fun `format 2 and broken json are not slide decks`() {
        assertNull(SlideDeck.parse("""{"format":2,"scenes":[]}"""))
        assertNull(SlideDeck.parse("not json"))
    }

    @Test
    fun `text colour follows the background`() {
        val deck = SlideDeck.parse(deckJson)!!
        assertEquals(true, deck.slides[0].prefersLightText, "dimmed pictures get white text")
        assertEquals(true, deck.slides[2].prefersLightText)
        assertNull(deck.slides[1].prefersLightText)
        assertFalse(Slide.prefersLightText("#FFFFFF"))
        assertFalse(Slide.prefersLightText("nonsense"))
    }

    @Test
    fun `offline download takes every stored file and nothing else`() {
        val published = PublishedLesson(
            lessonId = "l1", version = 3, lessonJson = deckJson,
            narration = mapOf("s1" to audio, "s3" to "https://example.com/not-ours.mp3"),
        )
        assertEquals(setOf(pic, bg, audio), published.assetRefs())
    }

    @Test
    fun `published lessons parse and reject junk`() {
        val text = """{"lessonId":"l1","version":2,"deck":{"format":1,"slides":[]},"narration":{"s1":"$audio"},"clips":{}}"""
        val p = PublishedLesson.parse(text)
        assertEquals(2, p.version)
        assertEquals(audio, p.narration["s1"])
        assertEquals(0, p.slideDeck?.slides?.size)
        assertTrue(runCatching { PublishedLesson.parse("""{"lessonId":"l1"}""") }.isFailure)
    }

    @Test
    fun `asset refs must be real uuids`() {
        assertEquals("11111111-2222-3333-4444-555555555555", AssetRef.id(pic))
        assertNull(AssetRef.id("asset:../../etc/passwd"))
        assertNull(AssetRef.id("https://example.com/x.png"))
    }

    @Test
    fun `card games read their config and Listen never reads answers`() {
        val config = forgeJson.parseToJsonElement(
            """{"kind":"sort_buckets","title":"Where does it go","cards":[{"id":"c1","label":"Oily rag"}],
                "buckets":[{"id":"b1","label":"Red can"}],"newField":true}""",
        ).jsonObject
        val game = CardGameConfig.from(config)!!
        assertEquals(CardGameConfig.Kind.SortBuckets, game.knownKind)
        assertEquals(
            "Where does it go. Drag each card into the box where it belongs. The boxes are: Red can. The cards are: Oily rag.",
            game.speech,
        )
        assertNull(CardGameConfig.from(forgeJson.parseToJsonElement("""{"kind":"crossword","title":"New"}""").jsonObject)?.knownKind)
        assertNull(CardGameConfig.from(forgeJson.parseToJsonElement("""{"title":"no kind"}""").jsonObject))
    }

    @Test
    fun `only the chosen game's responses are sent`() {
        val body = forgeJson.encodeToString(ActivityResponses.serializer(), ActivityResponses(revealed = listOf("a", "b")))
        assertEquals("""{"revealed":["a","b"]}""", body)
    }

    @Test
    fun `video links become embeddable players`() {
        assertEquals("https://player.vimeo.com/video/123", VideoLink.embedUrl("https://vimeo.com/123"))
        assertEquals("https://player.vimeo.com/video/123?h=abc", VideoLink.embedUrl(" https://vimeo.com/123/abc "))
        val yt = "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ?playsinline=1&rel=0"
        assertEquals(yt, VideoLink.embedUrl("https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=10"))
        assertEquals(yt, VideoLink.embedUrl("https://youtu.be/dQw4w9WgXcQ"))
        assertEquals(yt, VideoLink.embedUrl("https://youtube.com/shorts/dQw4w9WgXcQ"))
        assertNull(VideoLink.embedUrl("https://evil.example.com/watch?v=x"))
        assertNull(VideoLink.embedUrl("https://youtu.be/bad\"id"))
        assertTrue(VideoLink.isFile("https://cdn.example.com/a/clip.MP4?sig=1"))
        assertFalse(VideoLink.isFile("https://vimeo.com/1"))
    }

    @Test
    fun `cmi5 launch url replaces, never doubles, the launch parameters`() {
        val launch = AuLaunch(
            id = "s", auUrl = "https://sim.example.com/index.html?lang=es&actor=old#start", endpoint = "https://api/lrs/",
            fetch = "https://api/fetch?x=1", actor = """{"name":"J"}""", registration = "r1", activityId = "act",
        )
        val url = launch.launchUrl
        assertTrue(url.startsWith("https://sim.example.com/index.html?lang=es&endpoint=https%3A%2F%2Fapi%2Flrs%2F"))
        assertEquals(1, Regex("actor=").findAll(url).count())
        assertTrue(url.contains("actor=%7B%22name%22%3A%22J%22%7D"))
        assertTrue(url.endsWith("#start"))
    }

    @Test
    fun `folder totals only when every course has minutes`() {
        val full = CourseFolder("f", title = "Forklift", intro = " One \n\nTwo", courses = listOf(CourseFolder.Entry("a", minutes = 10), CourseFolder.Entry("b", minutes = 5)))
        assertEquals(15, full.totalMinutes)
        assertEquals(listOf("One", "Two"), full.introPoints)
        assertNull(full.copy(courses = full.courses + CourseFolder.Entry("c")).totalMinutes)
    }

    @Test
    fun `the next lesson skips accessible stand-ins`() {
        fun l(id: String, alt: String? = null) = CourseOutline.LessonSummary(id = id, title = id, contentType = "slides", alternativeFor = alt)
        val outline = CourseOutline(
            id = "c", title = "C",
            modules = listOf(CourseOutline.Module(id = "m", title = "M", lessons = listOf(l("1"), l("1t", alt = "1"), l("2")))),
        )
        assertEquals("2", outline.lessonAfter("1")?.id)
        assertNull(outline.lessonAfter("2"))
    }
}
