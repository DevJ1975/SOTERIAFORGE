package com.soteriaforge.learner

import androidx.compose.ui.input.key.Key
import com.soteriaforge.learner.ui.slideStep
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

// Plain rules behind phase 6 (big screens, keyboards, company tablets). No Android
// needed, so these are quick.
class DeviceFitTest {
    @Test
    fun `arrow keys, Page Up and Down and Space move the slides`() {
        assertEquals(1, slideStep(Key.DirectionRight))
        assertEquals(1, slideStep(Key.PageDown))
        assertEquals(1, slideStep(Key.Spacebar))
        assertEquals(-1, slideStep(Key.DirectionLeft))
        assertEquals(-1, slideStep(Key.PageUp))
        assertEquals(0, slideStep(Key.A))
        assertEquals(0, slideStep(Key.Tab))
    }

    @Test
    fun `kiosk pins only when the company asks and allows it`() {
        assertTrue(Kiosk.shouldPin(wanted = true, allowed = true, pinned = false))
        // Asked for but not on the device manager's list: Android would ask the learner.
        assertFalse(Kiosk.shouldPin(wanted = true, allowed = false, pinned = false))
        assertFalse(Kiosk.shouldPin(wanted = true, allowed = true, pinned = true))
        assertFalse(Kiosk.shouldPin(wanted = false, allowed = true, pinned = false))
    }
}
