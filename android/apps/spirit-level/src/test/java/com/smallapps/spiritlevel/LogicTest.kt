package com.smallapps.spiritlevel

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private fun run(m: Map<String, String> = emptyMap()) = buildSpec().let { it.compute(it.defaults() + m) }

    @Test fun tiltFromGravity() {
        val flat = tilt(0.0, 0.0, 9.81)!!
        assertEquals(0.0, flat.x, 1e-9); assertEquals(0.0, flat.y, 1e-9); assertTrue(flat.flat); assertEquals(0.0, flat.fromFlat, 1e-9)
        // Left side 10° low: reading (9.81 sin 10, 0, 9.81 cos 10) = (1.70349, 0, 9.66096).
        val left = tilt(1.70349, 0.0, 9.66096)!!
        assertEquals(10.0, left.x, 0.001); assertEquals(10.0, left.fromFlat, 0.001)
        assertEquals("Left side low by 10.0°", verdict(left.x, left.y, 0.3))
        // Standing upright, turned 2° clockwise: (-9.81 sin 2, 9.81 cos 2, 0) -> right end 2° low.
        val edge = tilt(-0.34236, 9.80402, 0.0)!!
        assertFalse(edge.flat); assertEquals(-2.0, edge.edge, 0.001)
        assertEquals("Right end low by 2.0°", edgeVerdict(edge.edge, 0.3))
        // On its long side (landscape): roll 90° is level.
        assertEquals("Level", edgeVerdict(tilt(9.81, 0.0, 0.0)!!.edge, 0.3))
        assertNull(tilt(0.5, 0.5, 1.0))
    }

    @Test fun bubbleAndCalibration() {
        // Turned 180° the surface slope changes sign but the sensor offset does not: offset = (1.2 + -0.8) / 2 = 0.2.
        assertEquals(0.2, calibrate(1.2, -0.8), 1e-12)
        assertEquals(50.0, bubble(1.0, 0.0, 2.0, 100.0).first, 1e-12); assertEquals(0.0, bubble(1.0, 0.0, 2.0, 100.0).second, 1e-12)
        assertEquals(0.0, bubble(0.0, 1.0, 2.0, 100.0).first, 1e-12); assertEquals(-50.0, bubble(0.0, 1.0, 2.0, 100.0).second, 1e-12)
        // (300, -400) is 500 px out; scaled back to the 100 px rim -> (60, -80).
        val c = bubble(3.0, 4.0, 1.0, 100.0)
        assertEquals(60.0, c.first, 1e-9); assertEquals(-80.0, c.second, 1e-9)
        assertEquals("Level", verdict(0.1, -0.2, 0.3))
        assertEquals("Right side low by 1.2°", verdict(-1.24, 0.5, 0.3))
        assertEquals("Top edge low by 2.0°", verdict(0.2, -2.0, 0.3))
    }

    @Test fun slopeConversions() {
        // 2% over 3 m: atan(0.02) = 1.1458°, 1 in 50, 20 mm per metre, rise 6 cm, slope length sqrt(9.0036) = 3.0006 m.
        val o = run()
        assertEquals("1.15°", o.items[0].second); assertEquals("2.00%", o.items[1].second)
        assertEquals("1 in 50", o.items[2].second); assertEquals("20.0 mm", o.items[3].second)
        assertEquals("6.0 cm", o.items[4].second); assertEquals("3.001 m", o.items[5].second)
        // 1 in 12: atan(1/12) = 4.7636°, 8.33%, 83.3 mm per metre.
        val ramp = run(mapOf("value" to "12", "unit" to UNITS[2]))
        assertEquals("4.76°", ramp.items[0].second); assertEquals("8.33%", ramp.items[1].second); assertEquals("83.3 mm", ramp.items[3].second)
        // 45° = 100% = 1 in 1 = 1000 mm per metre; over 3 m the rise is 3 m and the slope 3 x sqrt 2 = 4.243 m.
        val d45 = run(mapOf("value" to "45", "unit" to UNITS[0]))
        assertEquals("100.00%", d45.items[1].second); assertEquals("1 in 1", d45.items[2].second)
        assertEquals("1,000.0 mm", d45.items[3].second); assertEquals("4.243 m", d45.items[5].second)
        assertEquals(45.0, toDegrees(1000.0, UNITS[3]), 1e-9)
        assertEquals("Level (no slope)", run(mapOf("value" to "0")).items[2].second)
    }

    @Test fun badInputIsRefused() {
        val e = assertThrows(InputError::class.java) { run(mapOf("value" to "90", "unit" to UNITS[0])) }
        assertTrue(e.message!!.contains("at most 89.9"))
        assertThrows(InputError::class.java) { run(mapOf("value" to "0", "unit" to UNITS[2])) }
        assertThrows(InputError::class.java) { run(mapOf("value" to "-2")) }
        assertThrows(InputError::class.java) { run(mapOf("run" to "three")) }
        assertThrows(InputError::class.java) { run(mapOf("run" to "")) }
    }
}
