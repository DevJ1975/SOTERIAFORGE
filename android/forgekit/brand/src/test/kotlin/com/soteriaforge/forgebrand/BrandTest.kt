package com.soteriaforge.forgebrand

import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertNotNull
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assumptions.assumeTrue
import org.junit.jupiter.api.Test
import java.io.File

class BrandTest {
    @Test
    fun `hex colors parse the way CSS writes them`() {
        assertEquals(0xFFDC481B, parseHexColor("#DC481B"))
        assertEquals(0xFFFFFFFF, parseHexColor("#fff"))
        assertEquals(0x80DC481B, parseHexColor("#DC481B80"))
        assertNull(parseHexColor("var(--sf-ember)"))
        assertNull(parseHexColor("#12"))
        assertNull(parseHexColor("#GGGGGG"))
    }

    @Test
    fun `organization overrides replace only valid tokens`() {
        val theme = ForgeTheme.from(mapOf("--sf-ember" to "#0057B8", "--sf-gold" to "blue", "--other" to "#000000"))
        assertEquals("#0057B8", theme.hexes[BrandToken.Ember])
        assertEquals(BrandToken.Gold.hex, theme.hexes[BrandToken.Gold])
        assertEquals(0xFF0057B8, theme.argb(BrandToken.Ember))
        assertEquals("#DC481B", ForgeTheme.Forge.hexes[BrandToken.Ember])
    }

    /** The Android palette matches the web's tokens.css (the source of truth for all apps). */
    @Test
    fun `tokens match the web`() {
        val css = File(System.getProperty("forge.tokensCss") ?: "")
        assumeTrue(css.isFile, "tokens.css isn't in this checkout")
        val text = css.readText()
        for (token in BrandToken.entries) {
            val match = Regex("${Regex.escape(token.cssName)}:\\s*(#[0-9A-Fa-f]{6})").find(text)
            assertNotNull(match, "${token.cssName} missing from tokens.css")
            assertEquals(token.hex.uppercase(), match!!.groupValues[1].uppercase(), token.cssName)
        }
    }
}
