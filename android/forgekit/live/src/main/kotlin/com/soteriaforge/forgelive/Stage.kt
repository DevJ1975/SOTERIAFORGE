package com.soteriaforge.forgelive

import com.soteriaforge.forgecore.Lessons
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement
import kotlin.math.roundToInt

// Format 2 ("Immersive") lessons as the stage draws them. A lesson is scenes; a scene
// sits on a scene kit (a place such as a forklift bay, with named anchors where things
// can be pinned and named camera framings); each scene steps through beats. The Rust
// core turns "scene X, beat N" into a beat plan: exactly what is on screen at that beat.
// The app draws the plan and nothing else, so web, iPad and Android always agree.
//
// Mirrors apple/ForgeKit/Sources/ForgeCore/Models.swift and Outline.swift, and the
// panorama maths in ForgeStage/Panorama.swift.

private val planJson = Json { ignoreUnknownKeys = true }

@Serializable
data class Stage(
    /** flat, layered, panorama or video. */
    val kind: String = "flat",
    /** `kit:forklift-bay`: the scene kit this scene is drawn on. */
    val kitRef: String? = null,
    val ambience: String? = null,
    /** normal, dim, bright or night. */
    val mood: String? = null,
) {
    val isPanorama: Boolean get() = kind == "panorama"
}

/** A thing pinned to a kit anchor: a hotspot dot, a label or a callout. */
@Serializable
data class Element(
    /** hotspot, label or callout. */
    val type: String,
    val id: String,
    val anchor: String,
    val label: String? = null,
    val detail: String? = null,
    val text: String? = null,
    /** hazard, tip or rule: the colour of a callout's edge. */
    val tone: String? = null,
) {
    /** The words to show: callouts and labels use text, hotspots their label. */
    val words: String get() = text ?: label ?: ""
}

@Serializable
data class Narration(val script: String = "", val voice: String? = null)

@Serializable
data class Choice(val id: String, val text: String)

@Serializable
data class Step(val id: String, val text: String)

/** Something the learner does in a beat. */
@Serializable
data class Interaction(
    /** hunt, sequence, inspect or vote. */
    val type: String,
    val prompt: String = "",
    val steps: List<Step>? = null,
    /** Inspect: the hotspots to open. */
    val hotspots: List<String>? = null,
    val options: List<Choice>? = null,
    val timeLimitS: Int? = null,
    val xp: Int? = null,
)

/** The text panel docked beside the scene. Blocks are deck blocks, drawn by kind. */
@Serializable
data class Panel(
    val layout: String = "",
    /** full, leading, trailing or bottom. */
    val dock: String = "leading",
    val blocks: List<JsonElement> = emptyList(),
)

/** What is on screen at one beat. Renderers draw this and nothing else. */
@Serializable
data class BeatPlan(
    val sceneId: String,
    val sceneTitle: String = "",
    val beatId: String,
    val beatIndex: Int,
    val beatCount: Int = 1,
    val stage: Stage = Stage(),
    /** The kit camera framing this beat (null: the whole scene). */
    val camera: String? = null,
    /** How the camera gets there: glide, cut or drift. */
    val move: String = "glide",
    val visible: List<Element> = emptyList(),
    val emphasized: List<String> = emptyList(),
    /** none, pulse, glow or spotlight. */
    val emphasis: String = "none",
    val narration: Narration? = null,
    val interaction: Interaction? = null,
    /** This beat reveals the answers to an earlier beat (its id). */
    val reveal: String? = null,
    val panel: Panel? = null,
    val panelDock: String? = null,
    val autoAdvanceS: Int? = null,
    /** A hunt's places in words, for people who can't use the picture. */
    val listFallback: List<String> = emptyList(),
) {
    companion object {
        fun decode(json: String): BeatPlan = planJson.decodeFromString(serializer(), json)
    }
}

/** Turns "scene X, beat N of this lesson" into a plan. The app uses the Rust core. */
fun interface Planner {
    fun plan(lessonJson: String, sceneId: String, beat: Int): BeatPlan
}

/** The Rust core's planner: the same code the server and the web run. */
val RustPlanner = Planner { lesson, scene, beat ->
    planJson.decodeFromJsonElement(BeatPlan.serializer(), Lessons.plan(lesson, scene, beat))
}

/** A lesson's scenes and beats in order, for stepping through it in free mode. */
@Serializable
data class LessonOutline(val format: Int = 2, val scenes: List<SceneRef> = emptyList()) {
    @Serializable
    data class SceneRef(
        val id: String,
        val title: String = "",
        val hidden: Boolean? = null,
        val beats: List<BeatRef> = emptyList(),
    ) {
        /** A scene with no beats still shows its opening state, beat 0. */
        val beatCount: Int get() = maxOf(beats.size, 1)
    }

    @Serializable
    data class BeatRef(val id: String)

    data class Spot(val scene: String, val beat: Int)

    /** Scenes the class steps through (hidden ones are skipped). */
    val playable: List<SceneRef> get() = scenes.filter { it.hidden != true }

    /** The beat after this one, crossing into the next scene. Null at the very end. */
    fun after(scene: String, beat: Int): Spot? {
        val list = playable
        val at = list.indexOfFirst { it.id == scene }
        if (at < 0) return list.firstOrNull()?.let { Spot(it.id, 0) }
        if (beat + 1 < list[at].beatCount) return Spot(scene, beat + 1)
        return list.getOrNull(at + 1)?.let { Spot(it.id, 0) }
    }

    /** The beat before this one, crossing back to the previous scene's last beat. */
    fun before(scene: String, beat: Int): Spot? {
        val list = playable
        val at = list.indexOfFirst { it.id == scene }
        if (at < 0) return null
        if (beat > 0) return Spot(scene, beat - 1)
        return list.getOrNull(at - 1)?.let { Spot(it.id, it.beatCount - 1) }
    }

    companion object {
        fun decode(json: String): LessonOutline = planJson.decodeFromString(serializer(), json)
    }
}

/** A rectangle in thousandths of the scene canvas. */
@Serializable
data class Region(val x: Int, val y: Int, val w: Int, val h: Int) {
    val midX: Double get() = x + w / 2.0
    val midY: Double get() = y + h / 2.0
}

/**
 * A scene kit as the stage needs it: where anchors are and how cameras frame. The kits
 * ship inside the app (the same files as rust/forge-deck/tests/fixtures/immersive).
 */
@Serializable
data class SceneKit(
    val slug: String,
    val title: String = "",
    /** layered, panorama or video. */
    val kind: String? = null,
    /** Width / height in thousandths (1778 is 16:9). */
    val aspect: Int = 1778,
    val anchors: List<Anchor> = emptyList(),
    val cameras: List<Camera> = emptyList(),
) {
    @Serializable
    data class Anchor(val name: String, val region: Region, val description: String? = null)

    @Serializable
    data class Camera(
        val name: String,
        /** The point the camera centres on, in thousandths. */
        val x: Int,
        val y: Int,
        /** 1000 is the whole scene, 2000 is twice as close. */
        val zoom: Int,
    ) {
        companion object {
            val Wide = Camera("wide", 500, 500, 1000)
        }
    }

    fun anchor(name: String): Anchor? = anchors.firstOrNull { it.name == name }

    /** `wide` (the whole scene) when the beat names no camera or one this kit lacks. */
    fun camera(name: String?): Camera = cameras.firstOrNull { it.name == name } ?: Camera.Wide

    val aspectRatio: Float get() = maxOf(aspect, 100) / 1000f

    companion object {
        fun decode(json: String): SceneKit = planJson.decodeFromString(serializer(), json)

        /** `kit:forklift-bay` to `forklift-bay`; null for anything that isn't a kit ref. */
        fun slugOf(ref: String?): String? = ref?.takeIf { it.startsWith("kit:") }?.removePrefix("kit:")
    }
}

/**
 * Where a camera puts the scene on a flat stage, and the way back from a finger to the
 * scene. The camera zooms about the centre of the stage, then slides so its point sits
 * in the middle. Sizes are in screen pixels.
 */
data class Framing(val scale: Float, val dx: Float, val dy: Float) {
    /** A tap on screen back to scene thousandths, or null if it landed outside the scene. */
    fun sceneTap(px: Float, py: Float, width: Float, height: Float): Tap? {
        if (width <= 0f || height <= 0f) return null
        val x = width / 2 + (px - dx - width / 2) / scale
        val y = height / 2 + (py - dy - height / 2) / scale
        val tx = (x / width * 1000).roundToInt()
        val ty = (y / height * 1000).roundToInt()
        return if (tx in 0..1000 && ty in 0..1000) Tap(tx, ty) else null
    }

    companion object {
        fun of(camera: SceneKit.Camera, width: Float, height: Float): Framing {
            val scale = maxOf(camera.zoom, 1000) / 1000f
            return Framing(
                scale = scale,
                dx = (0.5f - camera.x / 1000f) * width * scale,
                dy = (0.5f - camera.y / 1000f) * height * scale,
            )
        }
    }
}

/**
 * Where things land on screen in a 360-degree panorama. Kit coordinates: `x` is the
 * direction (0 to 1000 is one full turn) and `y` is up and down (0 straight up, 1000
 * straight down). At zoom 1000 the screen shows a quarter turn.
 */
data class PanoramaProjection(
    /** The direction faced, in thousandths of a turn. */
    val yaw: Double,
    val pitch: Double,
    val scale: Double,
    val width: Double,
    val height: Double,
) {
    /** Screen pixels per thousandth of a turn. */
    val pixelsPerUnit: Double get() = width * scale / QUARTER_TURN

    /** A kit point on screen. x may fall off either edge (it is behind the viewer). */
    fun point(x: Double, y: Double): Pair<Double, Double> {
        var dx = x - yaw
        dx -= 1000 * Math.rint(dx / 1000) // the short way round: -500..500
        return Pair(width / 2 + dx * pixelsPerUnit, height / 2 + (y - pitch) / 1000 * height * scale)
    }

    /** A tap on screen back to kit thousandths. */
    fun tap(px: Double, py: Double): Tap? {
        if (width <= 0 || height <= 0) return null
        val x = wrap(yaw + (px - width / 2) / pixelsPerUnit)
        val y = pitch + (py - height / 2) / (height * scale) * 1000
        if (y < 0 || y > 1000) return null
        return Tap(x.roundToInt() % 1000, y.roundToInt())
    }

    /** Whether something at this screen x is in view, with room for its label. */
    fun visible(screenX: Double, margin: Double = 120.0): Boolean = screenX > -margin && screenX < width + margin

    companion object {
        const val QUARTER_TURN = 250.0

        fun of(camera: SceneKit.Camera, dragYaw: Double, width: Double, height: Double) = PanoramaProjection(
            yaw = wrap(camera.x + dragYaw),
            pitch = camera.y.toDouble(),
            scale = maxOf(camera.zoom, 1000) / 1000.0,
            width = width,
            height = height,
        )

        fun wrap(x: Double): Double {
            val r = x % 1000
            return if (r < 0) r + 1000 else r
        }
    }
}

/**
 * Hunts without looking at the picture (TalkBack, low vision): every place in the kit as
 * a list to tick. Ticking a place sends a tap at its centre, graded like any other tap.
 * The list is the kit's own, the same for every hunt, so it gives nothing away.
 */
fun centerTap(region: Region): Tap = Tap((region.x + region.w / 2) % 1000, region.y + region.h / 2)
