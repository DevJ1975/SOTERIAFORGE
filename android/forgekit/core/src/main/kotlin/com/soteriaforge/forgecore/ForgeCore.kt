package com.soteriaforge.forgecore

import com.soteriaforge.forgecore.ffi.ForgeException
import com.soteriaforge.forgecore.ffi.lessonFormatVersion
import com.soteriaforge.forgecore.ffi.lessonLearner
import com.soteriaforge.forgecore.ffi.lessonNormalize
import com.soteriaforge.forgecore.ffi.lessonPlan
import com.soteriaforge.forgecore.ffi.quizGrade
import com.soteriaforge.forgecore.ffi.syncCompact
import com.soteriaforge.forgecore.ffi.syncOpen
import com.soteriaforge.forgecore.ffi.syncProtocolVersion
import com.soteriaforge.forgecore.ffi.syncRetryDelayMs
import com.soteriaforge.forgecore.ffi.syncSeal
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.jsonObject

// Friendly Kotlin entry points over the Rust core. The generated bindings (package
// com.soteriaforge.forgecore.ffi, written by UniFFI at build time) pass JSON text across
// the boundary, exactly like the Swift, Python and WebAssembly bindings do. These
// wrappers give the rest of the app Kotlin values and one error type, so screens never
// import the generated code directly.
//
// Mirrors apple/ForgeKit/Sources/ForgeCore/ForgeCore.swift; keep the two in step.

/** A lesson or queue item the Rust core refused. [message] is safe to show a person. */
class CoreException(override val message: String, val malformed: Boolean, cause: Throwable? = null) :
    Exception(message, cause)

/** Turns the generated error into ours, keeping Rust's readable message. */
private inline fun <T> core(block: () -> T): T =
    try {
        block()
    } catch (e: ForgeException.Malformed) {
        throw CoreException(e.message.orEmpty(), malformed = true, cause = e)
    } catch (e: ForgeException.Invalid) {
        throw CoreException(e.message.orEmpty(), malformed = false, cause = e)
    }

/** Lenient JSON for answers from Rust: new fields added later must not break old apps. */
internal val coreJson = Json { ignoreUnknownKeys = true }

/** Lessons: the same rules the server and the web player run. */
object Lessons {
    /** The lesson format this build reads and writes. */
    val formatVersion: Int get() = lessonFormatVersion().toInt()

    /** Canonical format 2 JSON (a format 1 deck is upgraded). Throws on a bad lesson. */
    fun normalize(lessonJson: String): String = core { lessonNormalize(lessonJson) }

    /** The lesson as a learner's device receives it: answer keys removed. */
    fun learnerCopy(lessonJson: String): String = core { lessonLearner(lessonJson) }

    /** What is on screen at one beat of one scene, as JSON (decoded by the player). */
    fun plan(lessonJson: String, sceneId: String, beat: Int): JsonObject = core {
        require(beat >= 0) { "Beat numbers start at 0." }
        coreJson.parseToJsonElement(lessonPlan(lessonJson, sceneId, beat.toUInt())).jsonObject
    }
}

/** Practice quizzes graded on the device (graded quizzes always go to the server). */
object Quizzes {
    /** Grade answers against questions that include the key. Returns the grade as JSON. */
    fun gradePractice(questionsJson: String, responsesJson: String, passThreshold: Int): JsonObject = core {
        coreJson.parseToJsonElement(quizGrade(questionsJson, responsesJson, passThreshold.toLong())).jsonObject
    }
}

/**
 * The offline sync queue's rules. Answers and progress made offline are sealed
 * (AES-GCM, bound to the learner's id) before they touch the disk, and sent to
 * `POST /api/sync/batch` when the device is back online.
 */
object SyncRules {
    /** The queue item format this build reads and writes. */
    val protocolVersion: Int get() = syncProtocolVersion().toInt()

    /** Keep, per lesson, only the earliest completion, furthest progress and latest bookmark. */
    fun compact(itemsJson: String): String = core { syncCompact(itemsJson) }

    /**
     * Seal one item. [key] is 32 bytes held by the Android Keystore wrapper; [nonce] must
     * be 12 fresh random bytes for every item (never reuse one with the same key).
     */
    fun seal(key: ByteArray, nonce: ByteArray, uid: String, plaintext: String): String = core {
        require(key.size == 32) { "The sync key must be 32 bytes." }
        require(nonce.size == 12) { "The nonce must be 12 bytes." }
        syncSeal(key, nonce, uid, plaintext)
    }

    /** Open an item sealed for this learner with this key. Throws if it was tampered with. */
    fun open(key: ByteArray, uid: String, envelope: String): String = core { syncOpen(key, uid, envelope) }

    /** How long to wait before retry number [attempt] (1 = the first retry), in ms. */
    fun retryDelayMs(attempt: Int): Long = syncRetryDelayMs(attempt.coerceAtLeast(1).toUInt()).toLong()
}
