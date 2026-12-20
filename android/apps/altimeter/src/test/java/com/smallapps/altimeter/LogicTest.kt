package com.smallapps.altimeter

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    @Test fun standardAtmosphereByHand() {
        // 950 / 1013.25 = 0.937577; ln = -0.064457; x 0.190263 = -0.012264; e^ = 0.987811;
        // 1 - 0.987811 = 0.012189; x 44,330.8 = 540.3 m (about Islamabad's height) = 1,772.8 ft.
        assertEquals(540.34, altitude(950.0, 1013.25), 0.01)
        val o = run()
        assertEquals("540 m", o.items[0].second)
        assertEquals("1,773 ft", o.items[1].second)
        assertEquals("Water boils at", o.items[2].first)
        assertEquals(0.0, altitude(STANDARD_HPA, STANDARD_HPA), 1e-9)
        assertEquals("989 m", run(mapOf("pressure" to "900")).items[0].second)
    }

    @Test fun boilingPoint() {
        // Antoine at 760 mmHg (1013.25 hPa): 1730.63 / (8.07131 - 2.880814) - 233.426 = 100.0 °C.
        assertEquals(100.0, boilingC(1013.25), 0.01)
        assertEquals("98.2 °C", run().items[2].second)
        // Everest summit, about 337 hPa: water boils near 71 to 72 °C.
        assertEquals(71.9, boilingC(337.0), 0.05)
    }

    @Test fun climbAndCalibration() {
        // From 950 to 940 hPa: 628.42 - 540.34 = 88.1 m up.
        val o = run(mapOf("pressure" to "940", "start" to "950"))
        assertEquals("Climb since the start", o.items[2].first)
        assertEquals("Up 88 m", o.items[2].second)
        assertEquals("Down 88 m", run(mapOf("pressure" to "950", "start" to "940")).items[2].second)
        // Known 540 m at 950 hPa: QNH = 950 / (1 - 540/44330.8)^5.2559 = 1013.2 hPa.
        val k = run(mapOf("known" to "540"))
        assertEquals("1,013.2 hPa", k.items.last().second)
        assertEquals(540.0, altitude(950.0, seaLevelFor(950.0, 540.0)), 1e-6)
    }

    @Test fun badInputIsRefused() {
        val e = assertThrows(InputError::class.java) { run(mapOf("pressure" to "200")) }
        assertTrue(e.message!!.contains("at least 300"))
        assertThrows(InputError::class.java) { run(mapOf("sea" to "2000")) }
        assertThrows(InputError::class.java) { run(mapOf("known" to "abc")) }
        assertThrows(InputError::class.java) { run(mapOf("start" to "9 50")) }
        assertThrows(InputError::class.java) { run(mapOf("pressure" to "1000", "known" to "9000")) }
        assertThrows(InputError::class.java) { run(mapOf("pressure" to "")) }
    }
}
