package com.soteriaforge.forgecore

import kotlinx.serialization.json.jsonPrimitive
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertNotEquals
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.assertThrows
import java.io.File

// These tests call the real Rust library (built for this machine by the Gradle task
// buildRustHost) through the generated bindings, with the same fixture files the Rust
// and Swift tests use. If they pass here, the Android app gets the same answers.

class ForgeCoreTest {
    private val fixtures = File(System.getProperty("forge.fixtures"))
    private val lesson = fixtures.resolve("immersive/forklift-preop.lesson.json").readText()

    @Test
    fun `reads the current lesson format`() {
        assertEquals(2, Lessons.formatVersion)
    }

    @Test
    fun `plans a beat the same way the Rust tests do`() {
        val normal = Lessons.normalize(lesson)
        val plan = Lessons.plan(normal, sceneId = "preop", beat = 1)
        assertEquals("forks", plan["camera"]?.jsonPrimitive?.content)
    }

    @Test
    fun `the learner copy has no answer keys`() {
        val normal = Lessons.normalize(lesson)
        assertTrue(normal.contains("Hydraulic fluid"), "the fixture should hold the key")
        assertFalse(Lessons.learnerCopy(normal).contains("Hydraulic fluid"))
    }

    @Test
    fun `errors keep their readable message`() {
        val error = assertThrows<CoreException> { Lessons.normalize("{}") }
        assertEquals("The lesson has no `format` number.", error.message)
        assertTrue(error.malformed)
    }

    @Test
    fun `sync items seal and open for the same learner only`() {
        val key = ByteArray(32) { 7 }
        val sealed = SyncRules.seal(key, ByteArray(12) { 1 }, "u1", "hello")
        assertNotEquals("hello", sealed)
        assertEquals("hello", SyncRules.open(key, "u1", sealed))
        // Another learner's id (or another key) must not open it: shared tablets rely on this.
        assertThrows<CoreException> { SyncRules.open(key, "u2", sealed) }
        assertThrows<CoreException> { SyncRules.open(ByteArray(32) { 9 }, "u1", sealed) }
    }

    @Test
    fun `refuses keys and nonces of the wrong size before reaching Rust`() {
        assertThrows<IllegalArgumentException> { SyncRules.seal(ByteArray(16), ByteArray(12), "u1", "x") }
        assertThrows<IllegalArgumentException> { SyncRules.seal(ByteArray(32), ByteArray(8), "u1", "x") }
    }

    @Test
    fun `retry delays grow and start at the first retry`() {
        val first = SyncRules.retryDelayMs(1)
        assertTrue(first > 0)
        assertTrue(SyncRules.retryDelayMs(5) >= first)
        assertEquals(first, SyncRules.retryDelayMs(0), "attempt 0 is treated as the first retry")
        assertTrue(SyncRules.protocolVersion >= 1)
    }
}
