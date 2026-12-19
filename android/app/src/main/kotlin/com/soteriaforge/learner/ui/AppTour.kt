package com.soteriaforge.learner.ui

import android.content.Context
import androidx.activity.compose.BackHandler
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.core.content.edit
import com.soteriaforge.forgebrand.BrandToken
import com.soteriaforge.learner.R

// The first-run tour: five short cards, shown once to each person the first time they
// sign in on this phone (a shared tablet shows it to each new person), and again from
// Help & support. Same steps as the iPhone app's AppTour.swift and the web tour.

private data class TourStep(val icon: Int, val title: Int, val body: Int)

private val steps = listOf(
    TourStep(R.drawable.ic_thumb_up, R.string.tour_1_title, R.string.tour_1_body),
    TourStep(R.drawable.ic_training, R.string.tour_2_title, R.string.tour_2_body),
    TourStep(R.drawable.ic_arrow_down, R.string.tour_3_title, R.string.tour_3_body),
    TourStep(R.drawable.ic_account, R.string.tour_4_title, R.string.tour_4_body),
    TourStep(R.drawable.ic_help, R.string.tour_5_title, R.string.tour_5_body),
)

/** Whether this person has seen the tour on this phone. */
object TourSeen {
    private fun prefs(context: Context) = context.getSharedPreferences("forge-tour", Context.MODE_PRIVATE)
    fun get(context: Context, member: String) = prefs(context).getBoolean(member, false)
    fun set(context: Context, member: String) = prefs(context).edit { putBoolean(member, true) }
}

@Composable
fun AppTour(onDone: () -> Unit) {
    var index by rememberSaveable { mutableIntStateOf(0) }
    BackHandler { if (index > 0) index-- else onDone() }
    val step = steps[index]
    Surface(Modifier.fillMaxSize(), color = MaterialTheme.colorScheme.background) {
        Column(
            Modifier.fillMaxSize().safeDrawingPadding().padding(28.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(20.dp, Alignment.CenterVertically),
        ) {
            Icon(painterResource(step.icon), contentDescription = null, tint = brandColor(BrandToken.Ember), modifier = Modifier.size(64.dp))
            Text(
                stringResource(step.title),
                style = MaterialTheme.typography.headlineSmall,
                textAlign = TextAlign.Center,
                modifier = Modifier.semantics { heading(); liveRegion = LiveRegionMode.Polite },
            )
            Text(stringResource(step.body), textAlign = TextAlign.Center, modifier = Modifier.widthIn(max = 520.dp))
            Text(stringResource(R.string.tour_step, index + 1, steps.size), style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.onSurfaceVariant)
            Row(Modifier.widthIn(max = 520.dp).fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                Box(Modifier.weight(1f)) { SecondaryButton(stringResource(R.string.tour_skip), onClick = onDone) }
                Box(Modifier.weight(1f)) {
                    val last = index == steps.lastIndex
                    PrimaryButton(stringResource(if (last) R.string.tour_done else R.string.tour_next)) { if (last) onDone() else index++ }
                }
            }
            if (index > 0) TextButton(onClick = { index-- }) { Text(stringResource(R.string.back)) }
        }
    }
}
