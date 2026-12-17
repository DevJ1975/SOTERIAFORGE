package com.soteriaforge.forgebrand

// Soteria Forge design tokens v1.0 (SFG-SPC-FRG-011) for the Android app. The web apps
// read the same values from libs/ui/src/styles/forge/tokens.css and the Swift apps from
// ForgeBrand/Brand.swift; BrandTest compares this file with tokens.css so they can't drift.
//
// Organizations can re-brand: their branding `colors` may override any `--sf-*` token,
// as on the web, and their logo replaces the Forge shield. [ForgeTheme] carries the result.

/** The Forge palette, by token name (the CSS name without `--sf-`). */
enum class BrandToken(val key: String, val hex: String) {
    // Brand
    Charcoal("charcoal", "#1B1E23"),
    Charcoal2("charcoal-2", "#242830"),
    Charcoal3("charcoal-3", "#2E333C"),
    Ember("ember", "#DC481B"),
    EmberDark("ember-dark", "#AE3A14"),
    EmberSoft("ember-soft", "#FFF1EB"),
    EmberOnSoft("ember-on-soft", "#B33A12"),
    Flame("flame", "#F69A3C"),
    Gold("gold", "#FFC774"),
    FlameCream("flame-cream", "#FFE6B0"),
    Amber("amber", "#F5B82E"),

    // Neutrals
    Cream("cream", "#F6F3EC"),
    Surface("surface", "#FFFFFF"),
    Line("line", "#E6E1D8"),
    MutedBg("muted-bg", "#F1EEE7"),
    Ink("ink", "#1B1E23"),
    Ink2("ink-2", "#4B5563"),
    Muted("muted", "#6B7280"),
    Placeholder("placeholder", "#9AA3AF"),

    // Status
    Success("success", "#1E9E6A"),
    SuccessSoft("success-soft", "#E6F6EF"),
    SuccessInk("success-ink", "#0F5E3C"),
    Danger("danger", "#C0392B"),
    DangerSoft("danger-soft", "#FFF5F5"),
    Warning("warning", "#F2A900"),

    // Engage (the dark live-class look)
    DarkBg("dark-bg", "#16181C"),
    DarkPane("dark-pane", "#1F2228"),
    DarkLine("dark-line", "#2B2F36"),
    DarkInset("dark-inset", "#15171B"),
    DarkText("dark-text", "#C9CED6"),
    ;

    /** The CSS custom property this token is on the web. */
    val cssName: String get() = "--sf-$key"
}

/** Spacing, radii and sizes from the tokens, in dp (1 dp = 1 CSS px). */
object BrandMetric {
    const val SPACE_1 = 4
    const val SPACE_2 = 8
    const val SPACE_3 = 12
    const val SPACE_4 = 16
    const val SPACE_5 = 20
    const val SPACE_6 = 24
    const val SPACE_8 = 32
    const val SPACE_10 = 40
    const val RADIUS_SM = 8
    const val RADIUS_MD = 12
    const val RADIUS_LG = 14
    const val RADIUS_XL = 16

    /**
     * Buttons and fields. Android's accessibility guideline is a 48 dp touch target
     * (Apple's is 44 pt), so Android controls are 48 dp tall.
     */
    const val CONTROL_HEIGHT = 48
}

/**
 * `#RGB`, `#RRGGBB` or `#RRGGBBAA` as a 0xAARRGGBB number (what Compose's `Color(Long)`
 * takes). Null for anything else, such as a CSS `var(...)` or a color name.
 */
fun parseHexColor(text: String): Long? {
    var hex = text.trim()
    if (!hex.startsWith("#")) return null
    hex = hex.substring(1)
    if (hex.length == 3) hex = hex.map { "$it$it" }.joinToString("")
    if (hex.length != 6 && hex.length != 8) return null
    val value = hex.toLongOrNull(16) ?: return null
    return if (hex.length == 6) {
        0xFF000000 or value
    } else {
        // CSS puts alpha last (#RRGGBBAA); Android wants it first (0xAARRGGBB).
        val alpha = value and 0xFF
        (alpha shl 24) or (value ushr 8)
    }
}

/** The palette in use: Forge's, with an organization's overrides on top. */
data class ForgeTheme(
    val hexes: Map<BrandToken, String>,
    /** The organization's logo, if it has one (otherwise the Forge shield). */
    val logoUrl: String? = null,
    val tenantName: String? = null,
) {
    /** The color of [token] as 0xAARRGGBB. */
    fun argb(token: BrandToken): Long = parseHexColor(hexes[token] ?: token.hex) ?: parseHexColor(token.hex)!!

    companion object {
        /** Forge's own look. */
        val Forge = from()

        /**
         * Build a theme from an organization's branding. Overrides that aren't a real
         * color, or that name a token we don't have, are ignored, as on the web.
         */
        fun from(overrides: Map<String, String> = emptyMap(), logoUrl: String? = null, tenantName: String? = null) =
            ForgeTheme(
                hexes = BrandToken.entries.associateWith { token ->
                    overrides[token.cssName]?.takeIf { parseHexColor(it) != null } ?: token.hex
                },
                logoUrl = logoUrl,
                tenantName = tenantName,
            )
    }
}
