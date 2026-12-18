package com.soteriaforge.learner.ui

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.ColorScheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import com.soteriaforge.forgebrand.BrandToken
import com.soteriaforge.forgebrand.ForgeTheme as BrandTheme

/** A brand token as a Compose color. `argb` is 0xAARRGGBB, the layout Color(Long) wants. */
fun BrandTheme.color(token: BrandToken): Color = Color(argb(token))

/**
 * Material 3 colors built from the Forge brand tokens (and the tenant's overrides, once
 * signed in). Android 12's "dynamic color" (wallpaper colors) is deliberately off: a
 * company's training should look like the company on every phone, like the web app does.
 */
fun BrandTheme.colorScheme(dark: Boolean): ColorScheme = if (dark) {
    darkColorScheme(
        primary = color(BrandToken.Ember),
        onPrimary = Color.White,
        secondary = color(BrandToken.Flame),
        background = color(BrandToken.DarkBg),
        onBackground = color(BrandToken.DarkText),
        surface = color(BrandToken.DarkPane),
        onSurface = color(BrandToken.DarkText),
        outline = color(BrandToken.DarkLine),
        error = color(BrandToken.Danger),
    )
} else {
    lightColorScheme(
        primary = color(BrandToken.Ember),
        onPrimary = Color.White,
        primaryContainer = color(BrandToken.EmberSoft),
        onPrimaryContainer = color(BrandToken.EmberOnSoft),
        secondary = color(BrandToken.Flame),
        background = color(BrandToken.Cream),
        onBackground = color(BrandToken.Ink),
        surface = color(BrandToken.Surface),
        onSurface = color(BrandToken.Ink),
        onSurfaceVariant = color(BrandToken.Ink2),
        outline = color(BrandToken.Line),
        error = color(BrandToken.Danger),
    )
}

/**
 * The brand in use, for the few colors Material's scheme has no slot for (the Arcade's
 * charcoal daily card, the green "Clean run" tag). Read with [brandColor].
 */
val LocalBrand = staticCompositionLocalOf { BrandTheme.Forge }

/** A brand token in the current organization's colors. */
@Composable
fun brandColor(token: BrandToken): Color = LocalBrand.current.color(token)

@Composable
fun ForgeTheme(
    brand: BrandTheme = BrandTheme.Forge,
    dark: Boolean = isSystemInDarkTheme(),
    content: @Composable () -> Unit,
) {
    CompositionLocalProvider(LocalBrand provides brand) {
        MaterialTheme(colorScheme = brand.colorScheme(dark), content = content)
    }
}
