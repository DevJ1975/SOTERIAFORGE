package com.soteriaforge.learner.ui

import android.app.Activity
import android.content.Context
import android.content.ContextWrapper
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.layout.positionInWindow
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.window.layout.FoldingFeature
import androidx.window.layout.WindowInfoTracker

// The scene with its answer panel, laid out for whatever screen the class is on:
//  - a phone: the scene on top, the panel underneath (at most about half the height);
//  - a tablet, an open Fold or a phone on its side: side by side;
//  - a foldable half open like a laptop ("tabletop"): the scene on the top half and the
//    answers on the bottom half, so the learner can stand it on a bench and tap below
//    the hinge; half open like a book: either side of the hinge.
// The same composables stay in the tree through every change, so folding or turning the
// phone mid-question keeps the taps and the chosen order.
//
// Mirrors apple/Apps/iOS/AdaptiveStage.swift (the iPhone Duo's hinge works the same way).

/** The hinge of a half-open foldable, in this window's pixels. Null when flat or folded shut. */
@Composable
private fun rememberHinge(): FoldingFeature? {
    val activity = LocalContext.current.findActivity() ?: return null
    val hinge by produceState<FoldingFeature?>(null, activity) {
        WindowInfoTracker.getOrCreate(activity).windowLayoutInfo(activity).collect { info ->
            value = info.displayFeatures.filterIsInstance<FoldingFeature>()
                .firstOrNull { it.state == FoldingFeature.State.HALF_OPENED }
        }
    }
    return hinge
}

private tailrec fun Context.findActivity(): Activity? = when (this) {
    is Activity -> this
    is ContextWrapper -> baseContext.findActivity()
    else -> null
}

@Composable
fun AdaptiveStage(
    hasPanel: Boolean,
    modifier: Modifier = Modifier,
    stage: @Composable () -> Unit,
    panel: @Composable () -> Unit,
) {
    val hinge = rememberHinge()
    val density = LocalDensity.current
    // Where this layout sits in the window, to find the hinge inside it.
    var origin by remember { mutableStateOf(Offset.Zero) }

    BoxWithConstraints(modifier.fillMaxSize().onGloballyPositioned { origin = it.positionInWindow() }) {
        val fullHeight = maxHeight
        val bounds = hinge?.bounds
        val tabletop = hasPanel && hinge != null && hinge.orientation == FoldingFeature.Orientation.HORIZONTAL
        val book = hasPanel && hinge != null && hinge.orientation == FoldingFeature.Orientation.VERTICAL
        val sideBySide = book || (!tabletop && hasPanel && maxWidth >= 600.dp && maxWidth > maxHeight * 0.9f)

        when {
            tabletop && bounds != null -> {
                // The scene stops at the hinge; the answers start just below it.
                val top = with(density) { (bounds.top - origin.y).coerceAtLeast(0f).toDp() }
                val gap = with(density) { bounds.height().toFloat().toDp() }
                Column(Modifier.fillMaxSize()) {
                    Box(Modifier.fillMaxWidth().height(top.coerceAtMost(fullHeight))) { stage() }
                    Box(Modifier.height(gap))
                    PanelScroll(Modifier.fillMaxWidth().weight(1f), panel)
                }
            }
            sideBySide -> {
                val split: Dp = if (book && bounds != null) {
                    with(density) { (bounds.left - origin.x).coerceAtLeast(0f).toDp() }
                } else {
                    maxWidth - minOf(360.dp, maxWidth * 0.4f)
                }
                val gap = if (book && bounds != null) with(density) { bounds.width().toFloat().toDp() } else 8.dp
                Row(Modifier.fillMaxSize()) {
                    Box(Modifier.width(split).fillMaxHeight()) { stage() }
                    Box(Modifier.width(gap))
                    PanelScroll(Modifier.weight(1f).fillMaxHeight(), panel)
                }
            }
            else -> Column(Modifier.fillMaxSize()) {
                Box(Modifier.fillMaxWidth().weight(1f)) { stage() }
                if (hasPanel) PanelScroll(Modifier.fillMaxWidth().heightIn(max = fullHeight * 0.55f), panel)
            }
        }
    }
}

@Composable
private fun PanelScroll(modifier: Modifier, panel: @Composable () -> Unit) {
    Column(modifier.verticalScroll(rememberScrollState())) { panel() }
}
