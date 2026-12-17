package com.soteriaforge.learner.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.soteriaforge.forgebrand.BrandMetric
import com.soteriaforge.learner.R

/**
 * Phase 0's only screen: proves the app, the brand theme and the Rust lesson engine all
 * load on a real device. Phase 1 replaces the button's action with the sign-in flow.
 *
 * [coreFormat] is the lesson format the Rust core reports, or null if the native library
 * failed to load (shown so a broken build is obvious in testing, not hidden).
 */
@Composable
fun WelcomeScreen(coreFormat: Int?, onSignIn: () -> Unit) {
    Surface(color = MaterialTheme.colorScheme.background, modifier = Modifier.fillMaxSize()) {
        Column(
            modifier = Modifier
                .safeDrawingPadding()
                .padding(24.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(16.dp, Alignment.CenterVertically),
        ) {
            // Capped width: on a tablet or an open Fold a full-width paragraph is hard to read.
            Column(Modifier.widthIn(max = 520.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
                Text(
                    stringResource(R.string.welcome_title),
                    style = MaterialTheme.typography.headlineMedium,
                    modifier = Modifier.semantics { heading() },
                )
                Text(stringResource(R.string.welcome_body), style = MaterialTheme.typography.bodyLarge)
                Button(
                    onClick = onSignIn,
                    modifier = Modifier
                        .fillMaxWidth()
                        .heightIn(min = BrandMetric.CONTROL_HEIGHT.dp),
                ) { Text(stringResource(R.string.welcome_sign_in)) }
                Text(
                    if (coreFormat != null) stringResource(R.string.welcome_core_ok, coreFormat)
                    else stringResource(R.string.welcome_core_missing),
                    style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant,
                )
            }
        }
    }
}
