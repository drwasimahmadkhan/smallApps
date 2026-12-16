package com.smallapps.screenrulerforplots

import com.smallapps.common.InputError
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test

class LogicTest {
    private val s = buildSpec()
    private fun run(m: Map<String, String> = emptyMap()) = s.compute(s.defaults() + m)

    // Scale 80 px = 20 m, so 1 px = 0.25 m. The 72 x 180 px rectangle is 18 m x 45 m = 810 sq m
    // = 810 x 10.7639 = 8,718.8 sq ft = 38.75 marla of 225 sq ft = 1.94 kanal = 968.75 sq yd = 0.200 acre; perimeter 126 m = 413.4 ft.
    @Test fun defaults() {
        val o = run()
        assertEquals("8,719 sq ft (810.0 sq m)", o.items[0].second)
        assertEquals("38.75 marla of 225 sq ft", o.items[1].second); assertEquals("1.94 kanal (20 marla each)", o.items[2].second)
        assertEquals("969 sq yd", o.items[3].second); assertEquals("0.200 acres", o.items[4].second)
        assertEquals("413 ft (126.0 m)", o.items[5].second)
        assertEquals(listOf("1-2", "72", "59.1", "18.00"), o.rows[0]); assertEquals(listOf("4-1", "180", "147.6", "45.00"), o.rows[3])
    }

    @Test fun sidesAndDiagonal() {
        // A 30 x 60 ft plot measured at 1 unit = 1 ft; diagonal sqrt(30^2 + 60^2) = 67.082. Area 1,800 sq ft = 8 marla (225) or 6.61 marla (272.25).
        val m = mapOf("mode" to MODES[1], "barScreen" to "10", "barReal" to "10", "unit" to "feet", "sides" to "30, 60, 30, 60, 67.0820393")
        assertEquals("1,800 sq ft (167.2 sq m)", run(m).items[0].second)
        assertEquals("8.00 marla of 225 sq ft", run(m).items[1].second)
        assertEquals("6.61 marla of 272.25 sq ft", run(m + ("marla" to MARLA[2])).items[1].second)
        assertEquals("200 sq yd", run(m).items[3].second)
    }

    @Test fun lShapeAndCrossing() {
        // L shape: a 20 x 20 square minus a 10 x 10 corner = 300.
        assertEquals(300.0, polygonArea(parsePoints("0,0\n20,0\n20,10\n10,10\n10,20\n0,20")), 1e-9)
        assertTrue(selfCrossing(listOf(P(0.0, 0.0), P(10.0, 10.0), P(10.0, 0.0), P(0.0, 10.0))))
        assertFalse(selfCrossing(listOf(P(0.0, 0.0), P(10.0, 0.0), P(10.0, 10.0), P(0.0, 10.0))))
    }

    @Test fun bad() {
        assertThrows(InputError::class.java) { run(mapOf("points" to "0,0\n10,10\n10,0\n0,10")) } // edges cross
        assertThrows(InputError::class.java) { run(mapOf("points" to "0,0\n5,5\n10,10")) } // all in a line
        assertThrows(InputError::class.java) { run(mapOf("points" to "0,0\n5,5")) }
        assertThrows(InputError::class.java) { run(mapOf("barReal" to "0")) }
        assertThrows(InputError::class.java) { run(mapOf("mode" to MODES[1], "sides" to "10, 10, 10, 10, 30")) } // diagonal too long
        assertThrows(InputError::class.java) { run(mapOf("barScreen" to "1,5")) }
        val e = assertThrows(InputError::class.java) { run(mapOf("points" to "100, 100\n172, x\n172, 280")) }
        assertEquals("Enter a valid number for y of corner 2.", e.message)
    }
}
