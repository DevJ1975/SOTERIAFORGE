package com.soteriaforge.learner.ui

import android.content.Context
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.snap
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.gestures.detectHorizontalDragGestures
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.requiredSize
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableDoubleStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.draw.scale
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.layout
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.soteriaforge.forgebrand.ForgeTheme as BrandTheme
import com.soteriaforge.forgebrand.BrandToken
import com.soteriaforge.forgelive.BeatPlan
import com.soteriaforge.forgelive.Element
import com.soteriaforge.forgelive.Framing
import com.soteriaforge.forgelive.PanoramaProjection
import com.soteriaforge.forgelive.SceneKit
import com.soteriaforge.forgelive.Tap
import com.soteriaforge.learner.R
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlin.math.roundToInt

// The stage: draws one beat plan of a format 2 ("Immersive") lesson. The scene sits on
// a mood-lit backdrop with its kit's places sketched in, the beat's camera frames it,
// and the plan's elements (hotspots, labels, callouts), text panel, question banner and
// narration caption sit on top. Kit artwork replaces the backdrop once the kit library
// ships it; until then the sketch is what the iPad and the web draw too.
//
// Mirrors apple/ForgeKit/Sources/ForgeStage/StageView.swift and Panorama.swift. Stage
// colours are always Forge's own (not the company's brand), like on the other apps.

/** The scene kits built into the app (assets/kits, copied from the Rust fixtures). */
object KitLibrary {
    @Volatile
    private var kits: Map<String, SceneKit>? = null

    fun kit(context: Context, ref: String?): SceneKit? {
        val slug = SceneKit.slugOf(ref) ?: return null
        val loaded = kits ?: load(context).also { kits = it }
        return loaded[slug]
    }

    private fun load(context: Context): Map<String, SceneKit> {
        val assets = context.assets
        val names = assets.list("kits").orEmpty().filter { it.endsWith(".kit.json") }
        return names.mapNotNull { name ->
            runCatching { SceneKit.decode(assets.open("kits/$name").bufferedReader().use { it.readText() }) }.getOrNull()
        }.associateBy { it.slug }
    }
}

@Composable
fun rememberKit(ref: String?): SceneKit? {
    val context = LocalContext.current
    return remember(ref) { KitLibrary.kit(context.applicationContext, ref) }
}

/** Forge's own colours for the stage. */
private object StagePalette {
    fun brand(token: BrandToken): Color = BrandTheme.Forge.color(token)

    fun backdrop(mood: String?): List<Color> = when (mood) {
        "dim" -> listOf(brand(BrandToken.Charcoal2), brand(BrandToken.DarkInset))
        "bright" -> listOf(Color(0xFF737F8C), Color(0xFF40454D))
        "night" -> listOf(Color(0xFF0A0F24), Color(0xFF03030A))
        else -> listOf(brand(BrandToken.Charcoal3), brand(BrandToken.Charcoal))
    }

    fun tone(tone: String?): Color = when (tone) {
        "hazard" -> brand(BrandToken.Ember)
        "tip" -> Color(0xFF40A6F2)
        "rule" -> brand(BrandToken.Amber)
        else -> Color(0xFFD9D9D9)
    }
}

/**
 * Places a child with its centre on (x, y) of the parent box, in pixels. The stage pins
 * things to the middle of their anchor, whatever size the words make them.
 */
private fun Modifier.centeredAt(x: Float, y: Float) = layout { measurable, constraints ->
    val placeable = measurable.measure(constraints.copy(minWidth = 0, minHeight = 0))
    layout(placeable.width, placeable.height) {
        placeable.place((x - placeable.width / 2f).roundToInt(), (y - placeable.height / 2f).roundToInt())
    }
}

/**
 * @param marks taps to ring on the scene (a hunt the learner hasn't sent yet).
 * @param onTap called with each tap in scene thousandths (the camera undone); null when
 *   tapping the scene does nothing.
 */
@Composable
fun StageView(
    plan: BeatPlan,
    modifier: Modifier = Modifier,
    showsCaptions: Boolean = true,
    marks: List<Tap> = emptyList(),
    onTap: ((Tap) -> Unit)? = null,
) {
    val kit = rememberKit(plan.stage.kitRef)
    val aspect = kit?.aspectRatio ?: (16f / 9f)
    // How far the learner has dragged a panorama round. A new beat turns it back.
    var dragYaw by remember(plan.beatId) { mutableDoubleStateOf(0.0) }
    val noArt = stringResource(R.string.live_stage_description, plan.sceneTitle)

    BoxWithConstraints(modifier.background(StagePalette.brand(BrandToken.DarkBg)), contentAlignment = Alignment.Center) {
        // The biggest box of the kit's shape that fits.
        val width = minOf(maxWidth, maxHeight * aspect)
        val height = width / aspect
        val density = LocalDensity.current
        val wPx = with(density) { width.toPx() }
        val hPx = with(density) { height.toPx() }

        Box(
            Modifier
                .requiredSize(width, height)
                .clip(RoundedCornerShape(12.dp))
                .semantics { contentDescription = noArt }
                .pointerInput(plan.beatId, onTap, plan.stage.isPanorama, wPx, hPx) {
                    detectTapGestures { offset ->
                        val tap = if (plan.stage.isPanorama) {
                            val camera = kit?.camera(plan.camera) ?: SceneKit.Camera.Wide
                            PanoramaProjection.of(camera, dragYaw, wPx.toDouble(), hPx.toDouble()).tap(offset.x.toDouble(), offset.y.toDouble())
                        } else {
                            Framing.of(kit?.camera(plan.camera) ?: SceneKit.Camera.Wide, wPx, hPx).sceneTap(offset.x, offset.y, wPx, hPx)
                        }
                        if (tap != null) onTap?.invoke(tap)
                    }
                }
                .then(
                    if (plan.stage.isPanorama) {
                        Modifier.pointerInput(plan.beatId, wPx) {
                            detectHorizontalDragGestures { _, dragAmount ->
                                val camera = kit?.camera(plan.camera) ?: SceneKit.Camera.Wide
                                val perUnit = PanoramaProjection.of(camera, 0.0, wPx.toDouble(), hPx.toDouble()).pixelsPerUnit
                                dragYaw -= dragAmount / maxOf(perUnit, 0.01)
                            }
                        }
                    } else {
                        Modifier
                    },
                ),
        ) {
            if (plan.stage.isPanorama) {
                PanoramaScene(plan, kit, dragYaw, wPx, hPx, marks)
            } else {
                FlatScene(plan, kit, wPx, hPx, width, height, marks)
            }
            MoodOverlay(plan.stage.mood)
            Overlays(plan, showsCaptions)
        }
    }
}

@Composable
private fun FlatScene(plan: BeatPlan, kit: SceneKit?, wPx: Float, hPx: Float, width: Dp, height: Dp, marks: List<Tap>) {
    val target = Framing.of(kit?.camera(plan.camera) ?: SceneKit.Camera.Wide, wPx, hPx)
    // The camera glides (1.2 s), drifts slowly (4 s) or cuts, as the beat says.
    val spec = when (plan.move) {
        "cut" -> snap()
        "drift" -> tween<Float>(4_000)
        else -> tween(1_200)
    }
    val scale by animateFloatAsState(target.scale, spec, label = "camera zoom")
    val dx by animateFloatAsState(target.dx, spec, label = "camera x")
    val dy by animateFloatAsState(target.dy, spec, label = "camera y")
    val density = LocalDensity.current

    Box(
        Modifier
            .requiredSize(width, height)
            .graphicsLayer {
                scaleX = scale
                scaleY = scale
                translationX = dx
                translationY = dy
            }
            .background(Brush.verticalGradient(StagePalette.backdrop(plan.stage.mood))),
    ) {
        kit?.anchors?.forEach { anchor ->
            val r = anchor.region
            val aw = with(density) { (r.w / 1000f * wPx).toDp() }
            val ah = with(density) { (r.h / 1000f * hPx).toDp() }
            AnchorSketch(
                anchor.description,
                Modifier.centeredAt((r.midX / 1000 * wPx).toFloat(), (r.midY / 1000 * hPx).toFloat()).size(aw, ah),
            )
        }
        plan.visible.forEach { element ->
            val r = kit?.anchor(element.anchor)?.region ?: return@forEach
            ElementView(
                element,
                emphasized = element.id in plan.emphasized,
                emphasis = plan.emphasis,
                modifier = Modifier.centeredAt((r.midX / 1000 * wPx).toFloat(), (r.midY / 1000 * hPx).toFloat()),
            )
        }
        marks.forEach { tap ->
            // Rings stay the same size on screen however close the camera is.
            HuntMark(Modifier.centeredAt(tap.x / 1000f * wPx, tap.y / 1000f * hPx).scale(1f / scale))
        }
    }
}

@Composable
private fun PanoramaScene(plan: BeatPlan, kit: SceneKit?, dragYaw: Double, wPx: Float, hPx: Float, marks: List<Tap>) {
    val p = PanoramaProjection.of(kit?.camera(plan.camera) ?: SceneKit.Camera.Wide, dragYaw, wPx.toDouble(), hPx.toDouble())
    val density = LocalDensity.current
    val horizon = p.point(p.yaw, 500.0).second.toFloat()
    Box(Modifier.fillMaxSize().background(Brush.verticalGradient(StagePalette.backdrop(plan.stage.mood)))) {
        // A horizon line and a compass mark every eighth of a turn, so turning shows.
        Box(Modifier.fillMaxWidth().height(1.dp).centeredAt(wPx / 2, horizon).background(Color.White.copy(alpha = 0.12f)))
        COMPASS.forEachIndexed { i, label ->
            val (x, y) = p.point(i * 125.0, 500.0)
            if (p.visible(x, margin = 20.0)) {
                Text(
                    label,
                    fontSize = 10.sp,
                    fontWeight = FontWeight.SemiBold,
                    color = Color.White.copy(alpha = 0.35f),
                    modifier = Modifier.centeredAt(x.toFloat(), y.toFloat() + with(density) { 12.dp.toPx() }),
                )
            }
        }
        kit?.anchors?.forEach { anchor ->
            val r = anchor.region
            val (x, y) = p.point(r.midX, r.midY)
            if (p.visible(x)) {
                val aw = with(density) { (r.w * p.pixelsPerUnit).toFloat().toDp() }
                val ah = with(density) { (r.h / 1000.0 * hPx * p.scale).toFloat().toDp() }
                AnchorSketch(anchor.description, Modifier.centeredAt(x.toFloat(), y.toFloat()).size(aw, ah))
            }
        }
        plan.visible.forEach { element ->
            val r = kit?.anchor(element.anchor)?.region ?: return@forEach
            val (x, y) = p.point(r.midX, r.midY)
            if (p.visible(x)) {
                ElementView(element, element.id in plan.emphasized, plan.emphasis, Modifier.centeredAt(x.toFloat(), y.toFloat()))
            }
        }
        marks.forEach { tap ->
            val (x, y) = p.point(tap.x.toDouble(), tap.y.toDouble())
            HuntMark(Modifier.centeredAt(x.toFloat(), y.toFloat()))
        }
    }
}

private val COMPASS = listOf("N", "NE", "E", "SE", "S", "SW", "W", "NW")

/** A kit place drawn as a dashed outline with its name, until kit art ships. */
@Composable
private fun AnchorSketch(description: String?, modifier: Modifier) {
    Box(
        modifier.drawBehind {
            drawRoundRect(
                color = Color.White.copy(alpha = 0.18f),
                cornerRadius = CornerRadius(6.dp.toPx()),
                style = Stroke(width = 1.dp.toPx(), pathEffect = PathEffect.dashPathEffect(floatArrayOf(8f, 8f))),
            )
        },
        contentAlignment = Alignment.BottomStart,
    ) {
        if (description != null) {
            Text(description, fontSize = 9.sp, color = Color.White.copy(alpha = 0.28f), maxLines = 2, modifier = Modifier.padding(4.dp))
        }
    }
}

@Composable
private fun HuntMark(modifier: Modifier) {
    val amber = StagePalette.brand(BrandToken.Amber)
    Box(
        modifier
            .size(28.dp)
            .background(amber.copy(alpha = 0.25f), CircleShape)
            .border(3.dp, amber, CircleShape),
    )
}

/** One element pinned to its anchor. Emphasised ones glow, and pulse if the beat says so. */
@Composable
private fun ElementView(element: Element, emphasized: Boolean, emphasis: String, modifier: Modifier) {
    val pulsing = emphasized && emphasis == "pulse"
    val pulse = if (pulsing) {
        val transition = rememberInfiniteTransition(label = "pulse")
        transition.animateFloat(1f, 1.08f, infiniteRepeatable(tween(800), RepeatMode.Reverse), label = "pulse").value
    } else {
        1f
    }
    val glow = if (emphasized && emphasis != "none") 10.dp else 0.dp
    val glowColor = if (element.type == "callout") StagePalette.tone(element.tone) else Color.White
    val shaped = modifier.scale(pulse)
    when (element.type) {
        "hotspot" -> Column(shaped, horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Box(
                Modifier
                    .size(16.dp)
                    .shadow(glow, CircleShape, ambientColor = glowColor, spotColor = glowColor)
                    .border(4.dp, Color.White.copy(alpha = 0.5f), CircleShape)
                    .background(Color.White.copy(alpha = 0.9f), CircleShape),
            )
            element.label?.let {
                Text(
                    it,
                    fontSize = 12.sp,
                    fontWeight = FontWeight.Bold,
                    color = Color.White,
                    modifier = Modifier.background(Color.Black.copy(alpha = 0.55f), RoundedCornerShape(50)).padding(horizontal = 8.dp, vertical = 3.dp),
                )
            }
        }
        "label" -> Text(
            element.words,
            fontSize = 12.sp,
            fontWeight = FontWeight.SemiBold,
            color = Color.Black,
            modifier = shaped
                .shadow(glow, RoundedCornerShape(50), ambientColor = glowColor, spotColor = glowColor)
                .background(Color.White.copy(alpha = 0.9f), RoundedCornerShape(50))
                .padding(horizontal = 10.dp, vertical = 4.dp),
        )
        else -> Text(
            element.words,
            fontSize = 12.sp,
            color = Color.White,
            modifier = shaped
                .widthIn(max = 180.dp)
                .shadow(glow, RoundedCornerShape(8.dp), ambientColor = glowColor, spotColor = glowColor)
                .background(Color.Black.copy(alpha = 0.7f), RoundedCornerShape(8.dp))
                .border(2.dp, StagePalette.tone(element.tone), RoundedCornerShape(8.dp))
                .padding(8.dp),
        )
    }
}

@Composable
private fun MoodOverlay(mood: String?) {
    val tint = when (mood) {
        "dim" -> Color.Black.copy(alpha = 0.25f)
        "night" -> Color(0xFF050D33).copy(alpha = 0.4f)
        "bright" -> Color.White.copy(alpha = 0.06f)
        else -> return
    }
    Box(Modifier.fillMaxSize().background(tint))
}

/** The panel, the question banner and the narration caption over the scene. */
@Composable
private fun Overlays(plan: BeatPlan, showsCaptions: Boolean) {
    Box(Modifier.fillMaxSize()) {
        val panel = plan.panel
        if (panel != null && panel.blocks.isNotEmpty()) {
            val dock = plan.panelDock ?: panel.dock
            val align = when (dock) {
                "trailing" -> Alignment.CenterEnd
                "bottom" -> Alignment.BottomCenter
                "full" -> Alignment.Center
                else -> Alignment.CenterStart
            }
            Column(
                Modifier
                    .align(align)
                    .padding(12.dp)
                    .then(if (dock == "full") Modifier.fillMaxWidth() else Modifier.widthIn(max = 260.dp))
                    .background(Color.Black.copy(alpha = 0.62f), RoundedCornerShape(14.dp))
                    .padding(12.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                panel.blocks.forEach { BlockView(it) }
            }
        }
        plan.interaction?.let { interaction ->
            Text(
                interaction.prompt,
                color = Color.White,
                fontWeight = FontWeight.Bold,
                textAlign = TextAlign.Center,
                modifier = Modifier
                    .align(Alignment.TopCenter)
                    .padding(top = 10.dp, start = 12.dp, end = 12.dp)
                    .background(StagePalette.brand(BrandToken.Ember).copy(alpha = 0.94f), RoundedCornerShape(12.dp))
                    .padding(horizontal = 14.dp, vertical = 8.dp),
            )
        }
        val script = plan.narration?.script
        if (showsCaptions && !script.isNullOrBlank()) {
            Text(
                script,
                color = Color.White,
                textAlign = TextAlign.Center,
                fontSize = 15.sp,
                modifier = Modifier
                    .align(Alignment.BottomCenter)
                    .padding(10.dp)
                    .background(Color.Black.copy(alpha = 0.6f), RoundedCornerShape(10.dp))
                    .padding(horizontal = 12.dp, vertical = 8.dp),
            )
        }
    }
}

/** One deck block (rust/forge-deck `Block`). Kinds the stage doesn't draw yet show their text. */
@Composable
private fun BlockView(block: JsonElement) {
    val obj = block as? JsonObject ?: return
    fun text(key: String) = (obj[key] as? JsonPrimitive)?.takeIf { it.isString }?.content
    when (text("type")) {
        "heading", "title" -> Text(text("text").orEmpty(), color = Color.White, fontWeight = FontWeight.Bold, fontSize = 17.sp)
        "callout" -> Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Box(Modifier.width(4.dp).height(36.dp).background(StagePalette.tone(text("tone")), RoundedCornerShape(2.dp)))
            Text(text("text").orEmpty(), color = Color.White, fontSize = 14.sp)
        }
        "bullets", "list" -> {
            val items = (obj["items"] as? JsonArray).orEmpty().mapNotNull { item ->
                (item as? JsonPrimitive)?.content ?: ((item as? JsonObject)?.get("text") as? JsonPrimitive)?.content
            }
            Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                items.forEach { Text("•  $it", color = Color.White, fontSize = 14.sp) }
            }
        }
        else -> text("text")?.let { Text(it, color = Color.White, fontSize = 14.sp) }
    }
}
