package com.smallapps.ruler

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    @Test fun hundredCentimetres() {
        // 1000 mm / 25.4 = 39.3701 in; x16 = 629.92 -> 630 sixteenths = 39 6/16 = 39 3/8 in = 3 ft 3 3/8 in; / 36 = 1.094 yd.
        val o = run()
        assertEquals("100 cm", o.items[0].second)
        assertEquals("39.370 in", o.items[1].second)
        assertEquals("39 3/8 in", o.items[2].second)
        assertEquals("3 ft 3 3/8 in", o.items[3].second)
        assertEquals("1,000 mm", o.items[4].second)
        assertEquals("1 m", o.items[5].second)
        assertEquals("1.094", o.items[6].second)
    }

    @Test fun gazInchesAndFractions() {
        val g = run(mapOf("value" to "1", "unit" to UNITS[5]))
        assertEquals("91.44 cm", g.items[0].second); assertEquals("36 in", g.items[2].second); assertEquals("3 ft", g.items[3].second)
        assertEquals("6 in", run(mapOf("value" to "6", "unit" to UNITS[3])).items[3].second)
        // 5.4 cm = 2.12598 in; x32 = 68.03 -> 68/32 = 2 4/32 = 2 1/8.
        assertEquals("2 1/8", fracInches(54 / 25.4, 32))
        assertEquals("3/4", fracInches(0.74, 8)) // 5.92 eighths -> 6/8
        assertEquals("1 ft 1/2 in", feetInches(12.5, 16))
        assertEquals("0", fracInches(0.01, 8))
    }

    @Test fun screenTicksAndScale() {
        val mm = mmTicks(100.0, 10.0)
        assertEquals(11, mm.size)
        assertEquals(Tick(0.0, 3, "0"), mm[0]); assertEquals(2, mm[5].size); assertEquals(Tick(100.0, 3, "1"), mm[10])
        // 10 px per mm: an inch is 254 px, a sixteenth 15.875 px -> 17 ticks over one inch.
        val inch = inchTicks(254.0, 10.0)
        assertEquals(17, inch.size)
        assertEquals("1", inch[16].label); assertEquals(254.0, inch[16].at, 1e-9)
        assertEquals(listOf(0, 1, 2, 1, 3), listOf(inch[1].size, inch[2].size, inch[4].size, inch[6].size, inch[8].size))
        assertEquals(420 / 25.4, pxPerMm(420.0, 420, 1.0), 1e-9)
        assertEquals(160 / 25.4, pxPerMm(50.0, 160, 1.0), 1e-9) // implausible ydpi -> density class
        assertEquals(1.0025, adjustScale(1.0, 1), 1e-12); assertEquals(0.5, adjustScale(0.5, -1), 1e-12)
    }

    @Test fun badInputIsRefused() {
        val e = assertThrows(InputError::class.java) { run(mapOf("value" to "-3")) }
        assertTrue(e.message!!.contains("at least 0"))
        assertThrows(InputError::class.java) { run(mapOf("value" to "5'7")) }
        assertThrows(InputError::class.java) { run(mapOf("value" to "")) }
        assertThrows(InputError::class.java) { run(mapOf("value" to "2000000", "unit" to UNITS[2])) }
        assertEquals("0 cm", run(mapOf("value" to "0")).items[0].second)
    }
}
